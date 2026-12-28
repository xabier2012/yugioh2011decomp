#!/usr/bin/env python3
"""Compile C with mwccarm and compare a function with the original, or just show what mwcc emits.

The target function is looked up by name in config/<version>/arm9/**/symbols.txt and read from
the extracted (decompressed) module in extract/<version>/. Bytes covered by a relocation, in the
original (relocs.txt) or in the compiled object (.rel.text), are ignored in the comparison:
they hold addresses that only the linker fills in.

Usage:
    python tools/mwcc_scan.py func.c func_ov005_022c66d8
    python tools/mwcc_scan.py src/main/link_peers.c Link_ScheduleAssignment --compilers dsi/1.2p1 2.0/sp2p3 --flags=-O4,s
    python tools/mwcc_scan.py src/main/link_peers.c Link_ScheduleAssignment --show dsi/1.2p1     # aligned listing
    python tools/mwcc_scan.py ctor.cpp func_ov003_0214d51c --symbol _ZN3ObjC1Ev   # C++ name
    python tools/mwcc_scan.py tries.c Text_ReadDialog --variants [--only v2 v5]   # several forms
    python tools/mwcc_scan.py test.c --asm [--flags=-O1]              # no target: the listing

The C file must define a function with the target's name, or pass --symbol with the object's
(mangled) name. `.cpp` files are compiled as C++. Thumb targets are compiled with `-thumb`
unless --flags or a `#pragma thumb on` in the file already says how. Default flags are the
project's (tools/configure.py).

Output: one line per compiler with two counts. `same/total` counts instructions that are
identical at the same offset. `MATCH` requires equal size, equal relocation coverage and
identical unmasked bytes. Check relocation types, symbols and addends separately with objdiff.
`shape a/b` counts instructions whose mnemonic lines up once insertions are
allowed for. A low `same` with a high `shape` means the structure is already right and the
registers differ (one extra instruction shifts every offset after it); a low `shape` means the
statements or the blocks themselves differ. --show prints the listing aligned the same way,
including the byte offset and destination of each relocation. Recognized Thumb switches
show one data row per slot with the destination offset relative to the function start.

--variants: the source holds several attempts. Each starts at a line `//--- name`; the text
before the first one (includes, declarations) is common to all. Every attempt is compiled and
scored on its own, with the project's compiler unless --compilers says otherwise.

--asm: no comparison. Prints every function of the file (or only the one named) on one line,
calls and literal pool loads by name. It is for small experiments that isolate one behaviour
of the compiler, away from the function that does not match.
"""

import argparse
import difflib
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

import capstone
from capstone.arm import ARM_INS_B, ARM_INS_BL, ARM_INS_BLX
from elftools.elf.elffile import ELFFile
from elftools.elf.enums import ENUM_RELOC_TYPE_ARM
from elftools.elf.relocation import RelocationSection

ROOT = Path(__file__).resolve().parent.parent
MWCC_ROOT = ROOT / "tools" / "mwccarm"
PROJECT_COMPILER = "dsi/1.2p1"  # the one tools/configure.py builds with
DEFAULT_FLAGS = (
    "-O4,s -enum int -char signed -str noreuse -proc arm946e -gccext,on -fp soft -inline noauto "
    "-ipa file -Cpp_exceptions off -RTTI off -interworking -w off -gccinc -nolink -msgstyle gcc "
    "-lang=c"
)
SYMBOL_RE = re.compile(r"^(?P<name>\S+) kind:function\((?P<mode>arm|thumb),size=(?P<size>0x[0-9a-fA-F]+)[^)]*\) "
                       r"addr:(?P<addr>0x[0-9a-fA-F]+)")
RELOC_RE = re.compile(r"^from:(?P<from>0x[0-9a-fA-F]+) kind:(?P<kind>\S+)")
VARIANT_RE = re.compile(r"^//--- *(\S+).*\n", re.MULTILINE)
POOL_LOAD_RE = re.compile(r"^(?P<reg>\w+), \[pc(?:, #(?P<imm>0x[0-9a-f]+|\d+))?\]$")
MAPPING_SYMBOLS = ("$a", "$t", "$d")  # ARM code, Thumb code and data, as mwcc marks them

Instruction = tuple[str, str]  # mnemonic, operands


class Reference(NamedTuple):
    name: str
    literal: bool


class Target:
    def __init__(self, name: str, mode: str, address: int, code: bytes, masked: set[int]):
        self.name, self.mode, self.address, self.code, self.masked = name, mode, address, code, masked
        self.references: dict[int, Reference] = {}

    @property
    def thumb(self) -> bool:
        return self.mode == "thumb"


class Function:
    """A compiled function. `spans` excludes ELF data regions from the compact listing.
    `relocs` gives the symbol at each relocated offset as `name` or `name+0x10`."""

    def __init__(self, name: str, thumb: bool, code: bytes, spans: list[tuple[int, int]],
                 references: dict[int, Reference]):
        self.name, self.thumb, self.code, self.spans = name, thumb, code, spans
        self.references = references
        self.relocs = {offset: ref.name for offset, ref in references.items()}

    @property
    def masked(self) -> set[int]:
        return {k for offset in self.relocs for k in range(offset, offset + 4)}


def module_image(version: str, module_dir: Path) -> tuple[bytes, int]:
    extract = ROOT / "extract" / version
    rel = module_dir.relative_to(ROOT / "config" / version / "arm9").as_posix()
    if rel == ".":
        path, yaml = extract / "arm9" / "arm9.bin", None
    elif rel in ("itcm", "dtcm"):
        path, yaml = extract / "arm9" / f"{rel}.bin", extract / "arm9" / f"{rel}.yaml"
    else:
        path, yaml = extract / "arm9_overlays" / f"{module_dir.name}.bin", None
    if rel == ".":
        base = 0x02000000
    elif yaml is not None:
        base = int(re.search(r"base_address:\s*(\d+)", yaml.read_text()).group(1))
    else:
        delinks = (module_dir / "delinks.txt").read_text()
        base = int(re.search(r"start:(0x[0-9a-fA-F]+)", delinks).group(1), 16)
    return path.read_bytes(), base


def module_names(config: Path, module: str) -> dict[int, str]:
    """Resolve each destination in its own module. Overlays can share a load address."""
    overlay = re.fullmatch(r"overlay\((\d+)\)", module)
    if overlay:
        folder = config / "overlays" / f"ov{int(overlay[1]):03}"
    elif module in ("main", "itcm", "dtcm"):
        folder = config if module == "main" else config / module
    else:
        return {}
    symbols = folder / "symbols.txt"
    if not symbols.is_file():
        return {}
    names = {}
    for line in symbols.read_text().splitlines():
        match = re.match(r"^(\S+) .*?\baddr:(0x[0-9a-fA-F]+)", line)
        if match:
            name, address = match[1], int(match[2], 16)
            names[address] = name
            # A pointer to Thumb code includes the mode bit. Odd data addresses are exact.
            if "kind:function(thumb," in line:
                names.setdefault(address | 1, name)
    return names


def target_reference(config: Path, line: str, names: dict[str, dict[int, str]]) -> Reference:
    fields = dict(token.split(":", 1) for token in line.split() if ":" in token)
    kind = fields["kind"]
    if kind.startswith("link_time_const") or kind == "overlay_id":
        return Reference(fields.get("module", kind), True)
    module = fields["module"]
    if module not in names:
        names[module] = module_names(config, module)
    address = int(fields["to"], 16)
    name = names[module].get(address, f"{module}:{address:#010x}")
    addend = int(fields.get("add", "0"), 0)
    if addend:
        name += f"{addend:+#x}"
    return Reference(name, kind == "load")


def find_target(version: str, name: str) -> Target:
    config = ROOT / "config" / version / "arm9"
    for symbols in sorted(config.rglob("symbols.txt")):
        for line in symbols.read_text().splitlines():
            m = SYMBOL_RE.match(line)
            if not m or m.group("name") != name:
                continue
            address, size = int(m.group("addr"), 16), int(m.group("size"), 16)
            image, base = module_image(version, symbols.parent)
            code = image[address - base : address - base + size]
            target = Target(name, m.group("mode"), address, code, set())
            names = {}
            for reloc in (symbols.parent / "relocs.txt").read_text().splitlines():
                r = RELOC_RE.match(reloc)
                if r and address <= int(r.group("from"), 16) < address + size:
                    offset = int(r.group("from"), 16) - address
                    target.masked.update(range(offset, offset + 4))
                    target.references[offset] = target_reference(config, reloc, names)
            return target
    sys.exit(f"{name}: not found in config/{version}/arm9/**/symbols.txt")


def compilers(selected: list[str] | None) -> list[str]:
    available = sorted(p.parent.relative_to(MWCC_ROOT).as_posix() for p in MWCC_ROOT.glob("*/*/mwccarm.exe"))
    if not available:
        sys.exit(f"No compilers in {MWCC_ROOT}: run ninja first")
    if not selected:
        return available
    missing = [c for c in selected if c not in available]
    if missing:
        sys.exit(f"Unknown compiler(s) {missing}; available: {available}")
    return selected


def compile_function(compiler: str, source: Path, flags: str, out_dir: Path,
                     include_dir: Path | None = None) -> tuple[Path | None, str]:
    """Compiles `source`. `include_dir` is where its own includes are looked up, when that is
    not the directory it is in (a variant written to a temporary file)."""
    obj = out_dir / (compiler.replace("/", "_") + ".o")
    env = dict(os.environ, LM_LICENSE_FILE=str(MWCC_ROOT / "license.dat"))
    includes = [ROOT / "include"] + [
        Path(root) / d for root, dirs, _ in os.walk(ROOT / "libs") for d in dirs if d == "include"
    ]  # the same search path as tools/configure.py
    cmd = [str(MWCC_ROOT / compiler / "mwccarm.exe"), *flags.split(),
           *[arg for inc in includes for arg in ("-i", str(inc))],
           "-i", str(include_dir or source.parent), "-c", str(source), "-o", str(obj)]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
    if proc.returncode != 0 or not obj.is_file():
        return None, (proc.stdout + proc.stderr).strip()
    return obj, ""


def code_spans(size: int, marks: list[tuple[int, str]]) -> list[tuple[int, int]]:
    """ELF mapping symbols can switch back to code after an inline literal pool."""
    start = 0
    spans = []
    for offset, kind in marks:
        if kind == "$d":
            if start is not None and start < offset:
                spans.append((start, offset))
            start = None
        elif start is None:
            start = offset
    if start is not None and start < size:
        spans.append((start, size))
    return spans


def object_functions(obj: Path) -> list[Function]:
    """Every function defined in the object, in address order."""
    functions = []
    with obj.open("rb") as f:
        elf = ELFFile(f)
        symbols = list(elf.get_section_by_name(".symtab").iter_symbols())
        relocs: dict[int, dict[int, Reference]] = {}  # section index -> offset -> reference
        for section in elf.iter_sections():
            if isinstance(section, RelocationSection):
                names = relocs.setdefault(section["sh_info"], {})
                symtab = elf.get_section(section["sh_link"])
                for rel in section.iter_relocations():
                    addend = rel["r_addend"] if rel.is_RELA() else 0
                    literal = rel["r_info_type"] == ENUM_RELOC_TYPE_ARM["R_ARM_ABS32"]
                    name = symtab.get_symbol(rel["r_info_sym"]).name
                    if addend > 0 or (literal and addend < 0):
                        name += f"{addend:+#x}"
                    names[rel["r_offset"]] = Reference(name, literal)
        for sym in symbols:
            index = sym["st_shndx"]
            if sym["st_info"]["type"] != "STT_FUNC" or not isinstance(index, int) or sym.name in MAPPING_SYMBOLS:
                continue
            start, size = sym["st_value"] & ~1, sym["st_size"]
            marks = sorted((s["st_value"] & ~1, s.name) for s in symbols
                           if s["st_shndx"] == index and s.name in MAPPING_SYMBOLS)
            before = [name for value, name in marks if value <= start and name != "$d"]
            thumb = bool(sym["st_value"] & 1) or (bool(before) and before[-1] == "$t")
            local = [(value - start, name) for value, name in marks if start < value < start + size]
            functions.append((index, start, Function(
                sym.name, thumb, elf.get_section(index).data()[start : start + size],
                code_spans(size, local),
                {offset - start: ref for offset, ref in relocs.get(index, {}).items()
                 if start <= offset < start + size})))
    return [function for _, _, function in sorted(functions, key=lambda item: item[:2])]


def object_function(obj: Path, name: str) -> tuple[bytes, set[int]] | None:
    for function in object_functions(obj):
        if function.name == name:
            return function.code, function.masked
    return None


def compare(target: Target, code: bytes, masked: set[int]) -> tuple[int, int, bool]:
    unit = 2 if target.thumb else 4
    mask = target.masked | masked
    total = len(target.code) // unit
    same = 0
    for i in range(0, min(len(code), len(target.code)), unit):
        if all(k in mask or code[k] == target.code[k] for k in range(i, i + unit)):
            same += 1
    # Keep the similarity score comparable across attempts. A moved Thumb call can
    # mask an adjacent instruction on either side, even with a perfect score.
    exact = len(code) == len(target.code) and same == total and target.masked == masked
    return same, total, exact


def disassembler(thumb: bool) -> capstone.Cs:
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB if thumb else capstone.CS_MODE_ARM)
    md.skipdata = True
    return md


class JumpTable(NamedTuple):
    offset: int
    width: int
    targets: tuple[int, ...]

    @property
    def end(self) -> int:
        return (self.offset + self.width * len(self.targets) + 1) & ~1


def thumb_tables(code: bytes, masked: set[int], calls: set[int] | None = None) -> list[JumpTable]:
    """Recognize mwcc's bounded, PC-relative byte and halfword switches."""
    tables = []
    for pos in range(16, len(code), 2):
        if code[pos - 1] != 0x44 or (tables and pos < tables[-1].end + 16):
            continue
        # The final ADD pc, Rm identifies the scratch register. Check that the
        # preceding ADD Rm, pc, load and sign extension all use that register.
        cmp, branch, scale, add, load, left, right, jump = struct.unpack_from("<8H", code, pos - 16)
        reg = (jump >> 3) & 7
        pair = reg << 3 | reg
        if jump != (0x4487 | reg << 3) or add != (0x4478 | reg):
            continue
        if left != (0x0400 | pair) or right != (0x1400 | pair):
            continue
        # CMP index, #last followed by BHI default, or BLS dispatch
        # followed by a short or long branch to the default case.
        guard = pos - 16
        if cmp == 0xD900 and branch >> 11 == 0x1C:
            guard -= 2
        elif cmp >> 11 == 0x1E and branch >> 11 == 0x1F and guard >= 4 and code[guard - 2:guard] == b"\x01\xd9":
            guard -= 4
        elif branch >> 8 != 0xD8:
            continue
        if guard < (tables[-1].end if tables else 0):
            continue
        cmp, = struct.unpack_from("<H", code, guard)
        if cmp >> 11 != 5:
            continue
        index = (cmp >> 8) & 7
        count = (cmp & 255) + 1
        if scale == (0x1C00 | index << 3 | reg) and load == (0x7980 | pair):
            # ADDS Rm, index, #0 and LDRB [Rm, #6] zero-extend a byte.
            width, fmt = 1, "B"
        elif scale == (0x1800 | index << 6 | index << 3 | reg) and load == (0x88C0 | pair):
            # ADDS Rm, index, index and LDRH [Rm, #6] select a halfword.
            width, fmt = 2, "h"
        else:
            continue
        end = (pos + count * width + 1) & ~1
        if end > len(code):
            continue
        overlap = masked.intersection(range(guard, end))
        # A BLS can skip a relocated BL to the default case. The BL's
        # displacement contributes neither to the index nor to the table.
        long_call = guard == pos - 20 and calls and pos - 16 in calls
        if overlap and not (long_call and overlap == set(range(pos - 16, pos - 12))):
            continue
        offsets = struct.unpack_from(f"<{count}{fmt}", code, pos)
        targets = tuple(pos + 2 + delta for delta in offsets)
        if all(0 <= dst <= len(code) - 2 and dst % 2 == 0 and not pos <= dst < end for dst in targets):
            tables.append(JumpTable(pos, width, targets))
    return tables


def decode_span(md: capstone.Cs, code: bytes, address: int, start: int, end: int, tables: list[JumpTable]):
    """Resume at the first instruction after each table, including an odd byte count."""
    for table in tables:
        if not start <= table.offset < end or table.end > end:
            continue
        for pc, _, mnemonic, operands in md.disasm_lite(code[start:table.offset], address + start):
            yield pc - address, mnemonic, operands
        start = table.offset
        for slot, target in enumerate(table.targets):
            yield start, ".byte" if table.width == 1 else ".short", f"[{slot}] +{start:#x} -> +{target:#x}"
            start += table.width
        if start < table.end:
            yield start, ".byte", f"+{start:#x} {code[start]:#04x} (padding)"
            start += 1
    for pc, _, mnemonic, operands in md.disasm_lite(code[start:end], address + start):
        yield pc - address, mnemonic, operands


def instructions(code: bytes, address: int, thumb: bool, masked: set[int],
                 references: dict[int, Reference] | None = None) -> list[Instruction]:
    """Keep each relocated word intact, even inside a Thumb instruction stream."""
    result = []
    md = disassembler(thumb)
    calls = {offset for offset, ref in (references or {}).items() if not ref.literal}
    tables = thumb_tables(code, masked, calls) if thumb else []
    start = 0
    # Callers with only the byte mask still need one row per four bytes,
    # including consecutive relocations with no gap between them.
    offsets = sorted(references) if references is not None else sorted(masked)[::4]
    for offset in offsets:
        result.extend((op, args) for _, op, args in decode_span(md, code, address, start, offset, tables))
        ref = references.get(offset) if references else None
        mnemonic = ".word"
        if not ref or not ref.literal:
            branch = next(md.disasm(code[offset:offset + 4], address + offset), None)
            if branch and branch.size == 4 and branch.id in (ARM_INS_B, ARM_INS_BL, ARM_INS_BLX):
                mnemonic = "bl" if branch.id == ARM_INS_BLX else branch.mnemonic
        result.append((mnemonic, f"+{offset:#x} {ref.name}" if ref else ""))
        start = offset + 4
    result.extend((op, args) for _, op, args in decode_span(md, code, address, start, len(code), tables))
    return result


def align(left: list[Instruction], right: list[Instruction]) -> tuple[int, int, list]:
    """Lines the two listings up by mnemonic. Returns how many line up, out of how many, and
    the difflib opcodes of the alignment."""
    matcher = difflib.SequenceMatcher(None, [m for m, _ in left], [m for m, _ in right], autojunk=False)
    lined_up = sum(block.size for block in matcher.get_matching_blocks())
    return lined_up, max(len(left), len(right)), matcher.get_opcodes()


def listing(left: list[Instruction], right: list[Instruction], opcodes: list) -> None:
    width = max(40, max((len(m) + 1 + len(op) for m, op in left), default=0))
    print(f"{'original':{width}}   compiled")
    for tag, a0, a1, b0, b1 in opcodes:
        for k in range(max(a1 - a0, b1 - b0)):
            a = " ".join(left[a0 + k]).strip() if a0 + k < a1 else ""
            b = " ".join(right[b0 + k]).strip() if b0 + k < b1 else ""
            if tag == "equal":
                mark = "|" if a == b else "~"
            elif not a:
                mark = ">"
            elif not b:
                mark = "<"
            else:
                mark = "*"
            print(f"{a:{width}} {mark} {b}")
    print("| same   ~ same mnemonic, different operands or reference   * other instruction   < > only on one side")


def one_line(function: Function) -> str:
    """The function's code on one line, with calls and literal pool loads by name."""
    parts = []
    md = disassembler(function.thumb)
    calls = {offset for offset, ref in function.references.items() if not ref.literal}
    tables = thumb_tables(function.code, function.masked, calls) if function.thumb else []
    for start, end in function.spans:
        for offset, mnemonic, operands in decode_span(md, function.code, 0, start, end, tables):
            text = f"{mnemonic} {operands}".strip()
            load = POOL_LOAD_RE.match(operands) if mnemonic == "ldr" else None
            if offset in function.relocs:
                text = f"{mnemonic} {function.relocs[offset]}"
            elif load:
                base = ((offset + 4) & ~3) if function.thumb else offset + 8
                word = base + int(load.group("imm") or "0", 0)
                value = int.from_bytes(function.code[word : word + 4], "little") if word + 4 <= len(function.code) else 0
                if word in function.relocs:  # without an addend of its own, the word holds the offset
                    text = f"ldr {load.group('reg')}, ={function.relocs[word]}" + (f"+{value:#x}" if value else "")
                elif word + 4 <= len(function.code):
                    text = f"ldr {load.group('reg')}, ={value:#x}"
            parts.append(text)
    mode = "thumb" if function.thumb else "arm"
    return f"{function.name} ({mode}, {len(function.code):#x}): " + "; ".join(parts)


def variant_sources(source: Path, only: list[str] | None, out_dir: Path) -> list[tuple[str, Path]]:
    """Writes each `//--- name` block of `source`, after the common head, to a file of its own."""
    parts = VARIANT_RE.split(source.read_text())
    names, bodies = parts[1::2], parts[2::2]
    if not names:
        sys.exit(f"{source}: no `//--- name` lines; see --help")
    unknown = [name for name in only or [] if name not in names]
    if unknown:
        sys.exit(f"{source}: no variant named {unknown}; it has {names}")
    sources = []
    for name, body in zip(names, bodies):
        if only and name not in only:
            continue
        path = out_dir / f"{name}{source.suffix}"
        path.write_text(parts[0] + body)
        sources.append((name, path))
    return sources


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path)
    ap.add_argument("function", nargs="?", help="the target; with --asm, the only function to print")
    ap.add_argument("--version", default="eur")
    ap.add_argument("--compilers", nargs="+", help="subset such as dsi/1.2p1 2.0/sp2p3 (default: all; "
                    f"with --variants or --asm, {PROJECT_COMPILER})")
    ap.add_argument("--flags", default="", help="extra flags, appended after the defaults")
    ap.add_argument("--base-flags", default=DEFAULT_FLAGS, help="replace the default flags")
    ap.add_argument("--show", metavar="COMPILER", help="print an aligned instruction listing for this compiler")
    ap.add_argument("--symbol", help="symbol to read from the compiled object (default: the target name)")
    ap.add_argument("--variants", action="store_true", help="the source holds `//--- name` blocks; try each")
    ap.add_argument("--only", nargs="+", metavar="NAME", help="with --variants, only these")
    ap.add_argument("--asm", action="store_true", help="no comparison: print what each function compiles to")
    args = ap.parse_args()
    if not args.asm and args.function is None:
        ap.error("give the target function, or --asm")
    if args.only and not args.variants:
        ap.error("--only goes with --variants")

    target = None if args.asm else find_target(args.version, args.function)
    flags = f"{args.base_flags} {args.flags}".strip()
    if args.source.suffix in (".cpp", ".cp", ".cc"):
        flags = re.sub(r"-lang=\S+", "-lang=c++", flags)
    symbol = args.symbol or args.function
    if target and target.thumb and "-thumb" not in flags and "#pragma thumb" not in args.source.read_text():
        flags += " -thumb"
    if target:
        print(f"{target.name}: {target.mode}, {len(target.code):#x} bytes at {target.address:#010x}")
    print(f"flags: {flags}")
    selected = [args.show] if args.show else args.compilers
    if not selected and (args.variants or args.asm):
        selected = [PROJECT_COMPILER]

    errors = set()
    with tempfile.TemporaryDirectory() as tmp:
        include_dir = args.source.resolve().parent
        if args.variants:
            sources = variant_sources(args.source, args.only, Path(tmp))
        else:
            sources = [("", args.source.resolve())]
        width = max(len(name) for name, _ in sources)
        for name, source in sources:
            for compiler in compilers(selected):
                label = f"  {name:{width}s} {compiler:14s}" if name else f"  {compiler:14s}"
                obj, error = compile_function(compiler, source, flags, Path(tmp), include_dir)
                if obj is None:
                    if error not in errors:
                        print(f"{label} compile error:\n{error or '?'}")
                    else:
                        print(f"{label} compile error (same as above)")
                    errors.add(error)
                    continue
                functions = object_functions(obj)
                if args.asm:
                    print(label.rstrip())
                    for function in functions:
                        if symbol is None or function.name == symbol:
                            print(one_line(function))
                    continue
                found = next((function for function in functions if function.name == symbol), None)
                if found is None:
                    print(f"{label} no function named {symbol} in the object")
                    continue
                masked = found.masked
                same, total, exact = compare(target, found.code, masked)
                left = instructions(target.code, target.address, target.thumb, target.masked, target.references)
                right = instructions(found.code, target.address, target.thumb, masked, found.references)
                lined_up, longest, opcodes = align(left, right)
                size_note = "" if len(found.code) == len(target.code) else f" (size {len(found.code):#x})"
                result = "MATCH" if exact else f"shape {lined_up}/{longest}"
                print(f"{label} {same:4d}/{total:<4d} {result}{size_note}")
                if target.masked != masked and (args.show or same == total):
                    offset = min(target.masked ^ masked)
                    side = "original" if offset in target.masked else "compiled"
                    print(f"  first relocation coverage difference at +{offset:#x} ({side} only)")
                if args.show:
                    listing(left, right, opcodes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
