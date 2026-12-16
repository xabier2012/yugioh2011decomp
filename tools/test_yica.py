"""Regression tests for the YICA CSV editor and NARC build."""

import struct

import pytest

import lz
import narc
import pac
import pac_inventory
import yica


CSV = b"""node,frames,channel,start,values
0,2,scaleX,0,4096 8192
0,2,scaleY,0,4096
0,2,scaleZ,1,8192
0,2,rotationX,0,65535
0,2,rotationY,1,0
0,2,rotationZ,1,0
0,2,translationX,0,-1
0,2,translationY,0,-1
0,2,translationZ,0,-1
"""


def sample():
    return (
        struct.pack("<4s14I", b"YICA", 0x9F660000, 136, 0x10010, 0x31313232, 0,
                    2, 2, 60, 2, 68, 1, 76, 1, 80)
        + struct.pack("<5i", 4096, 8192, 65535, 0, -1)
        + struct.pack("<28H", 0, 1, 2, 0, 1, 1, 0, 1, 1, 1,
                      1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1, 0, 1, 1, 0, 1, 1, 0)
    )


def test_overlapping_samples():
    assert yica.to_csv(sample()) == CSV
    assert yica.from_csv(CSV) == sample()
    detached = CSV.replace(b"scaleY,0,4096", b"scaleY,,0 -4096")
    data = yica.from_csv(detached, sample())
    assert len(data) == len(sample()) + 8
    assert struct.unpack_from("<9I", data, 24) == (2, 4, 60, 2, 76, 1, 84, 1, 88)
    assert yica.to_csv(data) == detached.replace(b"scaleY,,", b"scaleY,2,")


@pytest.mark.parametrize("offset,value", [
    (0, 0), (4, 0), (8, 132), (24, 0), (28, 1), (32, 64), (40, 60),
    (48, 80), (52, 2), (56, 76), (68, 65536), (80, 1), (82, 2), (84, 3), (86, 2),
])
def test_bad_binary(offset, value):
    data = bytearray(sample())
    struct.pack_into("<H" if offset >= 80 else "<I", data, offset, value)
    with pytest.raises(ValueError):
        yica.to_csv(data)


@pytest.mark.parametrize("old,new", [
    (b"node", b"id"), (b"scaleX", b"scaleY"), (b"0,2,", b"1,2,"),
    (b"4096 8192", b"4096 8192 0"), (b"65535", b"65536"), (b"65535", b"-1"),
    (b"-1", b"-2147483649"), (b"-1", b"2147483648"), (b"-1", b""),
    (b"scaleY,0,4096", b"scaleY,0,2"), (b"scaleY,0", b"scaleY,3"),
    (b"scaleY,0", b"scaleY,65536"), (b"scaleY,0", b"scaleY,-1"),
    (b"0,2,translationZ,0,-1\n", b""), (b"0,2,scaleY", b"0,3,scaleY"),
    (b"-1", b"0x11"), (b"-1", b"1,2"),
])
def test_bad_csv(old, new):
    with pytest.raises(ValueError):
        yica.from_csv(CSV.replace(old, new))


def test_model_archive(tmp_path):
    name = "test_mdlanm.bin"
    archive = tmp_path / "test.narc.lz"
    original = lz.compress(narc.pack([(name, sample())]), lz.LZ11)
    archive.write_bytes(original)
    directory = tmp_path / "nodes"
    narc.export(archive, directory, transforms=True)
    source = directory / "test_mdlanm.csv"
    assert source.read_bytes() == CSV
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
    source.write_bytes(CSV + CSV.split(b"\n", 1)[1].replace(b"0,2,", b"1,2,"))
    with pytest.raises(ValueError, match="node count"):
        narc.build(archive, directory, output)
    assert output.read_bytes() == original
    source.write_bytes(CSV.replace(b"translationX,0,-1", b"translationX,,4096"))
    narc.build(archive, directory, output)
    [(child, blob)] = narc.parse(lz.decompress(output.read_bytes()))
    assert child == name
    assert yica.to_csv(blob) == CSV.replace(b"translationX,0,-1", b"translationX,1,4096")
    parent, inner = pac_inventory.inventory(
        {"Data_arc_pac/effect.pac": pac.pack_pac([(archive.name, original)])}
    )
    assert parent.access == inner.access == "editor"
    (directory / name).write_bytes(sample())
    with pytest.raises(ValueError, match="conflicting"):
        narc.build(archive, directory, output)
