"""Synthetic YIMA patterns, absolute times and model-specific resource indices."""

import struct

import lz
import narc
import pac
import pac_inventory
import pytest
import yima_pattern as pattern


def sample():
    # An empty slot followed by three keys with independently chosen palettes.
    return (struct.pack("<4s7I", b"YIMA", 0x9F680000, 96, 0x10010, 0x31313232, 0, 2, 32)
            + bytes(24) + struct.pack("<IHH4I", 1, 3, 10, 80, 84, 88, 0)
            + bytes([3, 1, 2, 0, 4, 4, 5, 0]) + struct.pack("<4H", 0, 2, 8, 0))


CSV = b"track,frames,frame,texture,palette\n0,0,,,\n1,10,0,3,4\n1,10,2,1,4\n1,10,8,2,5\n"


def test_round_trip():
    assert pattern.to_csv(sample()) == CSV
    assert pattern.from_csv(b"\xef\xbb\xbf" + CSV.replace(b"\n", b"\r\n")) == sample()
    expanded = pattern.from_csv(CSV + b"1,10,9,3,5\n", sample())
    assert pattern.decode(expanded)[1].keys[-1] == (9, 3, 5)
    assert pattern.from_csv(pattern.to_csv(expanded)) == expanded


@pytest.mark.parametrize("offset", [
    0, 6, 8, 12, 16, 20, 24, 28, 32, 40, 56, 60, 63, 64, 68, 72, 76, 83, 87, 88, 93, 94,
])
def test_bad_structure(offset):
    data = bytearray(sample())
    data[offset] ^= 0x40
    with pytest.raises(ValueError):
        pattern.to_csv(bytes(data))


@pytest.mark.parametrize("before,after", [
    (b"texture", b"tile"),
    (b"0,0,,,", b"0,0,,"),
    (b"0,0,,,", b"0,0,0,3,4"),
    (b"0,0,,,", b"0,0,,,\n0,0,,,"),
    (b"1,10,0", b"2,10,0"),
    (b"1,10,0", b"1,10,1"),
    (b"1,10,2", b"1,9,2"),
    (b"1,10,2", b"1,10,0"),
    (b"1,10,2", b"1,10,-1"),
    (b"1,10,8", b"1,10,2"),
    (b"1,10,8", b"1,10,10"),
    (b"3,4", b"256,4"),
    (b"3,4", b"3,256"),
    (b"3,4", b"3,"),
    (b"3,4", b'3,"4'),
])
def test_bad_csv(before, after):
    with pytest.raises(ValueError):
        pattern.from_csv(CSV.replace(before, after, 1))


def test_frame_limit():
    longer = CSV.replace(b"1,10,", b"1,74,")
    assert pattern.to_csv(pattern.from_csv(longer, sample())) == longer
    valid = CSV.replace(b"1,10,", b"1,511,")
    assert pattern.to_csv(pattern.from_csv(valid)) == valid
    with pytest.raises(ValueError, match="511"):
        pattern.from_csv(valid.replace(b"511", b"512"))


@pytest.mark.parametrize("edited,error", [
    (CSV + b"2,0,,,\n", "track count"),
    (CSV.replace(b"0,0,,,", b"0,10,0,3,4"), "active slots"),
    (CSV.replace(b"3,4", b"4,4"), "texture index"),
    (CSV.replace(b"3,4", b"3,3"), "palette index"),
])
def test_resource_limits(edited, error):
    with pytest.raises(ValueError, match=error):
        pattern.from_csv(edited, sample())


def test_archive(tmp_path):
    name = "test_texptn.bin"
    original = lz.compress(narc.pack([(name, sample())]), lz.LZ11)
    archive = tmp_path / "test.narc.lz"
    archive.write_bytes(original)
    directory = tmp_path / "patterns"
    narc.export(archive, directory, patterns=True)
    source = directory / "test_texptn.csv"
    assert source.read_bytes() == CSV
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
    source.write_bytes(CSV.replace(b"3,4", b"4,4"))
    with pytest.raises(ValueError, match="texture index"):
        narc.build(archive, directory, output)
    assert output.read_bytes() == original
    source.write_bytes(CSV + b"1,10,9,1,5\n")
    narc.build(archive, directory, output)
    [(child, blob)] = narc.parse(lz.decompress(output.read_bytes()))
    assert child == name and pattern.to_csv(blob) == source.read_bytes()
    parent, inner = pac_inventory.inventory(
        {"Data_arc_pac/effect.pac": pac.pack_pac([(archive.name, original)])}
    )
    assert parent.access == inner.access == "editor"
    (directory / name).write_bytes(sample())
    with pytest.raises(ValueError, match="conflicting"):
        narc.build(archive, directory, output)
