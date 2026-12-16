"""Regression cases for relocation coverage in the fast compiler comparison."""

import pytest
from mwcc_scan import Target, compare


@pytest.mark.parametrize("offset", [0, 2])
def test_shifted_thumb_call_masks_both_neighbors(offset):
    original = set(range(offset, offset + 4))
    compiled = set(range(2 - offset, 6 - offset))
    target = Target("example", "thumb", 0x02000000, bytes(6), original)
    assert compare(target, b"\xff" * 6, compiled) == (3, 3, False)


def test_arm_relocation_must_exist_on_both_sides():
    target = Target("example", "arm", 0x02000000, bytes(8), set(range(4)))
    code = b"\xff" * 4 + bytes(4)
    assert compare(target, code, set()) == (2, 2, False)
    assert compare(target, code, set(range(4))) == (2, 2, True)
    assert compare(target, b"\xff" * 8, set(range(4))) == (1, 2, False)
