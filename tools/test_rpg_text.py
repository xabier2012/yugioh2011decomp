"""Synthetic tests for the two RPG message archives."""

import json
import struct
import sys
from pathlib import Path

import pac
import pytest
import rpg_text as rpg

INDEX = struct.pack("<3I", 0, 4, 8)


def row(i, text):
    return json.dumps({"id": i, "text": text}, ensure_ascii=False)


@pytest.mark.parametrize(
    "language,text,encoded",
    [
        ("e", "test", b"test"),
        ("f", "œ", b"\x9c"),
        ("g", "„A“", b"\x84A\x93"),
        ("i", "è", b"\xe8"),
        ("s", "ñ–", b"\xf1\x96"),
        ("j", "あ", b"\x82\xa0"),
        ("k", "가", b"\xb0\xa1"),
    ],
)
def test_offsets_are_bytes_and_include_a_sentinel(language, text, encoded):
    lines = [row(0, "@M" + text + "\r\n@F\n"), row(1, "")]
    index, data = rpg.build_files(language, INDEX, reversed(lines))
    raw = b"@M" + encoded + b"\r\n@F\n"
    block = raw + bytes(4 - len(raw) % 4)
    assert data == block + bytes(4)
    assert index == struct.pack("<3I", 0, len(block), len(block) + 4)
    assert rpg.export_lines(language, index, data) == lines
    assert rpg.build_files(language, index, lines) == (index, data)


def test_caption_control_and_multibyte_trail():
    assert list(rpg.caption_steps("j", b"\\co05\x81\\A")) == [
        (7, 2, 0, 5, b"\x81\\"),
        (8, 3, 0, 5, b"A"),
        (9, 3, 0, 5, None),
    ]


def test_caption_localized_glyphs():
    assert list(rpg.caption_steps("k", b"-A0z \xb8\xe7")) == [
        (1, 2, 0, 15, b"\x81\x7c"),
        (2, 4, 0, 15, b"\x82\x60"),
        (3, 6, 0, 15, b"\x82\x4f"),
        (4, 8, 0, 15, b"\x82\x9a"),
        (5, 9, 0, 15, b" "),
        (7, 11, 0, 15, b"\xb8\xe7"),
        (8, 11, 0, 15, None),
    ]
    assert [step[-1] for step in rpg.caption_steps("s", b"\xed\xb7\xbc\xbd")] == [
        b"\xed", b"\x95", b"\x8c", b"\x9c", None,
    ]


@pytest.mark.parametrize("profile, first, offset", [(0, b"A", 3), (1, b"B", 6)])
def test_caption_alternatives_and_restore(profile, first, offset):
    controls = []
    steps = list(rpg.caption_steps("e", b"@MA@FB@OC", profile=profile, controls=controls))
    assert steps == [(offset, 1, 0, 15, first), (9, 2, 0, 15, b"C"), (10, 2, 0, 15, None)]
    assert controls == [
        (3, ord("M"), ord("A"), 1 - profile, 1),
        (6, ord("F"), ord("B"), profile, 1),
        (9, ord("O"), ord("C"), 1, 1),
    ]


def test_caption_skips_bytes_until_a_direct_lf():
    def hidden(text):
        return list(rpg.caption_steps("e", text, profile=1))

    assert hidden(b"@MA\nD") == [(4, 0, 1, 15, None), (5, 1, 1, 15, b"D"), (6, 1, 1, 15, None)]
    assert hidden(b"@MA\r\nD") == [(7, 0, 0, 15, None)]
    assert hidden(b"@M\nD") == [(5, 0, 0, 15, None)]
    assert hidden(b"@M@FA@OC")[0] == (8, 1, 0, 15, b"C")
    assert hidden(b"@M\\co09A@FZ@O!")[0] == (11, 1, 0, 15, b"Z")
    assert hidden(b"@M") == [(4, 0, 0, 15, None)]


def test_caption_language_and_trailing_at_sign():
    steps = rpg.caption_steps("k", b"@EA@J\x81\x40@0C")
    assert [s[-1] for s in steps] == [b"A", b"\x81@", b"\x82\x62", None]
    assert next(rpg.caption_steps("e", b"@M@F")) == (3, 1, 0, 15, b"@")
    with pytest.raises(ValueError, match="unsupported"):
        list(rpg.caption_steps("e", b"@XQ"))


def test_caption_player_name_keeps_body_cursor_and_restores_font():
    controls = []
    frames = rpg.caption_frames("k", b"\\co03\\Na0001Z", player=("j", b"X\x82\xa0"), controls=controls)
    assert list(frames) == [
        (12, 1, 0, 3, b"X", 3),
        (12, 3, 0, 3, b"\x82\xa0", 5),
        (12, 3, 0, 3, None, 8),
        (13, 5, 0, 3, b"\x82\x79", None),
        (14, 5, 0, 3, None, None),
    ]
    assert controls == [(3, ord("J"), ord("X"), 1, 0), (8, ord("O"), 0, 1, 6)]


def test_caption_hidden_and_repeated_player_names():
    text = b"@M\\Na0001@FX@O\\Na0001!"
    for bit, expected in ((0, b"MAXMAX!"), (1, b"XMAX!")):
        steps = rpg.caption_steps("e", text, profile=bit, player=("s", b"MAX"))
        assert b"".join(glyph for *_, glyph in steps if glyph) == expected
    assert list(rpg.caption_steps("e", b"@M\\Na0001@OZ", profile=1)) == [
        (12, 1, 0, 15, b"Z"), (13, 1, 0, 15, None),
    ]


@pytest.mark.parametrize("ticks", [0, 1, 2, 30, 60, 999])
def test_caption_wait_counts_the_dispatch_update(ticks):
    text = b"A\\wa%03dZ" % ticks
    frames = list(rpg.caption_updates("e", text))
    assert frames[0] == (1, 1, 0, 15, b"A", None, None)
    assert frames[1:-2] == [(7, 1, 0, 15, None, None, n) for n in reversed(range(ticks))]
    assert frames[-2:] == [(8, 2, 0, 15, b"Z", None, None), (9, 2, 0, 15, None, None, None)]


def test_caption_wait_cap_applies_to_each_command():
    frames = list(rpg.caption_updates("e", b"A\\wa000\\wa001\\wa300B\\wa002C", wait_cap=3))
    assert [(f[0], f[-1]) for f in frames if f[-1] is not None] == [
        (13, 0), (19, 2), (19, 1), (19, 0), (26, 1), (26, 0),
    ]
    assert [f[4] for f in frames if f[4]] == [b"A", b"B", b"C"]


def test_caption_waits_across_branches_and_pages():
    text = b"@M\\wa002@F\\wa001@OZ\\wa002"
    for bit, expected in ((0, [1, 0, 1, 0]), (1, [0, 1, 0])):
        frames = list(rpg.caption_updates("e", text, profile=bit))
        assert [f[-1] for f in frames if f[-1] is not None] == expected
        assert [f[4] for f in frames if f[4]] == [b"Z"]
    assert list(rpg.caption_steps("e", b"A" * 120 + b"\\wa001Z"))[-3:] == [
        (126, 0, 0, 15, None), (127, 1, 0, 15, b"Z"), (128, 1, 0, 15, None),
    ]


@pytest.mark.parametrize("digits", [b"00", b"09", b"99"])
def test_caption_system_insert_uses_script_selection(digits):
    controls = []
    frames = rpg.caption_frames("e", b"\\co03\\It" + digits + b"Z", system=b"AB", controls=controls)
    assert list(frames) == [
        (10, 1, 0, 3, b"A", 1), (10, 2, 0, 3, b"B", 2), (10, 2, 0, 3, None, 3),
        (11, 3, 0, 3, b"Z", None), (12, 3, 0, 3, None, None),
    ]
    assert controls == []


def test_caption_system_insert_empty_hidden_and_truncated():
    assert list(rpg.caption_frames("e", b"\\It00", system=b"")) == [
        (5, 0, 0, 15, None, 1), (6, 0, 0, 15, None, None),
    ]
    assert next(rpg.caption_steps("e", b"@M\\It00@OZ", profile=1)) == (10, 1, 0, 15, b"Z")
    frames = rpg.caption_frames("j", b"A" * 118 + b"\\It00Z", system=b"\x82\xa0X")
    assert list(frames)[-3:] == [
        (123, 0, 3, 15, b"\x82\xa0", 2), (124, 1, 0, 15, b"Z", None), (125, 1, 0, 15, None, None),
    ]


@pytest.mark.parametrize("system,reason", [
    (None, "required"), (b"A\0B", "invalid"), (b"A" * 256, "invalid"), (b"@M", "unsupported"),
])
def test_caption_system_insert_limits(system, reason):
    with pytest.raises(ValueError, match=reason):
        list(rpg.caption_steps("e", b"\\It00", system=system))


def test_caption_card_and_system_use_different_sources():
    frames = rpg.caption_frames("e", b"\\Nd00\\It00\\Nd99", card=b"C", system=b"S")
    assert list(frames) == [
        (5, 1, 0, 15, b"C", 1), (5, 1, 0, 15, None, 2),
        (10, 2, 0, 15, b"S", 1), (10, 2, 0, 15, None, 2),
        (15, 3, 0, 15, b"C", 1), (15, 3, 0, 15, None, 2),
        (16, 3, 0, 15, None, None),
    ]
    assert next(rpg.caption_steps("j", b"\\Nd00", card=b"\x82\xa0")) == (5, 2, 0, 15, b"\x82\xa0")
    assert next(rpg.caption_steps("e", b"@M\\Nd00@OZ", profile=1)) == (10, 1, 0, 15, b"Z")


@pytest.mark.parametrize("text,card,reason", [
    (b"\\Nd00", None, "card name required"), (b"\\Nd09", b"A\0B", "invalid card name"),
    (b"\\Nd00", b"A" * 256, "invalid card name"), (b"\\Nd00", b"@O", "unsupported"),
    (b"\\Nd0", b"A", "unsupported"), (b"\\Nd0X", b"A", "unsupported"),
])
def test_caption_card_insert_limits(text, card, reason):
    with pytest.raises(ValueError, match=reason):
        list(rpg.caption_steps("e", text, system=b"S", card=card))


@pytest.mark.parametrize("number,value", [
    (-1, b""), (0, b""), (1, b"1"), (10, b"10"), (100, b"100"), (1000, b"1000"), (9999, b"9999"),
])
def test_caption_number_skips_all_leading_zeros(number, value):
    frames = list(rpg.caption_frames("e", b"\\Ig00Z", number=number))
    assert b"".join(row[4] or b"" for row in frames) == value + b"Z"
    assert frames[-3] == (5, len(value), 0, 15, None, len(value) + 1)


@pytest.mark.parametrize("number", [None, True, -2, 10000])
def test_caption_number_limits(number):
    with pytest.raises(ValueError, match="caption number"):
        list(rpg.caption_steps("e", b"\\Ig00", number=number))


def test_caption_name_cut_off_by_page_break():
    # The next page resumes after the escape. The skipped @O leaves the Latin font active.
    prefix = b"X" * 59 + b"\\Na0001"
    controls = []
    steps = list(rpg.caption_frames("k", prefix + b"Y", player=("e", b"MAX"), controls=controls))
    assert steps[-4:] == [
        (66, 39, 2, 15, b"M", 3),
        (66, 0, 3, 15, b"A", 4),
        (67, 1, 0, 15, b"Y", None),
        (68, 1, 0, 15, None, None),
    ]
    assert controls == [(3, ord("E"), ord("M"), 1, 1)]
    assert list(rpg.caption_frames("k", prefix, player=("e", b"MAX"))) == steps[:-2]


@pytest.mark.parametrize("player,reason", [
    (None, "required"), (("e", b""), "invalid"), (("x", b"X"), "invalid"),
    (("s", b"M\0X"), "invalid"), (("j", b"\x82"), "truncated"), (("e", b"A@O"), "unsupported"),
])
def test_caption_player_name_limits(player, reason):
    with pytest.raises(ValueError, match=reason):
        list(rpg.caption_steps("e", b"\\Na0001", player=player))


def test_caption_name_requires_exact_argument():
    with pytest.raises(ValueError, match="unsupported"):
        list(rpg.caption_steps("e", b"\\Na0010", player=("e", b"MAX")))
    # Export validation cannot assume the name from a particular save file.
    with pytest.raises(ValueError, match="player name required"):
        rpg.check_caption_end("e", b"X" * 248 + b"\\Na0001\0")


def test_caption_both_profiles_must_fit():
    # 240 visible columns on each path. One extra visible column makes
    # confirmation peek into the next buffer on just one of the paths.
    full = b"@MABCD@FWXYZ@O\\co03" + b"A" * 236
    assert len(full) == 255
    rpg.check_caption_end("e", full + b"\0")
    for profile, prefix in enumerate((b"@MABCD@FXYZ", b"@MABC@FWXYZ")):
        with pytest.raises(ValueError, match=f"profile {profile}"):
            rpg.check_caption_end("e", prefix + b"@O\\co03" + b"A" * 237 + b"\0")
    for profile, tag in enumerate((b"@F", b"@M")):
        rpg.check_caption_end("e", b"A" * 251 + tag + b"\0\0\0")
        with pytest.raises(ValueError, match=f"profile {profile}"):
            rpg.check_caption_end("e", b"A" * 252 + tag + b"\0\0")


def test_caption_wrap_and_line_break():
    assert list(rpg.caption_steps("e", b"A" * 40 + b"B\\n\\co07Z"))[-5:] == [
        (40, 0, 1, 15, b"A"),
        (41, 1, 1, 15, b"B"),
        (43, 0, 2, 15, None),
        (49, 1, 2, 7, b"Z"),
        (50, 1, 2, 7, None),
    ]


@pytest.mark.parametrize("text, reason", [
    (b"\\wa01", "unsupported"), (b"\\wa0A0", "unsupported"),
    (b"\\It0", "unsupported"), (b"\\It1X", "unsupported"),
    (b"\\co0", "unsupported"), (b"\\coA5", "unsupported"), (b"@", "unsupported"),
    (b"\x81", "truncated"),
])
def test_caption_limits(text, reason):
    with pytest.raises(ValueError, match=reason):
        list(rpg.caption_steps("j", text))


@pytest.mark.parametrize("lang,width,last", [
    ("e", 120, b"A"), ("k", 60, b"\x82\x60"),
])
def test_caption_full_page_and_next_glyph(lang, width, last):
    text = b"\\co03" + b"A" * width
    stop = len(text)
    full = list(rpg.caption_steps(lang, text))
    assert full[-1] == (stop, 0, 3, 3, last)
    assert list(rpg.caption_steps(lang, text + b"A")) == full + [
        (stop + 1, len(last), 0, 3, last),
        (stop + 2, len(last), 0, 3, None),
    ]


def test_caption_multiple_pages_and_color_change():
    text = b"A\\nB\nC\\nD\nE\\nF\n\\co07G"
    steps = list(rpg.caption_steps("e", text))
    assert [step for step in steps if step[2] == 3] == [
        (8, 0, 3, 15, None),
        (15, 0, 3, 15, None),
    ]
    assert steps[6] == (9, 1, 0, 15, b"D")
    assert steps[-2:] == [(21, 1, 0, 7, b"G"), (22, 1, 0, 7, None)]


@pytest.mark.parametrize("lang", rpg.LANGUAGES)
def test_system_caption_confirmation_lookahead(lang):
    template = struct.pack("<453I", *range(0, 453 * 4, 4))
    lines = [row(i, "") for i in range(451)]
    lines[450] = row(450, "A" * 255)

    def build(text, system=True):
        return rpg.build_files(lang, template, [*lines, row(451, text)], system=system)[1]

    assert build("A" * 254).endswith(b"A" * 254 + b"\0\0")
    assert build("A" * 255, system=False).endswith(b"A" * 255 + b"\0")
    with pytest.raises(ValueError, match="system message 451.*254"):
        build("A" * 255)
    with pytest.raises(ValueError, match="system message 451.*254"):
        build("A" * 253 + "@E")
    # Three five-byte color commands and 240 letters leave the pointer
    # on the last byte, at a full page in both column widths.
    full = "\\co03" + "A" * 120 + "\\co04" + "A" * 60 + "\\co07" + "A" * 60
    assert build(full).endswith(full.encode("ascii") + b"\0")


def test_padded_limits_depend_on_the_original_slot():
    template = struct.pack("<4I", 0, 4, 8, 356)
    lines = [row(0, ""), row(1, "あ" * 127 + "x"), row(2, "a" * 347)]
    index, data = rpg.build_files("j", template, lines, system=True)
    assert index == struct.pack("<4I", 0, 4, 260, 608)
    assert len(data) == 608
    with pytest.raises(ValueError, match="256 bytes"):
        rpg.build_files("j", template, [lines[0], row(1, "あ" * 128), lines[2]])
    with pytest.raises(ValueError, match="348 bytes"):
        rpg.build_files("j", template, [*lines[:2], row(2, "a" * 348)], system=True)


@pytest.mark.parametrize("language,text", [("e", "x" * 30), ("j", "あ" * 15), ("k", "가" * 15)])
def test_dialogue_names_count_encoded_bytes_without_pac_padding(language, text):
    template = struct.pack("<302I", *range(0, 302 * 4, 4))
    lines = [row(i, "") for i in range(301)]
    lines[299] = row(299, "x" * 255)
    lines[300] = row(300, text)
    _, data = rpg.build_files(language, template, reversed(lines), system=True)
    assert data[-3:] == text.encode({"j": "cp932", "k": "cp949"}.get(language, "ascii"))[-1:] + bytes(2)
    lines[300] = row(300, text + "x")
    with pytest.raises(ValueError, match="system name 300 exceeds 30 encoded bytes"):
        rpg.build_files(language, template, lines, system=True)
    rpg.build_files(language, template, lines)


def test_dialogue_names_and_debug_exceptions():
    assert len(rpg.SYSTEM_NAMES) == 230
    lines = [row(i, "") for i in range(5250)]
    sizes = [4] * len(lines)
    for i in (4011, 4019):
        sizes[i] = 104
        lines[i] = row(i, "x" * 103)
    index = [0]
    for size in sizes:
        index.append(index[-1] + size)
    template = struct.pack(f"<{len(index)}I", *index)
    rebuilt, _ = rpg.build_files("e", template, lines, system=True)
    assert rebuilt == template
    for i, size in ((0, 31), (11, 31), (4011, 104), (4019, 104), (5160, 31), (5249, 31)):
        original = lines[i]
        lines[i] = row(i, "a" * size)
        with pytest.raises(ValueError, match=f"system name {i} exceeds"):
            rpg.build_files("e", template, lines, system=True)
        lines[i] = original


def test_overlay_37_system_labels_have_a_smaller_buffer():
    template = struct.pack("<610I", *range(0, 610 * 4, 4))
    lines = [row(i, "") for i in range(609)]
    lines[574] = row(574, "x" * 100)
    for i in (573, 590, 596, 607):
        lines[i] = row(i, "x" * 63)
        rpg.build_files("e", template, lines, system=True)
        lines[i] = row(i, "x" * 64)
        with pytest.raises(ValueError, match="64 bytes"):
            rpg.build_files("e", template, lines, system=True)
        rpg.build_files("e", template, lines)
        lines[i] = row(i, "")


@pytest.mark.parametrize(
    "index",
    [
        b"",
        bytes(4),
        INDEX[:-1],
        struct.pack("<2I", 4, 8),
        struct.pack("<2I", 0, 5),
        struct.pack("<3I", 0, 4, 4),
        struct.pack("<3I", 0, 8, 4),
    ],
)
def test_invalid_offsets(index):
    with pytest.raises(ValueError):
        rpg.offsets(index)


@pytest.mark.parametrize(
    "data", [bytes(4), bytes(12), b"abcd" + bytes(4), b"a\0b\0" + bytes(4)]
)
def test_bad_text_or_sentinel(data):
    with pytest.raises(ValueError):
        rpg.export_lines("e", INDEX, data)


@pytest.mark.parametrize(
    "lines",
    [
        [row(0, "")],
        [row(0, ""), row(0, "")],
        [row(0, ""), row(2, "")],
        [row(True, ""), row(0, "")],
        [row(0, ""), row(1, "あ")],
        [row(0, ""), row(1, "a\0b")],
        [row(0, ""), '{"id":1,"text":"","text":"x"}'],
    ],
)
def test_bad_edits(lines):
    with pytest.raises(ValueError):
        rpg.build_files("e", INDEX, lines)


@pytest.mark.parametrize(
    "name", ["bad01_x.jsonl", "s.jsonl", "a_b_s.jsonl", "bad01_s.bin"]
)
def test_bad_name(name):
    with pytest.raises(ValueError):
        rpg.filenames(Path(name))


HOME_HEADER = "id,j,e,g,f,i,s,k\n"


def test_home_line_boundaries(tmp_path):
    extra = tmp_path / rpg.HOME_TABLE
    rows = [f"{i},A,B,C,D,E,F,G\n" for i in range(149, 5000)]
    rows[0] = "149," + "あ" * 127 + ",B,C,D,E,F,G\n"
    extra.write_text(HOME_HEADER + "".join(rows), encoding="utf-8")
    lines = rpg.home_lines(extra)
    assert len(lines[149]["j"]) == 256
    assert lines[4999]["e"] == b"B\0\0\0"
    with extra.open("a", encoding="utf-8") as stream:
        stream.write("5000,A,B,C,D,E,F,G\n")
    with pytest.raises(ValueError, match="below 5000"):
        rpg.home_lines(extra)


@pytest.mark.parametrize("group,first", [("crs01", 278), ("bik01", 45)])
def test_append_story_lines(tmp_path, group, first):
    extra = tmp_path / f"{group}_extra.csv"
    source = tmp_path / f"{group}_s.jsonl"
    template = tmp_path / f"{group}_idx_s.bin"
    output = tmp_path / "build"
    source.write_text("\n".join(row(i, "Old") for i in range(first)), encoding="utf-8")
    index = struct.pack(f"<{first + 1}I", *range(0, (first + 1) * 4, 4))
    template.write_bytes(index)
    extra.write_text(HOME_HEADER + "149,A,B,C,D,E,F,G\n", encoding="utf-8")
    with pytest.raises(ValueError, match=f"consecutive ID {first}"):
        rpg.build(source, template, output, extra=extra)
    assert not output.exists()
    extra.write_text(HOME_HEADER + f"{first},A,B,C,D,E,¡Sí!,G\n", encoding="utf-8")
    rpg.build(source, template, output, extra=extra)
    assert (output / template.name).read_bytes() == index + struct.pack("<I", first * 4 + 8)
    text = output / f"{group}_txt_s.bin"
    assert text.read_bytes() == b"Old\0" * first + b"\xa1S\xed!\0\0\0\0"
    extra.write_text(HOME_HEADER, encoding="utf-8")
    rpg.build(source, template, output, extra=extra)
    assert (output / template.name).read_bytes() == index
    assert text.read_bytes() == b"Old\0" * first


def test_speed_prefix_is_part_of_the_encoded_limit(tmp_path):
    table = tmp_path / rpg.HOME_TABLE
    # The second byte of the Japanese glyph is 0x5C, not a second command.
    row = r"149,\sp04ソ,\sp02" + "A" * 249 + r",\sp0012,D,E,F,\sp99가"
    table.write_text(HOME_HEADER + row + "\n", encoding="utf-8")
    lines = rpg.home_lines(table)[149]
    assert lines["j"] == b"\\sp04\x83\x5c\0"
    assert lines["e"] == b"\\sp02" + b"A" * 249 + b"\0\0"
    assert lines["g"] == b"\\sp0012\0"
    assert list(rpg.caption_steps("j", lines["j"].rstrip(b"\0"))) == [
        (7, 2, 0, 15, b"\x83\x5c"), (8, 2, 0, 15, None),
    ]
    assert rpg.caption_speed(lines["g"]) == 0
    assert rpg.caption_speed(lines["k"]) == 99
    assert rpg.caption_speed(lines["s"]) is None


@pytest.mark.parametrize("text", [
    r"\sp", r"\sp1", r"\sp0AHello", r"\sp０２Hello", r"\sp01", "\\sp01  ",
    r"\sp01@MX", r"\sp01\nX", r"X\sp01Y", r"\sp01\sp02Z", r"\sp01" + "A" * 250,
])
def test_bad_speed_prefix(tmp_path, text):
    table = tmp_path / rpg.HOME_TABLE
    table.write_text(HOME_HEADER + f"149,{text},B,C,D,E,F,G\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 2, language j"):
        rpg.home_lines(table)


def test_append_home_lines(tmp_path):
    extra = tmp_path / rpg.HOME_TABLE
    original = [row(i, "Old") for i in range(149)]
    source = tmp_path / "hom01_s.jsonl"
    template = tmp_path / "hom01_idx_s.bin"
    output = tmp_path / "build"
    source.write_text("\n".join(original), encoding="utf-8")
    index = struct.pack("<150I", *range(0, 600, 4))
    template.write_bytes(index)
    extra.write_text(HOME_HEADER + "149,あ,Win,A,B,C,¡Sí!,가\n150,X,X,X,X,X,X,X\n", encoding="utf-8")
    rpg.build(source, template, output, extra=extra)
    idx = (output / template.name).read_bytes()
    txt = (output / "hom01_txt_s.bin").read_bytes()
    assert idx == index + struct.pack("<II", 604, 608)
    assert txt == b"Old\0" * 149 + b"\xa1S\xed!\0\0\0\0X\0\0\0"
    extra.write_text(HOME_HEADER, encoding="utf-8")
    rpg.build(source, template, output, extra=extra)
    assert (output / template.name).read_bytes() == index
    assert (output / "hom01_txt_s.bin").read_bytes() == b"Old\0" * 149
    template.write_bytes(INDEX)
    source.write_text("\n".join(original[:2]), encoding="utf-8")
    with pytest.raises(ValueError, match="original hom01 index"):
        rpg.build(source, template, output, extra=extra)


@pytest.mark.parametrize("line", [
    "148,A,B,C,D,E,F,G", "150,A,B,C,D,E,F,G", "149,A,B,C,D,E,F",
    "149,A,B,C,D,E,F,", "149,A,B,C,D,E,F, ", "149,A,B,C,D,E,F,G\n149,A,B,C,D,E,F,G",
    "149,A,あ,C,D,E,F,G", "149,A,B,@Mfoo,D,E,F,G", "149,A,B,C,D,E,F,\\n",
    "149,A,B,C,D,E,F," + "A" * 255,
])
def test_bad_home_lines(tmp_path, line):
    path = tmp_path / rpg.HOME_TABLE
    path.write_text(HOME_HEADER + line, encoding="utf-8")
    with pytest.raises(ValueError):
        rpg.home_lines(path)


def test_export_one_group(tmp_path, monkeypatch):
    source, output = tmp_path / "source", tmp_path / "output"
    (source / rpg.INDEX).mkdir(parents=True)
    (source / rpg.TEXT).mkdir()
    for lang in ("e", "s"):
        (source / rpg.INDEX / f"hom01_idx_{lang}.bin").write_bytes(INDEX)
        (source / rpg.TEXT / f"hom01_txt_{lang}.bin").write_bytes(b"A" + bytes(7))
    # A similarly named group with no text must never be opened.
    (source / rpg.INDEX / "hom010_idx_s.bin").write_bytes(INDEX)
    for name in ("hom", "hom*", "missing"):
        with pytest.raises(ValueError, match="no matching"):
            rpg.export(source, output, group=name)
    assert not output.exists()
    monkeypatch.setattr(sys, "argv", ["rpg_text", "export", str(source), str(output), "--group", "hom01"])
    rpg.main()
    assert sorted(p.name for p in output.iterdir()) == ["hom01_e.jsonl", "hom01_s.jsonl"]
    spanish = tmp_path / "spanish"
    rpg.export(source, spanish, "s", group="hom01")
    assert list(spanish.iterdir()) == [spanish / "hom01_s.jsonl"]
    assert (spanish / "hom01_s.jsonl").read_bytes() == (output / "hom01_s.jsonl").read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        rpg.export(source, output, group="hom01")


def test_tree_export_and_build(tmp_path):
    source = tmp_path / "source"
    output = tmp_path / "edit"
    (source / rpg.INDEX).mkdir(parents=True)
    (source / rpg.TEXT).mkdir()
    idx = source / rpg.INDEX / "system_idx_j.bin"
    template = idx.with_name("bad01_idx_s.bin")
    template.write_bytes(INDEX)
    idx.write_bytes(INDEX)
    (source / rpg.TEXT / "bad01_txt_s.bin").write_bytes(b"\xf1" + bytes(7))
    with pytest.raises(FileNotFoundError):
        rpg.export(source, output)
    assert not output.exists()
    rpg.export(source, output, "s")
    path = output / "bad01_s.jsonl"
    assert list(output.iterdir()) == [path]
    assert path.read_text(encoding="utf-8").splitlines() == [row(0, "ñ"), row(1, "")]
    with pytest.raises(ValueError, match="overwrite"):
        rpg.export(source, output, "s")
    path.write_text(row(0, "abcd") + "\n" + row(1, "x"), encoding="utf-8-sig")
    with pytest.raises(ValueError, match="expected template"):
        rpg.build(path, idx, output)
    with pytest.raises(ValueError, match="overwrite"):
        rpg.build(path, template, template.parent)
    rpg.build(path, template, output)
    assert (output / template.name).read_bytes() == struct.pack("<3I", 0, 8, 12)
    assert (output / "bad01_txt_s.bin").read_bytes() == b"abcd" + bytes(4) + b"x\0\0\0"


def test_replacement_list(tmp_path, monkeypatch):
    folder = tmp_path / "generated files"
    folder.mkdir()
    original = tmp_path / "original.pac"
    original.write_bytes(pac.pack_pac([("a", b"a"), ("b", b"b")]))
    output = tmp_path / "edited.pac"
    rsp = tmp_path / "input.rsp"
    a, b = folder / "a", folder / "b"
    a.write_bytes(b"edited")
    b.write_bytes(b"extra")
    argv = [
        "pac",
        "pack",
        str(original),
        str(tmp_path),
        str(output),
        "--replace-list",
        str(rsp),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    for bad in [{}, [False], [str(a), str(a)], [str(folder / "other")]]:
        rsp.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            pac.main()
    rsp.write_text(json.dumps([str(a), str(b)]))
    assert pac.main() == 0
    assert pac.parse_pac(output.read_bytes()) == [("a", b"edited"), ("b", b"extra")]
    argv[4] = str(rsp)
    with pytest.raises(ValueError, match="overwrite"):
        pac.main()
