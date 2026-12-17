"""Verify the mapping hint comes from the original branches and loads."""

import struct

import pytest
from objdiff_config import check_pool


def mapper():
    code = bytearray(0x760)
    code[0x74A:0x74C] = b"\x08\xbd"
    for row, pc, load in (
        (279, 0x70C, 0x490F),
        (281, 0x714, 0x490E),
        (282, 0x718, 0x490E),
        (284, 0x720, 0x490D),
        (285, 0x724, 0x490D),
    ):
        struct.pack_into("<h", code, 0x18 + 2 * row, pc - 0x1A)
        struct.pack_into("<H", code, pc, load)
    return code


def test_table_destinations_and_loads():
    check_pool(mapper())


@pytest.mark.parametrize("offset", [0x246, 0x70C, 0x714, 0x718, 0x720, 0x724, 0x74A])
def test_changed_branch_load_or_return(offset):
    code = mapper()
    code[offset] ^= 1
    with pytest.raises(ValueError):
        check_pool(code)


def test_truncated_literal_pool():
    with pytest.raises(ValueError, match="size"):
        check_pool(mapper()[:-4])
