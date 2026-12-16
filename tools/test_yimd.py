"""Synthetic model trees for the YIMD editor and archive build."""

import struct

import pytest

import lz
import narc
import pac
import pac_inventory
import yimd


CSV = b"""node,parent,firstChild,nextSibling
0,-1,1,-1
1,0,2,3
2,1,-1,-1
3,0,-1,-1
"""
MOVED = b"""node,parent,firstChild,nextSibling
0,-1,1,-1
1,0,-1,3
2,3,-1,-1
3,0,2,-1
"""


def model():
    data = bytearray(b"!" * 544)
    struct.pack_into("<4s5I", data, 0, b"YIMD", 0x610B0000, 0x98765432, 0x56781234, 0x31313232, 0)
    struct.pack_into("<II", data, 48, 4, 96)
    struct.pack_into("<I", data, 68, 512)
    for index, links in enumerate([(-1, 1, -1), (0, 2, 3), (1, -1, -1), (0, -1, -1)]):
        struct.pack_into("<bbb", data, 96 + 104 * index + 64, *links)
    return bytes(data)


def test_move_branch_preserves_other_fields():
    data = model()
    assert yimd.to_csv(data) == CSV
    assert yimd.from_csv(CSV, data) == data
    moved = yimd.from_csv(MOVED, data)
    assert yimd.to_csv(moved) == MOVED
    assert yimd.traversal(yimd.decode(moved)) == [0, 1, 3, 2]
    assert [i for i, (a, b) in enumerate(zip(data, moved)) if a != b] == [265, 368, 473]
    assert yimd.from_csv(CSV, moved) == data


def test_static_transforms_preserve_padding_and_legacy_edits():
    data = bytearray(model())
    offset = 96 + 104
    struct.pack_into("<3i3H", data, offset + 72, -4096, 0, 4096, 1, 16384, 65535)
    struct.pack_into("<3i", data, offset + 92, -2147483648, -1, 2147483647)
    source = yimd.to_csv(data, static_transforms=True)
    row = b"1,0,2,3,-4096,0,4096,1,16384,65535,-2147483648,-1,2147483647"
    assert source.splitlines()[2] == row
    assert yimd.from_csv(source, data) == data
    edited = source.replace(row, b"1,0,2,3,8192,-1,1,0,0,0,7,8,9")
    result = yimd.from_csv(edited, data)
    assert result[:offset + 72] == data[:offset + 72]
    assert result[offset + 72:offset + 104] == struct.pack("<3i3H2s3i", 8192, -1, 1, 0, 0, 0, b"!!", 7, 8, 9)
    assert result[offset + 104:] == data[offset + 104:]
    moved = yimd.from_csv(MOVED, result)
    assert yimd.to_csv(moved) == MOVED
    assert yimd.transforms(moved) == yimd.transforms(result)
    assert yimd.from_csv(source, moved) == data


@pytest.mark.parametrize("channel,value", [
    ("scaleZ", -2147483649), ("translationX", 2147483648),
    ("rotationX", -1), ("rotationY", 65536), ("rotationZ", 65536),
])
def test_bad_static_transform(channel, value):
    lines = yimd.to_csv(model(), static_transforms=True).decode().splitlines()
    fields = lines[1].split(",")
    fields[lines[0].split(",").index(channel)] = str(value)
    lines[1] = ",".join(fields)
    with pytest.raises(ValueError, match=f"node 0 {channel} out of range"):
        yimd.from_csv("\n".join(lines).encode(), model())


def test_static_archive(tmp_path):
    archive = tmp_path / "test.narc.lz"
    data = model()
    original = lz.compress(narc.pack([("test_mdl.bin", data)]), lz.LZ11)
    archive.write_bytes(original)
    directory = tmp_path / "source"
    narc.export(archive, directory, static_transforms=True)
    source = directory / "test_mdl.csv"
    lines = source.read_bytes().splitlines()
    assert lines[0].endswith(b"rotationZ,translationX,translationY,translationZ")
    lines[1] = lines[1].rsplit(b",", 1)[0] + b",-128"
    source.write_bytes(b"\n".join(lines))
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    expected = bytearray(data)
    struct.pack_into("<i", expected, 96 + 100, -128)
    assert narc.parse(lz.decompress(output.read_bytes())) == [("test_mdl.bin", expected)]
    with pytest.raises(ValueError, match="expected node 0"):
        yimd.from_csv(source.read_bytes().replace(b",-128", b""), data)


@pytest.mark.parametrize("old,new,reason", [
    (b"parent", b"owner", "columns"),
    (b"1,0,2,3", b"2,0,2,3", "expected node"),
    (b"3,0,-1,-1\n", b"", "expected 4 nodes"),
    (b"0,-1,1,-1", b"0,-1,1,2", "single root"),
    (b"2,1,-1,-1", b"2,0,-1,-1", "expected parent"),
    (b"2,1,-1,-1", b"2,1,0,-1", "repeated"),
    (b"1,0,2,3", b"1,0,2,1", "repeated"),
    (b"1,0,2,3", b"1,0,-1,3", "unreachable"),
    (b"1,0,2,3", b"1,0,2,-2", "reference"),
    (b"1,0,2,3", b"1,0,2,4", "reference"),
])
def test_bad_links(old, new, reason):
    with pytest.raises(ValueError, match=reason):
        yimd.from_csv(CSV.replace(old, new), model())


@pytest.mark.parametrize("offset,value", [(4, 1), (48, 0), (52, 4), (52, 97), (68, 4), (161, 0)])
def test_bad_template(offset, value):
    data = bytearray(model())
    data[offset] = value
    with pytest.raises(ValueError):
        yimd.to_csv(data)


def test_truncated_table():
    for length in (68, 511):
        with pytest.raises(ValueError):
            yimd.decode(model()[:length])


def test_archive(tmp_path):
    name = "test_mdl.bin"
    archive = tmp_path / "test.narc.lz"
    original = lz.compress(narc.pack([(name, model())]), lz.LZ11)
    archive.write_bytes(original)
    directory = tmp_path / "source"
    narc.export(archive, directory, hierarchy=True)
    source = directory / "test_mdl.csv"
    assert source.read_bytes() == CSV
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
    source.write_bytes(MOVED)
    narc.build(archive, directory, output)
    assert narc.parse(lz.decompress(output.read_bytes())) == [(name, yimd.from_csv(MOVED, model()))]
    parent, inner = pac_inventory.inventory(
        {"Data_arc_pac/effect.pac": pac.pack_pac([(archive.name, original)])}
    )
    assert parent.access == inner.access == "editor"
    (directory / name).write_bytes(model())
    with pytest.raises(ValueError, match="conflicting"):
        narc.build(archive, directory, output)


def test_incompatible_animation():
    with pytest.raises(ValueError, match="node count"):
        narc.check_node_counts([("a_mdl.bin", model()), ("a_mdlanm.bin", bytes(60))])
