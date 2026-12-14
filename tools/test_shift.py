"""Small independent checks for shift calculations. Run with python -m pytest tools/test_shift.py."""

import struct

import pytest
from check_shift import check_callbacks, destination
from fix_header_crc import SECURE_AREA_CRC, crc16, secure_crc


def test_secure_crc_with_opaque_prefix():
    # Simulate the encrypted prefix with bytes unavailable to the build.
    prefix = bytes(range(256)) * 8
    base = bytearray(0x8000)
    struct.pack_into("<I", base, 0x20, 0x4000)
    struct.pack_into("<H", base, SECURE_AREA_CRC, crc16(prefix + base[0x4800:]))
    edited = base.copy()
    edited[0x4800] = 1
    edited[0x4B98] = 0x80
    edited[0x7FFF] = 0x42
    assert secure_crc(base, edited) == crc16(prefix + edited[0x4800:])
    edited[0x47FF] = 1
    with pytest.raises(ValueError):
        secure_crc(base, edited)


@pytest.mark.parametrize("kind, address, instruction, target", [
    ("arm_call", 0x1000, 0xEBFFFFFE, 0x1000),
    ("arm_call_thumb", 0x1000, 0xFB000000, 0x100A),
    ("thumb_call", 0x1002, 0xFFFEF7FF, 0x1002),
    ("thumb_call_arm", 0x1002, 0xE800F000, 0x1004),
])
def test_branch_destination(kind, address, instruction, target):
    assert destination(kind, address, instruction) == target


def test_new_game_rejects_an_alias_that_moves_with_the_wrong_overlay():
    # The callback lives downstream of ov001. Other overlays alias the same
    # address in the base ROM but move only with main.
    address = 0x021522C8
    original = struct.pack("<I", 0x0217D094)
    bases = {"ov031": 192}
    check_callbacks("ov002", address, original, struct.pack("<I", 0x0217D094 + 192), bases)
    with pytest.raises(SystemExit, match="ov002"):
        check_callbacks("ov002", address, original, struct.pack("<I", 0x0217D094 + 128), bases)
