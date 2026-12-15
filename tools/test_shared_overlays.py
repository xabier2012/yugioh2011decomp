"""Independent checks for the two overlays at the same load address."""

import struct

import pytest
from check_shift import SHARED_SITES, check_shared_sites, expected_layout
from link_layout import link_layout

BASE = 0x022DC640


@pytest.mark.parametrize(
    "variant,code,data",
    [
        ("shift-ov047", 64, 0),
        ("shift-ov049", 0, 64),
        ("shift-shared", 64, 128),
    ],
)
def test_independent_growth(variant, code, data):
    script = """    __CODE_HI = ADDR(SPACE);
    SPACE : ORIGIN = AFTER(OV047, OV049)
    {
        OV047_TEXT_START = .;
        OV049_RODATA_START = .;
    }
"""
    linked = link_layout(script, variant)
    layout = expected_layout(variant, dict.fromkeys(["ov047", "ov048", "ov049"], ()))
    for module, section, size in (("ov047", "TEXT", code), ("ov049", "RODATA", data)):
        marker = f"{module.upper()}_{section}_START = .;\n"
        tail = linked.split(marker)[1].lstrip()
        if size:
            assert tail.startswith(f". = . + {size};")
        else:
            assert not tail.startswith(". = . +")
        assert layout.bases[module] == 0
        assert layout.displacement(module, BASE) == size
        assert layout.displacement(module, 0x022DE620) == size
    assert layout.bases["ov048"] == code


def test_itcm_table_cannot_follow_code():
    layout = expected_layout("shift-shared", {})
    original = struct.pack("<I", BASE)
    good = struct.pack("<I", BASE + 128)
    bad = struct.pack("<I", BASE + 64)
    check_shared_sites("itcm", 0x01FFD700, original, good, layout)
    with pytest.raises(SystemExit, match="ov049"):
        check_shared_sites("itcm", 0x01FFD700, original, bad, layout)


def test_internal_table_moves_with_code_and_keeps_addends():
    layout = expected_layout("shift-shared", {})
    original = bytearray(28)
    shifted = bytearray(64 + len(original))
    for offset, target in [(0, 0x022DCFBC), (16, 0x022DCC9C), (24, 0x022DD034)]:
        struct.pack_into("<I", original, offset, target + 0x2100)
        struct.pack_into("<I", shifted, offset + 64, target + 0x2100 + 64)
    check_shared_sites("ov047", 0x022DE5D8, original, shifted, layout)
    shifted[64] ^= 1
    with pytest.raises(SystemExit, match="ov047 literal"):
        check_shared_sites("ov047", 0x022DE5D8, original, shifted, layout)


def test_command_table_bytes():
    layout = expected_layout("shift-ov049", {})
    original = bytes(range(256))
    shifted = bytearray(64) + original
    check_shared_sites("ov049", BASE, original, shifted, layout)
    shifted[64 + 0x30] ^= 1
    with pytest.raises(SystemExit, match="table"):
        check_shared_sites("ov049", BASE, original, shifted, layout)
    with pytest.raises(SystemExit, match="table"):
        check_shared_sites("ov049", BASE, b"", b"", layout)


@pytest.mark.parametrize("module", ["main", "ov003", "ov031"])
def test_all_twelve_external_loads_per_module(module):
    layout = expected_layout("shift-shared", {})
    sites = [(site, target) for target, group in SHARED_SITES[module] for site in group]
    assert len({site for site, _ in sites}) == 12
    start = min(sites)[0]
    original = bytearray(max(sites)[0] - start + 4)
    shifted = bytearray(len(original))
    for site, target in sites:
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start, target + 64)
    check_shared_sites(module, start, original, shifted, layout)
    for site, target in sites:
        struct.pack_into("<I", shifted, site - start, target + 128)
        with pytest.raises(SystemExit, match=f"{site:#010x}"):
            check_shared_sites(module, start, original, shifted, layout)
        struct.pack_into("<I", shifted, site - start, target + 64)
