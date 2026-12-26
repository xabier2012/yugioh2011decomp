"""Regression cases for relocation coverage and listings in the fast compiler comparison."""

import pytest
from mwcc_scan import (
    Function,
    JumpTable,
    Reference,
    Target,
    align,
    code_spans,
    compare,
    instructions,
    listing,
    one_line,
    target_reference,
    thumb_tables,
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


# Thumb switch with an unsigned range check. The index is in r1 and
# the add to pc uses r0, so a change of either register matters.
HALFWORDS = bytes.fromhex("4818 7844 c088 0004 0014 8744")
BYTES = bytes.fromhex("081c 7844 8079 0004 0014 8744")


@pytest.mark.parametrize("guard", ["0229 08d8", "0229 00d9 07e0", "0229 01d9 00f0 06f8"])
def test_thumb_switch_relative_halfwords(guard):
    prefix = bytes.fromhex(guard) + HALFWORDS
    # Backward branch to the comparison, then two cases sharing a destination.
    pos = len(prefix)
    code = prefix + (-pos - 2).to_bytes(2, "little", signed=True) + bytes.fromhex("0400 0400 7047")
    table, = thumb_tables(code, set())
    assert table == JumpTable(pos, 2, (0, pos + 6, pos + 6))
    rows = instructions(code, 0x02000402, True, set())
    assert rows[-4:] == [
        (".short", f"[0] +{pos:#x} -> +0x0"),
        (".short", f"[1] +{pos + 2:#x} -> +{pos + 6:#x}"),
        (".short", f"[2] +{pos + 4:#x} -> +{pos + 6:#x}"),
        ("bx", "lr"),
    ]


def test_only_the_skipped_long_branch_may_be_relocated():
    code = bytes.fromhex("0129 01d9 00f0 06f8") + HALFWORDS + bytes.fromhex("0200 0200 7047")
    mask = set(range(4, 8))
    assert not thumb_tables(code, mask)
    assert not thumb_tables(code, mask | {20}, {4})
    literal = instructions(code, 0, True, mask, {4: Reference("Word", True)})
    assert not any(m == ".short" for m, _ in literal)
    rows = instructions(code, 0, True, mask, {4: Reference("Default", False)})
    assert ("bl", "+0x4 Default") in rows
    assert rows[-3:] == [(".short", "[0] +0x14 -> +0x18"), (".short", "[1] +0x16 -> +0x18"), ("bx", "lr")]


def test_byte_switch_shows_padding_and_preserves_a_following_call():
    code = bytes.fromhex("0229 08d8") + BYTES + bytes.fromhex("02 06 02 55 00f000f8 7047")
    refs = {20: Reference("After", False)}
    rows = instructions(code, 0, True, set(range(20, 24)), refs)
    assert rows[-6:] == [
        (".byte", "[0] +0x10 -> +0x14"), (".byte", "[1] +0x11 -> +0x18"),
        (".byte", "[2] +0x12 -> +0x14"), (".byte", "+0x13 0x55 (padding)"),
        ("bl", "+0x14 After"), ("bx", "lr"),
    ]
    assert not any("->" in args for _, args in instructions(code, 0, False, set()))
    line = one_line(Function("Example", True, code, [(0, len(code))], refs))
    assert ".byte [2] +0x12 -> +0x14" in line and line.endswith("bl After; bx lr")


def test_unsigned_byte_offset_and_two_tables():
    # LDRB followed by a 16-bit sign extension keeps bit seven positive.
    first = bytes.fromhex("0129 08d8") + BYTES + bytes.fromhex("80 00")
    second = bytes.fromhex("0129 08d8") + HALFWORDS + bytes.fromhex("0200 0200 7047")
    code = first + second + bytes(108)
    assert thumb_tables(code, set()) == [JumpTable(16, 1, (146, 18)), JumpTable(34, 2, (38, 38))]


@pytest.mark.parametrize("offset, value", [
    (0, 0xFF),   # Too many slots for the function.
    (1, 0x28),   # Bounds check on another register.
    (3, 0xD1),   # Not an unsigned range check.
    (4, 0x08),   # Index not doubled.
    (6, 0x79),   # ADD uses a different register.
    (8, 0x80),   # Wrong load displacement.
    (10, 0x09),  # Shift on r1.
    (12, 0x01),  # Sign extension into r1.
    (14, 0x8F),  # Final branch uses r1.
    (16, 0),     # Destination in the table.
    (16, 3),     # Odd destination.
    (16, 4),     # Destination past the function.
])
def test_unproven_switch_stays_code(offset, value):
    data = bytearray(bytes.fromhex("0129 08d8") + HALFWORDS + bytes.fromhex("0200 0200 7047"))
    data[offset] = value
    assert not thumb_tables(bytes(data), set())


@pytest.mark.parametrize("offset", [0, 12, 16])
def test_switch_cannot_overlap_a_relocation(offset):
    data = bytes.fromhex("0129 08d8") + HALFWORDS + bytes.fromhex("0200 0200 7047")
    assert not thumb_tables(data, set(range(offset, offset + 4)))


@pytest.mark.parametrize("mode", ["$t", "$a"])
def test_compact_listing_resumes_after_inline_data(mode):
    thumb = mode == "$t"
    before = "0048 01e0" if thumb else "04001fe5"
    after = "7047 7047" if thumb else "1eff2fe1"
    code = bytes.fromhex(f"{before} 00000000 {after} 00000000")
    spans = code_spans(len(code), [(4, "$d"), (8, mode), (12, "$d")])
    assert spans == [(0, 4), (8, 12)]
    line = one_line(Function("Example", thumb, code, spans, {4: Reference("gState", True)}))
    assert line.endswith("bx lr") and "movs" not in line and "andeq" not in line
    if thumb:
        assert "ldr r0, =gState" in line
