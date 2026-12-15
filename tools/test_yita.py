"""Synthetic BYYP texture animations with empty and reordered tracks."""

import struct

import lz
import narc
import pac
import pac_inventory
import pytest
import yita


def sample():
    # Table order 0, 1, 2. Payload order 2, 0. Track 1 is empty.
    data = bytearray(32 + 3 * 92)
    for index in (2, 0):
        base = 68 + index * 80
        struct.pack_into("<IHHI", data, 32 + index * 12, 6, index // 2, 1, base)
        for channel in range(5):
            n = 2 if channel == 0 else 1
            struct.pack_into("<4I", data, base + channel * 16, n, 0, len(data), len(data) + n * 4)
            if n == 2:
                data.extend(struct.pack("<ffHH", -0.5, 0.25, 4, 2))
            else:
                data.extend(struct.pack("<fHxx", 1.0, 1))
    struct.pack_into("<IHHI", data, 44, 0, 0, 0, 148)
    struct.pack_into("<4s7I", data, 0, b"YITA", 0x9F670000, len(data), 0x10010, 0x31313232, 0, 3, 32)
    return bytes(data)


def test_keys_and_reordered_blocks():
    source = yita.to_csv(sample())
    assert source.splitlines()[1] == b"2,6,1,0,0,-0.5,4"
    assert source.endswith(b"1,0,0,,,,\n")
    assert yita.from_csv(b"\xef\xbb\xbf" + source.replace(b"\n", b"\r\n")) == sample()
    expanded = yita.from_csv(source.replace(
        b"2,6,1,0,1,0.25,2", b"2,6,1,0,1,0.25,1\n2,6,1,0,2,0.5,1"
    ))
    assert len(expanded) == len(sample()) + 8
    assert yita.decode(expanded)[0].channels[0] == [(-0.5, 4), (0.25, 1), (0.5, 1)]
    assert yita.decode(expanded)[1:] == yita.decode(sample())[1:]


def test_empty_animation():
    data = yita.encode([yita.Track(0, 0, 0, [])])
    assert len(data) == 124
    assert yita.from_csv(yita.to_csv(data)) == data


@pytest.mark.parametrize("offset", [0, 4, 8, 24, 28, 38, 40, 148, 228, 232, 236, 240, 327])
def test_bad_layout(offset):
    data = bytearray(sample())
    data[offset] ^= 1
    with pytest.raises(ValueError):
        yita.to_csv(bytes(data))


@pytest.mark.parametrize("before,after", [
    (b"duration", b"frame"),
    (b"2,6,1,0,0", b"2,6,1,0,1"),
    (b"2,6,1,0,1", b"2,6,1,1,1"),
    (b"2,6,1,0,1", b"2,7,1,0,1"),
    (b"-0.5,4", b"nan,4"),
    (b"-0.5,4", b"1e80,4"),
    (b"-0.5,4", b"-0.5,0"),
    (b"-0.5,4", b"-0.5,3"),
    (b"1.0,1", b"1.0,6"),
    (b"1,0,0,,,,", b"1,0,1,,,,"),
    (b"1,0,0,,,,", b"1,0,0,,,,\n1,0,0,,,,"),
    (b"1,0,0,,,,", b"3,0,0,,,,"),
    (b"2,6,1,4,0,1.0,1\n", b""),
])
def test_bad_keys(before, after):
    with pytest.raises(ValueError):
        yita.from_csv(yita.to_csv(sample()).replace(before, after, 1))


def test_narc_sources(tmp_path):
    original = lz.compress(narc.pack([("test_texanm.bin", sample())]), lz.LZ11)
    archive = tmp_path / "model.narc.lz"
    archive.write_bytes(original)
    directory = tmp_path / "sources"
    narc.export(archive, directory, textures=True)
    csv = directory / "test_texanm.csv"
    assert csv.read_bytes() == yita.to_csv(sample())
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
    csv.write_bytes(csv.read_bytes().replace(b"-0.5", b"-0.25", 1))
    narc.build(archive, directory, output)
    [(name, data)] = narc.parse(lz.decompress(output.read_bytes()))
    assert yita.decode(data)[0].channels[0][0] == (-0.25, 4)
    parent, child = pac_inventory.inventory(
        {"Data_arc_pac/effect.pac": pac.pack_pac([(archive.name, original)])}
    )
    assert parent.access == child.access == "editor"
    csv.write_bytes(csv.read_bytes().replace(b"1,0,0,,,,", b"1,0,0,,,,\n3,0,0,,,,"))
    with pytest.raises(ValueError, match="track count"):
        narc.build(archive, directory, output)
    (directory / name).write_bytes(sample())
    with pytest.raises(ValueError, match="conflicting"):
        narc.build(archive, directory, output)
