"""Synthetic PACs for editor coverage and nested entry accounting."""

import sys

import lz
import narc
import nsb
import pac
import pac_inventory as inventory
import pytest


def scan(*files):
    return inventory.inventory({"Data_arc_pac/Test.pac": pac.pack_pac(list(files))})


def test_archive_scope():
    blob = pac.pack_pac([("card_prop.bin", b"test")])
    rows = inventory.inventory(
        {
            "Data_arc_pac/bin2.pac": blob,
            "Data_arc_pac/sub/bin2.pac": blob,
            "unrelated.bin": blob,
        }
    )
    assert [(r.access, r.options) for r in rows] == [
        ("editor", "card-props"),
        ("binary", ""),
    ]


def test_narc_children_are_binary_and_keep_order():
    raw = narc.pack([("z.bin", b"YIMD"), ("a.bin", b"YICA1234")])
    packed = lz.compress(raw, lz.LZ10)
    parent, first, second = scan(("file.narc.lz", packed))
    assert (parent.child, parent.access, parent.options) == ("", "container", "narcs")
    assert (parent.compression, parent.size, parent.decoded_size) == (
        "LZ10",
        len(packed),
        len(raw),
    )
    assert (first.child, first.format, first.access) == ("z.bin", "YIMD", "binary")
    assert (second.child, second.format, second.size) == ("a.bin", "YICA", 8)


def test_animation_payload():
    item = nsb.Resource(".lznsbca", "Walk", b"J\0AC")
    data = lz.compress(item.encode(), lz.LZ11)
    parent, child = scan(("walk.lznsbca", data))
    assert parent.options == "nsb"
    assert (child.child, child.access, child.size) == ("JNT0.bin", "payload", 4)
    with pytest.raises(ValueError, match="expected .lznsbca"):
        scan(("wrong.lznsbmd", data))


def test_bitmap_requires_valid_layout():
    from test_ncgr import bitmap_data

    blob = lz.compress(bitmap_data(), lz.LZ10)
    (bitmap,) = scan(("icon.lzncbr", blob))
    assert (bitmap.access, bitmap.options) == ("editor", "tiles")
    with pytest.raises(ValueError, match="truncated NCGR"):
        scan(("icon.lzncbr", lz.compress(b"RGCN", lz.LZ10)))


def test_failed_signature_reports_member():
    with pytest.raises(ValueError, match="Test.pac/icon.lzncgr: expected"):
        scan(("icon.lzncgr", lz.compress(b"RECN", lz.LZ10)))


def test_plain_graphics_and_compressed_twin():
    from test_bgtiles import graphic
    from test_ntbg import standalone

    bg, packed, palette = scan(
        ("a.5bg", graphic()),
        ("a.lz5bg", lz.compress(graphic(), lz.LZ11)),
        ("a.5pl", standalone(16)),
    )
    assert bg.options == packed.options == "palettes tiles maps"
    assert palette.options == "palettes"
    assert bg.compression == palette.compression == ""
    assert packed.compression == "LZ11"
    with pytest.raises(ValueError, match="expected"):
        scan(("a.5pl", graphic()))


def test_duplicate_name():
    with pytest.raises(ValueError, match="duplicate"):
        scan(("x", b"a"), ("x", b"b"))


def test_empty_message_is_compressed():
    blob = pac.pack_pac([("debug.lzmes", lz.compress(b"", lz.LZ10))])
    (row,) = inventory.inventory({"Data_arc_pac/RPG_SCRIPT_J.pac": blob})
    assert (row.options, row.decoded_size, row.compression) == ("rpg-mes", 0, "LZ10")


def test_bad_input_preserves_previous_report(tmp_path, monkeypatch):
    rom = tmp_path / "input.nds"
    output = tmp_path / "inventory.csv"
    rom.write_bytes(bytes(16))
    output.write_bytes(b"previous")
    monkeypatch.setattr(sys, "argv", ["pac_inventory.py", str(rom), str(output)])
    with pytest.raises(SystemExit):
        inventory.main()
    assert output.read_bytes() == b"previous"
