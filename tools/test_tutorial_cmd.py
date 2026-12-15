"""Synthetic tutorial command streams. No extracted game data required."""

import struct

import lz
import pytest
import tutorial_cmd as cmd

HEADER = "command,a,b,c\n"
END = "end,0,0,0\n"
CIDS = {4000, 4001}


def build(body):
    return cmd.build_csv(HEADER + body + END, CIDS)


def test_little_endian_records_and_dispatch_flags():
    raw = struct.pack(
        "<16H", 0x4001, 729, 1, 0, 0x8027, 2, 0, 0, 0x400C, 1, 65535, 3, 0, 0, 0, 0
    )
    text = HEADER + "text_1,729,1,0\n0x8027,2,0,0\n0x400C,1,65535,3\n" + END
    blob = lz.compress(raw, lz.LZ10)
    assert cmd.export_csv(blob) == text
    assert cmd.build_csv(text.replace("\n", "\r\n"), CIDS) == blob
    assert cmd.build_csv(text.replace("text_1,729", "0x4001,0x02d9"), CIDS) == blob


def test_insert_and_retarget_commands():
    body = (
        "label,7,0,0\n"
        "text_2,0,0,0\n"
        "jump_if_equal,3,7,0\n"
        "on_event,66,8,2\n"
        "jump,8,0,0\n"
        "label,8,0,0\n"
        "on_event,0,0,0\n"
        "text_8,729,0,0\n"
        "set_flag,31,0,0\n"
        "clear_flag,31,0,0\n"
    )
    assert cmd.export_csv(build(body)) == HEADER + body + END
    edited = body.replace(",8,", ",42,").replace("jump,42,0,0\n", "")
    assert cmd.export_csv(build(edited)) == HEADER + edited + END
    assert len(lz.decompress(build(body))) == len(lz.decompress(build(edited))) + 8


@pytest.mark.parametrize("value", [0, 1, 2, 4000, 4001])
def test_special_card_values_and_cids(value):
    body = f"card,{value},0,0\n"
    assert cmd.export_csv(build(body)) == HEADER + body + END


@pytest.mark.parametrize(
    "body,reason",
    [
        ("end,0,0,0", "early end"),
        ("0x400b,0,0,0", "unknown command"),
        ("0xFFFF,0,0,0", "unknown command"),
        ("text_1,730,0,0", "invalid text ID"),
        ("text_2,730,0,0", "invalid text ID"),
        ("text_8,730,0,0", "invalid text ID"),
        ("card,3,0,0", "invalid CID"),
        ("card,3999,0,0", "invalid CID"),
        ("set_flag,32,0,0", "flag bit"),
        ("clear_flag,32,0,0", "flag bit"),
        ("label,4,0,0\nlabel,4,0,0", "duplicate label"),
        ("jump,5,0,0", "missing label 5"),
        ("label,3,0,0\njump_if_equal,3,4,0", "missing label 4"),
        ("on_event,66,25,0", "missing label 25"),
        ("on_event,0,1,0", "clear the event"),
        ("text_1,0,-1,0", "16-bit"),
        ("0x8027,0,0,65536", "16-bit"),
        ("0x8027,0,0", "line 2"),
        ("jump,0,0,0,0", "line 2"),
        ("label,bad,0,0", "line 2"),
    ],
)
def test_invalid_command(body, reason):
    with pytest.raises(ValueError, match=reason):
        build(body + "\n")


def test_csv_requires_header_and_full_terminator():
    with pytest.raises(ValueError, match="command,a,b,c"):
        cmd.build_csv(END, CIDS)
    for body in ("", "end,1,0,0\n", "label,1,0,0\n"):
        with pytest.raises(ValueError, match="final end"):
            cmd.build_csv(HEADER + body, CIDS)


def test_reject_broken_streams():
    with pytest.raises(ValueError, match="LZ10"):
        cmd.export_csv(lz.compress(bytes(8), lz.LZ11))
    with pytest.raises(ValueError, match="incomplete"):
        cmd.export_csv(lz.compress(bytes(7), lz.LZ10))
    with pytest.raises(ValueError, match="early end"):
        cmd.export_csv(lz.compress(bytes(16), lz.LZ10))
    with pytest.raises(ValueError, match="missing label"):
        cmd.export_csv(
            lz.compress(struct.pack("<4H", 0x4006, 9, 0, 0) + bytes(8), lz.LZ10)
        )


def test_tree_export_checks_every_input_before_writing(tmp_path):
    source = tmp_path / "tutorial"
    source.mkdir()
    folder = tmp_path / "csv"
    with pytest.raises(ValueError, match="no tutorial command"):
        cmd.export(source, folder)
    first = source / "tuto_cmd_00.lzbin"
    second = source / "tuto_cmd_01.lzbin"
    first.write_bytes(build(""))
    second.write_bytes(b"bad")
    with pytest.raises(ValueError, match="tuto_cmd_01"):
        cmd.export(source, folder)
    assert not folder.exists()
    second.write_bytes(build("card,2,0,0\n"))
    cmd.export(source, folder)
    path = folder / "tuto_cmd_01.csv"
    assert path.read_text() == HEADER + "card,2,0,0\n" + END
    with pytest.raises(ValueError, match="overwrite"):
        cmd.export(second, path)
    for output in (first, path):
        with pytest.raises(ValueError, match="overwrite"):
            cmd.build(path, first, output)
