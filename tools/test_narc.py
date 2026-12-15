"""Synthetic flat NARCs, filename padding and nested PAC replacements."""

import struct

import narc
import pytest
from lz import LZ10, LZ11, compress, decompress
from pac import group_sources, pack_directory, pack_pac, parse_pac


def sample():
    # Keep the second name lexicographically first to catch accidental sorting.
    return (
        struct.pack("<4sHHIHH", b"NARC", 0xFFFE, 256, 96, 16, 3)
        + struct.pack("<4s6I", b"BTAF", 28, 2, 0, 4, 4, 12)
        + struct.pack("<4sIIHH", b"BTNF", 32, 8, 0, 1)
        + b"\x05z.bin\x05A.bin\0\xff\xff\xff"
        + struct.pack("<4sI", b"GMIF", 20)
        + b"YIMDYICAabcd"
    )


def test_known_layout_and_growth():
    files = [("z.bin", b"YIMD"), ("A.bin", b"YICAabcd")]
    assert narc.parse(sample()) == files
    assert narc.pack(files) == sample()
    files[0] = ("z.bin", b"YIMD1234")
    result = narc.pack(files)
    assert struct.unpack_from("<I", result, 8) == (100,)
    assert struct.unpack_from("<4I", result, 28) == (0, 8, 8, 16)
    assert struct.unpack_from("<I", result, 80) == (24,)
    assert result[44:76] == sample()[44:76]
    assert narc.parse(result) == files


@pytest.mark.parametrize("name", ["a.bin", "ab.bin", "abc.bin", "abcd.bin"])
def test_name_padding(name):
    files = [(name, bytes(4))]
    data = narc.pack(files)
    assert len(data) % 4 == 0
    assert narc.parse(data) == files


@pytest.mark.parametrize(
    "offset,value,reason",
    [
        (0, 0, "header"),
        (8, 0, "size"),
        (14, 4, "layout"),
        (16, 0, "BTAF"),
        (20, 30, "BTAF"),
        (24, 3, "count"),
        (28, 4, "range"),
        (32, 3, "range"),
        (36, 0, "range"),
        (40, 16, "range"),
        (40, 8, "unreferenced"),
        (52, 4, "root"),
        (60, 128, "subdirectory"),
        (60, 70, "truncated"),
        (61, ord("/"), "filename"),
        (67, ord("Z"), "duplicate"),
        (72, 1, "terminator"),
        (75, 0, "padding"),
        (76, 0, "GMIF"),
    ],
)
def test_bad_structure(offset, value, reason):
    data = bytearray(sample())
    data[offset] = value
    with pytest.raises(ValueError, match=reason):
        narc.parse(bytes(data))


@pytest.mark.parametrize(
    "name", ["../a.bin", "a/b.bin", "x:y.bin", "NUL.bin", "a" * 124 + ".bin"]
)
def test_invalid_names(name):
    with pytest.raises(ValueError, match="filename"):
        narc.pack([(name, bytes(4))])


@pytest.mark.parametrize("mode", [LZ10, LZ11])
def test_export_rebuild_and_pack(tmp_path, mode):
    root, dest = tmp_path / "source", tmp_path / "editable files"
    archive = root / "effect" / "demo.narc.lz"
    archive.parent.mkdir(parents=True)
    original = compress(sample(), mode)
    archive.write_bytes(original)
    narc.export(root, dest)
    folder = dest / "effect" / archive.name
    assert (folder / "z.bin").read_bytes() == b"YIMD"
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(root, dest)
    with pytest.raises(ValueError, match="overwrite"):
        narc.build(archive, folder, archive)
    out = tmp_path / "generated" / archive.name
    narc.build(archive, folder, out)
    assert out.read_bytes() == original
    (folder / "z.bin").write_bytes(b"YIMD1234")
    narc.build(archive, folder, out)
    assert out.read_bytes()[0] == mode
    assert narc.parse(decompress(out.read_bytes())) == [
        ("z.bin", b"YIMD1234"),
        ("A.bin", b"YICAabcd"),
    ]
    template = tmp_path / "effect.pac"
    template.write_bytes(pack_pac([(archive.name, original), ("other.bin", b"keep")]))
    (archive.parent / "other.bin").write_bytes(b"keep")
    result = tmp_path / "out.pac"
    pack_directory(template, archive.parent, result, raw_members=(out,))
    assert parse_pac(result.read_bytes()) == [
        (archive.name, out.read_bytes()),
        ("other.bin", b"keep"),
    ]
    with pytest.raises(ValueError, match="conflicting"):
        group_sources([out, tmp_path / (archive.name + ".raw")])
    (folder / "z.bin").write_bytes(b"bad")
    with pytest.raises(ValueError, match="multiple of four"):
        narc.build(archive, folder, out)
    (folder / "z.bin").unlink()
    with pytest.raises(ValueError, match="missing"):
        narc.build(archive, folder, out)
    (folder / "extra.bin").write_bytes(bytes(4))
    with pytest.raises(ValueError, match="extra.bin"):
        narc.build(archive, folder, out)
