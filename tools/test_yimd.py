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
