"""Generate objdiff.json with a comparison-only ARM mapping for the last participant ID pool.

Called by Ninja as objdiff_config.py OUTPUT COMPARISON DSD [objdiff arguments].
Only the original delink is read. The linker and dsd checks use the unmodified objects.
"""

import io
import json
import struct
import subprocess
import sys
from pathlib import Path

from elftools.elf.elffile import ELFFile

UNIT = "src/main/deck_participants"
MAPPER = "DeckList_MapIndexToParticipant"
POOL = 0x74C


def check_pool(code: bytes) -> None:
    """Verify all five PC-relative loads using the original signed jump offsets."""
    if len(code) != POOL + 20 or code[POOL - 2:POOL] != b"\x08\xbd":
        raise ValueError("unexpected participant mapper return or size")
    for slot, row in enumerate((279, 281, 282, 284, 285)):
        offset, = struct.unpack_from("<h", code, 0x18 + row * 2)
        pc = 0x1A + offset
        if not 0x560 <= pc < POOL or pc % 2:
            raise ValueError(f"invalid participant branch for row {row}")
        ins, = struct.unpack_from("<H", code, pc)
        target = ((pc + 4) & ~3) + (ins & 255) * 4
        if ins >> 8 != 0x49 or target != POOL + slot * 4:
            raise ValueError(f"unexpected participant literal for row {row}")


def map_pool(original: bytes) -> bytes:
    """Split the Thumb range at the final pool without changing any section contents except .symtab."""
    elf = ELFFile(io.BytesIO(original))
    symbols = elf.get_section_by_name(".symtab")
    mapper, = symbols.get_symbol_by_name(MAPPER)
    section = mapper["st_shndx"]
    if elf.elfclass != 32 or not elf.little_endian or elf["e_machine"] != "EM_ARM" or mapper["st_value"] & ~1:
        raise ValueError("expected the participant mapper first in ARM ELF32")
    check_pool(elf.get_section(section).data()[:mapper["st_size"]])
    marks = {s["st_value"]: (i, s) for i, s in enumerate(symbols.iter_symbols())
             if s["st_shndx"] == section and s.name in ("$t", "$d", "$a")}
    if POOL in marks and marks[POOL][1].name == "$d":
        return original
    # dsd emits a separate $d for every word of the first pool. Move its last
    # redundant marker to the second pool, preserving all ELF symbol indices.
    if any(marks[at][1].name != "$d" for at in range(0x51C, 0x560, 4)):
        raise ValueError("unexpected first participant pool")
    if marks[0x560][1].name != "$t" or marks[0x760][1].name != "$t" or POOL in marks:
        raise ValueError("unexpected Thumb boundaries around participant pool")
    index, marker = marks[0x55C]
    if marker["st_size"] or marker["st_info"]["type"] != "STT_NOTYPE" or marker["st_info"]["bind"] != "STB_LOCAL":
        raise ValueError("expected a local ARM mapping symbol")
    offset = symbols["sh_offset"] + index * symbols["sh_entsize"] + 4  # Elf32_Sym.st_value
    return original[:offset] + struct.pack("<I", POOL) + original[offset + 4:]


def main():
    output, comparison = map(Path, sys.argv[1:3])
    project = json.loads(subprocess.check_output([*sys.argv[3:], "--stdout"]))
    unit, = (u for u in project["units"] if u["name"] == UNIT)
    source = Path(unit["target_path"])
    if comparison.resolve() in (source.resolve(), Path(unit["base_path"]).resolve()):
        raise ValueError("use a separate comparison object")
    comparison.parent.mkdir(parents=True, exist_ok=True)
    comparison.write_bytes(map_pool(source.read_bytes()))
    unit["target_path"] = comparison.as_posix()
    output.write_text(json.dumps(project, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
