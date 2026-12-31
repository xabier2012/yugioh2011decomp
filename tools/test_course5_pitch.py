"""Check the mod-only course 5 call redirect without a game image."""

import io
import struct

import pytest
from course5_pitch import CALL_OFFSET, CALLER, TARGET, pitch_layout, redirect
from elftools.elf.elffile import ELFFile


def fixture(original="FX_Mul", site=CALL_OFFSET, caller=CALLER):
    """Minimal ELF32 with a second call to the original target."""
    data = bytearray(52)
    names = bytearray(b"\0")
    headers = [bytes(40)]

    def intern(text):
        start = len(names)
        names.extend(text.encode() + b"\0")
        return start

    def section(name, kind, body, link=0, info=0, stride=0):
        data.extend(bytes(-len(data) % 4))
        headers.append(struct.pack("<10I", intern(name), kind, 0, 0, len(data), len(body), link, info, 4, stride))
        data.extend(body)

    code = bytearray(0xC28)
    struct.pack_into("<II", code, CALL_OFFSET - 4, 0xE3A019FA, 0xEBFFFFFE)
    section(".text", 1, code)
    section(".rela.text", 4, struct.pack("<IIiIIi", 16, 0x201, -8, site, 0x201, -8), 3, 1, 12)
    symbols = bytes(16) + struct.pack("<IIIBBH", intern(caller), 0, len(code), 0x12, 0, 1)
    symbols += struct.pack("<IIIBBH", intern(original), 0, 0, 0x20, 0, 0)
    section(".symtab", 2, symbols, 4, 1, 16)
    section(".strtab", 3, bytes(names) + b".strtab\0")
    data.extend(bytes(-len(data) % 4))
    struct.pack_into("<16sHHIIIIIHHHHHH", data, 0, b"\x7fELF\x01\x01\x01", 1, 40, 1, 0, 0, len(data), 0,
                     52, 0, 0, 40, len(headers), 4)
    return bytes(data) + b"".join(headers)


def test_redirect_only_one_relocation():
    data = fixture()
    original = ELFFile(io.BytesIO(data))
    updated = ELFFile(io.BytesIO(redirect(data)))
    assert original.get_section_by_name(".text").data() == updated.get_section_by_name(".text").data()
    names = updated.get_section_by_name(".symtab")
    calls = updated.get_section_by_name(".rela.text").iter_relocations()
    assert [(r["r_offset"], names.get_symbol(r["r_info_sym"]).name, r["r_addend"]) for r in calls] == [
        (16, "FX_Mul", -8), (CALL_OFFSET, TARGET, -8),
    ]


def test_reject_changed_target_or_site():
    assert redirect(fixture(caller="other")) is None
    with pytest.raises(ValueError, match="FX_Mul"):
        redirect(fixture(original="FX_Div"))
    with pytest.raises(ValueError, match="relocation"):
        redirect(fixture(site=CALL_OFFSET + 4))


def test_mod_uses_copy_and_keeps_other_objects(tmp_path):
    gap = tmp_path / "_dsd_gap@ov029_47.o"
    gap.write_bytes(fixture())
    objects = tmp_path / "objects.txt"
    original = f'"{gap}"\n"other.o"\n'
    objects.write_text(original)
    directory = tmp_path / "mod"
    directory.mkdir()
    script = f"        {gap.name}(.text)\n        OV029_TEXT_END = .;\n        {gap.name}(.data)\n"
    layout = pitch_layout(script, objects, directory)
    assert gap.read_bytes() == fixture()
    assert objects.read_text() == original
    assert "race_effects_mod.o(.text)" in layout and "race_effects_mod.o(.data)" in layout
    assert layout.index("course5_pitch.o(.text)") < layout.index("OV029_TEXT_END")
    assert (directory / "objects.txt").read_text().splitlines() == [
        f'"{directory / "race_effects_mod.o"}"', '"other.o"', f'"{directory / "course5_pitch.o"}"',
    ]
