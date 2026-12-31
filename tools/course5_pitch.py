"""Redirect one checked ARM call in the mod link, keeping dsd's input object intact."""

import io
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile

# The player path multiplies a normalized course 5 offset by 1000 in Q12.
CALLER = "Race_UpdateDriverEffects"
TARGET = "Race_ScaleCourse5Pitch"
CALL_OFFSET = 0x718


def redirect(data: bytes) -> bytes | None:
    """Add an undefined symbol to a copy of the object containing the pitch calculation."""
    elf = ELFFile(io.BytesIO(data))
    symbols = elf.get_section_by_name(".symtab")
    matches = [s for s in symbols.get_symbol_by_name(CALLER) or [] if s["st_shndx"] != "SHN_UNDEF"]
    if not matches:
        return None
    if (elf.elfclass != 32 or not elf.little_endian or elf["e_machine"] != "EM_ARM"
            or elf["e_type"] != "ET_REL" or len(matches) != 1 or symbols.get_symbol_by_name(TARGET)):
        raise ValueError("unexpected race effects object")
    caller = matches[0]
    code = elf.get_section_by_name(".text")
    relocs = elf.get_section_by_name(".rela.text")
    site = caller["st_value"] + CALL_OFFSET
    if (caller["st_shndx"] != elf.get_section_index(".text") or caller["st_size"] != 0xC28
            or relocs is None or relocs["sh_info"] != caller["st_shndx"]
            or relocs["sh_link"] != elf.get_section_index(".symtab")
            or code.data()[site - 4:site + 4] != struct.pack("<II", 0xE3A019FA, 0xEBFFFFFE)):
        raise ValueError("expected the original course 5 pitch scale and ARM call")
    calls = [(i, r) for i, r in enumerate(relocs.iter_relocations()) if r["r_offset"] == site]
    if len(calls) != 1:
        raise ValueError("expected one course 5 pitch relocation")
    index, call = calls[0]
    if (call["r_info_type"] != 1 or call["r_addend"] != -8
            or symbols.get_symbol(call["r_info_sym"]).name != "FX_Mul"):
        raise ValueError("expected an ARM call to FX_Mul")

    # Keep section indices and all existing symbol indices. Only the two expanded
    # tables move. The instruction bytes and RELA addend remain unchanged.
    result = bytearray(data)

    def extend(section_index, extra):
        section = elf.get_section(section_index)
        result.extend(bytes(-len(result) % max(1, section["sh_addralign"])))
        header = elf["e_shoff"] + section_index * elf["e_shentsize"]
        struct.pack_into("<II", result, header + 16, len(result), section.data_size + len(extra))
        result.extend(section.data())
        result.extend(extra)

    strings = symbols["sh_link"]
    name = elf.get_section(strings).data_size
    extend(strings, TARGET.encode("ascii") + b"\0")
    # ELF32 global undefined symbol. Let mwld resolve the new C function.
    extend(elf.get_section_index(".symtab"), struct.pack("<IIIBBH", name, 0, 0, 0x10, 0, 0))
    info = symbols.num_symbols() << 8 | call["r_info_type"]
    struct.pack_into("<I", result, relocs["sh_offset"] + index * relocs["sh_entsize"] + 4, info)
    return bytes(result)


def pitch_layout(script: str, objects: Path, directory: Path) -> str:
    """Find the caller by symbol, since dsd can renumber gaps as other units land."""
    lines = objects.read_text(encoding="utf-8").splitlines()
    matches = []
    for i, line in enumerate(lines):
        path = Path(line.strip('"').replace("\\", "/"))
        if path.name.startswith("_dsd_gap@ov029_"):
            updated = redirect(path.read_bytes())
            if updated is not None:
                matches.append((i, path, updated))
    if len(matches) != 1:
        raise ValueError("expected one delinked Race_UpdateDriverEffects in overlay 29")
    index, original, data = matches[0]
    copy = directory / "race_effects_mod.o"
    extra = directory / "course5_pitch.o"
    lines[index] = f'"{copy}"'
    lines.append(f'"{extra}"')
    marker = "        OV029_TEXT_END = .;"
    if script.count(marker) != 1 or script.count(original.name + "(.text)") != 1:
        raise ValueError("unexpected overlay 29 layout")
    script = script.replace(original.name + "(", copy.name + "(")
    copy.write_bytes(data)
    (directory / "objects.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return script.replace(marker, f"        {extra.name}(.text)\n        . = ALIGN(4);\n{marker}")
