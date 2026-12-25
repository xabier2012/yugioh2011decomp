"""Regression cases for relocation coverage and listings in the fast compiler comparison."""

import pytest
from mwcc_scan import (
    Reference,
    Target,
    align,
    compare,
    instructions,
    listing,
    target_reference,
)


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


def test_inline_thumb_pool_retains_call_on_each_side():
    # The upper halfword of this literal looks like the start of a Thumb BL.
    code = bytes.fromhex("00f000f8 341200f0 00f000f8 7047")
    refs = {0: Reference("Begin", False), 4: Reference("gState", True), 8: Reference("End", False)}
    assert instructions(code, 0x02000000, True, set(range(12)), refs) == [
        ("bl", "+0x0 Begin"), (".word", "+0x4 gState"), ("bl", "+0x8 End"), ("bx", "lr"),
    ]


def test_mask_only_thumb_listing_groups_both_halves_of_each_word():
    code = bytes.fromhex("0020 00000000 00f000f8 7047")
    assert instructions(code, 0, True, set(range(2, 10))) == [
        ("movs", "r0, #0"), (".word", ""), ("bl", ""), ("bx", "lr"),
    ]


def test_relocated_literal_can_look_like_a_branch():
    code = bytes.fromhex("000000eb 000000eb")
    refs = {0: Reference("gWord", True), 4: Reference("Call", False)}
    assert instructions(code, 0, False, set(range(8)), refs) == [
        (".word", "+0x0 gWord"), ("bl", "+0x4 Call"),
    ]


def test_different_calls_at_same_site_are_visible(capsys):
    code = bytes.fromhex("00f000f8")
    mask = set(range(4))
    left = instructions(code, 0, True, mask, {0: Reference("Write", False)})
    right = instructions(code, 0, True, mask, {0: Reference("Pad", False)})
    same, longest, opcodes = align(left, right)
    assert same == longest == 1
    listing(left, right, opcodes)
    assert capsys.readouterr().out.splitlines()[1].split() == ["bl", "+0x0", "Write", "~", "bl", "+0x0", "Pad"]


def test_relocation_names_use_target_module_and_thumb_bit(tmp_path):
    names = {}
    for number in (3, 5):
        folder = tmp_path / "overlays" / f"ov{number:03}"
        folder.mkdir(parents=True)
        (folder / "symbols.txt").write_text(
            f"Start{number} kind:function(thumb,size=0x8) addr:0x02141700\n"
            "gTable kind:data addr:0x02141708\n"
            "gByte kind:data addr:0x02141709\n"
        )
        line = f"from:0x02000004 kind:load to:0x02141701 module:overlay({number})"
        assert target_reference(tmp_path, line, names) == Reference(f"Start{number}", True)
    ref = "from:0x02000008 kind:load to:0x02141709 add:0x4 module:overlay(3)"
    assert target_reference(tmp_path, ref, names) == Reference("gByte+0x4", True)
    assert target_reference(tmp_path, ref.replace("709", "70b"), names) == Reference("overlay(3):0x0214170b+0x4", True)


def test_overlay_number_and_linker_constant_are_data(tmp_path):
    overlay = "from:0x02000000 kind:overlay_id to:0x00000005 module:overlay(5)"
    assert target_reference(tmp_path, overlay, {}) == Reference("overlay(5)", True)
    const = "from:0x02000004 kind:link_time_const(__CODE_HI)"
    assert target_reference(tmp_path, const, {}) == Reference("link_time_const(__CODE_HI)", True)
