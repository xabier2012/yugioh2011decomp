"""Synthetic visibility keys, resource validation and NARC source selection."""

import struct

import lz
import narc
import pac
import pac_inventory
import pytest
import yiva


def sample():
    # Build the header, table and two array shapes independently of the writer.
    data = struct.pack(
        "<4s7I", b"YIVA", 0x60CC0000, 780, 0x10010, 0x31313232, 0, 31, 32
    )
    for i in range(31):
        data += struct.pack(
            "<IHHII", 1, 3 if i == 30 else 1, 181, 528 + i * 8, 532 + i * 8
        )
    return data + struct.pack("<II", 1, 0) * 30 + struct.pack("<I4H", 256, 0, 3, 10, 0)


def test_keys_and_array_alignment():
    source = yiva.to_csv(sample())
    assert source.endswith(b"30,0,0\n30,3,1\n30,10,0\n")
    assert yiva.from_csv(b"\xef\xbb\xbf" + source.replace(b"\n", b"\r\n")) == sample()
    expanded = yiva.from_csv(source.replace(b"0,0,1\n", b"0,0,1\n0,1,0\n0,3,1\n", 1))
    assert len(expanded) == len(sample()) + 4
    assert struct.unpack_from("<II", expanded, 56) == (540, 544)
    assert yiva.decode(expanded)[0] == [(0, 1), (1, 0), (3, 1)]
    assert yiva.decode(expanded)[1:] == yiva.decode(sample())[1:]


@pytest.mark.parametrize(
    "offset", [0, 6, 8, 12, 16, 20, 24, 28, 32, 36, 38, 40, 44, 529, 779]
)
def test_bad_layout(offset):
    data = bytearray(sample())
    data[offset] ^= 0x80
    with pytest.raises(ValueError):
        yiva.to_csv(bytes(data))


@pytest.mark.parametrize(
    "before,after",
    [
        (b"track", b"node"),
        (b"0,0,1", b"0,0,2"),
        (b"0,0,1", b"0,1,1"),
        (b"0,0,1", b"0,0,1,0"),
        (b"1,0,1", b"2,0,1"),
        (b"30,3,1", b"30,0,1"),
        (b"30,3,1", b"30,11,1"),
        (b"30,3,1", b"30,-1,1"),
        (b"30,10,0", b"30,181,0"),
        (b"30,10,0", b"31,0,0"),
        (b"30,0,0\n30,3,1\n30,10,0\n", b""),
    ],
)
def test_bad_rows(before, after):
    with pytest.raises(ValueError):
        yiva.from_csv(yiva.to_csv(sample()).replace(before, after, 1))


def test_narc_export_and_inventory(tmp_path):
    original = lz.compress(narc.pack([("test_visanm.bin", sample())]), lz.LZ11)
    archive = tmp_path / "model.narc.lz"
    archive.write_bytes(original)
    directory = tmp_path / "sources"
    narc.export(archive, directory, visibility=True)
    csv = directory / "test_visanm.csv"
    assert csv.read_bytes() == yiva.to_csv(sample())
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    with pytest.raises(ValueError, match="overwrite"):
        narc.build(archive, directory, csv)
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
    csv.write_bytes(csv.read_bytes().replace(b"30,3,1", b"30,4,1"))
    narc.build(archive, directory, output)
    [(name, data)] = narc.parse(lz.decompress(output.read_bytes()))
    assert name == "test_visanm.bin"
    assert data == sample()[:774] + b"\x04" + sample()[775:]
    outer, inner = pac_inventory.inventory(
        {"Data_arc_pac/monmodel.pac": pac.pack_pac([(archive.name, original)])}
    )
    assert outer.access == inner.access == "editor"
    assert inner.options == "narcs"
    (directory / name).write_bytes(sample())
    with pytest.raises(ValueError, match="conflicting"):
        narc.build(archive, directory, output)


def test_material_and_pattern_are_distinct():
    blob = struct.pack("<4sIII4sI", b"YIMA", 0x9F670000, 24, 0x10010, b"2211", 0)
    with pytest.raises(ValueError, match="truncated material header"):
        narc.check_resource("test_matanm.bin", blob)
    with pytest.raises(ValueError, match="header"):
        narc.check_resource("test_texptn.bin", blob)
    with pytest.raises(ValueError, match="header"):
        narc.check_resource("test_matanm.bin", blob + bytes(4))


def test_visibility_binary_still_supported(tmp_path):
    original = lz.compress(narc.pack([("test_visanm.bin", sample())]), lz.LZ11)
    archive = tmp_path / "model.narc.lz"
    archive.write_bytes(original)
    directory = tmp_path / "binary"
    narc.export(archive, directory)
    assert (directory / "test_visanm.bin").read_bytes() == sample()
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory, visibility=True)
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
