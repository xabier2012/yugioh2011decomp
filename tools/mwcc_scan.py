#!/usr/bin/env python3
"""Compile one C function with every mwccarm version and compare it with the original.

The target function is looked up by name in config/<version>/arm9/**/symbols.txt and read from
the extracted (decompressed) module in extract/<version>/. Bytes covered by a relocation, in the
original (relocs.txt) or in the compiled object (.rel.text), are ignored in the comparison:
they hold addresses that only the linker fills in.

Usage:
    python tools/mwcc_scan.py func.c func_ov005_022c66d8
    python tools/mwcc_scan.py func.c func_02012a04 --compilers dsi/1.2p1 2.0/sp2p3 --flags "-O4,s"
    python tools/mwcc_scan.py func.c func_02012a04 --show dsi/1.2p1     # side-by-side listing
    python tools/mwcc_scan.py ctor.cpp func_ov003_0214d51c --symbol _ZN3ObjC1Ev   # C++ name

The C file must define a function with the target's name, or pass --symbol with the object's
(mangled) name. `.cpp` files are compiled as C++. Thumb targets are compiled with
`-thumb` unless --flags or a `#pragma thumb on` in the file already says how. Default flags are the project's (tools/configure.py).
Output: one line per compiler with the matching instruction count; `MATCH` means every
non-relocated byte is identical and the size is the same.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import capstone
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

ROOT = Path(__file__).resolve().parent.parent
MWCC_ROOT = ROOT / "tools" / "mwccarm"
DEFAULT_FLAGS = (
    "-O4,s -enum int -char signed -str noreuse -proc arm946e -gccext,on -fp soft -inline noauto "
    "-ipa file -Cpp_exceptions off -RTTI off -interworking -w off -gccinc -nolink -msgstyle gcc "
    "-lang=c"
)
SYMBOL_RE = re.compile(r"^(?P<name>\S+) kind:function\((?P<mode>arm|thumb),size=(?P<size>0x[0-9a-fA-F]+)[^)]*\) "
                       r"addr:(?P<addr>0x[0-9a-fA-F]+)")
RELOC_RE = re.compile(r"^from:(?P<from>0x[0-9a-fA-F]+) kind:(?P<kind>\S+)")


class Target:
    def __init__(self, name: str, mode: str, address: int, code: bytes, masked: set[int]):
        self.name, self.mode, self.address, self.code, self.masked = name, mode, address, code, masked

    @property
    def thumb(self) -> bool:
        return self.mode == "thumb"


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


def find_target(version: str, name: str) -> Target:
    for symbols in sorted((ROOT / "config" / version / "arm9").rglob("symbols.txt")):
        for line in symbols.read_text().splitlines():
            m = SYMBOL_RE.match(line)
            if not m or m.group("name") != name:
                continue
            address, size = int(m.group("addr"), 16), int(m.group("size"), 16)
            image, base = module_image(version, symbols.parent)
            code = image[address - base : address - base + size]
            masked = set()
            for reloc in (symbols.parent / "relocs.txt").read_text().splitlines():
                r = RELOC_RE.match(reloc)
                if r and address <= int(r.group("from"), 16) < address + size:
                    offset = int(r.group("from"), 16) - address
                    masked.update(range(offset, offset + 4))
            return Target(name, m.group("mode"), address, code, masked)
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


def compile_function(compiler: str, source: Path, flags: str, out_dir: Path) -> tuple[Path | None, str]:
    obj = out_dir / (compiler.replace("/", "_") + ".o")
    env = dict(os.environ, LM_LICENSE_FILE=str(MWCC_ROOT / "license.dat"))
    includes = [ROOT / "include"] + [
        Path(root) / d for root, dirs, _ in os.walk(ROOT / "libs") for d in dirs if d == "include"
    ]  # the same search path as tools/configure.py
    cmd = [str(MWCC_ROOT / compiler / "mwccarm.exe"), *flags.split(),
           *[arg for inc in includes for arg in ("-i", str(inc))],
           "-i", str(source.parent), "-c", str(source), "-o", str(obj)]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, check=False)
    if proc.returncode != 0 or not obj.is_file():
        return None, (proc.stdout + proc.stderr).strip()
    return obj, ""


def object_function(obj: Path, name: str) -> tuple[bytes, set[int]] | None:
    with obj.open("rb") as f:
        elf = ELFFile(f)
        symtab = elf.get_section_by_name(".symtab")
        for sym in symtab.iter_symbols():
            if sym.name != name or sym["st_info"]["type"] != "STT_FUNC":
                continue
            section = elf.get_section(sym["st_shndx"])
            start = sym["st_value"] & ~1
            code = section.data()[start : start + sym["st_size"]]
            masked = set()
            for rel_section in elf.iter_sections():
                if isinstance(rel_section, RelocationSection) and rel_section["sh_info"] == sym["st_shndx"]:
                    for rel in rel_section.iter_relocations():
                        offset = rel["r_offset"] - start
                        if 0 <= offset < len(code):
                            masked.update(range(offset, offset + 4))
            return code, masked
    return None


def compare(target: Target, code: bytes, masked: set[int]) -> tuple[int, int, bool]:
    unit = 2 if target.thumb else 4
    mask = target.masked | masked
    total = len(target.code) // unit
    same = 0
    for i in range(0, min(len(code), len(target.code)), unit):
        if all(k in mask or code[k] == target.code[k] for k in range(i, i + unit)):
            same += 1
    exact = len(code) == len(target.code) and same == total
    return same, total, exact


def listing(target: Target, code: bytes) -> None:
    mode = capstone.CS_MODE_THUMB if target.thumb else capstone.CS_MODE_ARM
    md = capstone.Cs(capstone.CS_ARCH_ARM, mode)
    md.skipdata = True
    left = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(target.code, target.address)]
    right = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(code, target.address)]
    print(f"{'original':40s} | compiled")
    for k in range(max(len(left), len(right))):
        a = left[k] if k < len(left) else ""
        b = right[k] if k < len(right) else ""
        print(f"{a:40s} {'|' if a == b else '*'} {b}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=Path)
    ap.add_argument("function")
    ap.add_argument("--version", default="eur")
    ap.add_argument("--compilers", nargs="+", help="subset such as dsi/1.2p1 2.0/sp2p3 (default: all)")
    ap.add_argument("--flags", default="", help="extra flags, appended after the defaults")
    ap.add_argument("--base-flags", default=DEFAULT_FLAGS, help="replace the default flags")
    ap.add_argument("--show", metavar="COMPILER", help="print an instruction listing for this compiler")
    ap.add_argument("--symbol", help="symbol to read from the compiled object (default: the target name)")
    args = ap.parse_args()

    target = find_target(args.version, args.function)
    flags = f"{args.base_flags} {args.flags}".strip()
    if args.source.suffix in (".cpp", ".cp", ".cc"):
        flags = re.sub(r"-lang=\S+", "-lang=c++", flags)
    symbol = args.symbol or target.name
    if target.thumb and "-thumb" not in flags and "#pragma thumb" not in args.source.read_text():
        flags += " -thumb"
    print(f"{target.name}: {target.mode}, {len(target.code):#x} bytes at {target.address:#010x}")
    print(f"flags: {flags}")

    errors = set()
    with tempfile.TemporaryDirectory() as tmp:
        for compiler in compilers([args.show] if args.show else args.compilers):
            obj, error = compile_function(compiler, args.source.resolve(), flags, Path(tmp))
            if obj is None:
                if error not in errors:
                    print(f"  {compiler:14s} compile error:\n{error or '?'}")
                else:
                    print(f"  {compiler:14s} compile error (same as above)")
                errors.add(error)
                continue
            found = object_function(obj, symbol)
            if found is None:
                print(f"  {compiler:14s} no function named {symbol} in the object")
                continue
            code, masked = found
            same, total, exact = compare(target, code, masked)
            size_note = "" if len(code) == len(target.code) else f" (size {len(code):#x})"
            print(f"  {compiler:14s} {same:4d}/{total:<4d} {'MATCH' if exact else ''}{size_note}")
            if args.show:
                listing(target, code)
    return 0


if __name__ == "__main__":
    sys.exit(main())
