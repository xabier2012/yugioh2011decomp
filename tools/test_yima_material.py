"""Material track layout, edits, rejection cases and NARC builds."""

import struct

import lz
import narc
import pac
import pac_inventory
import pytest
import yima_material as material


def sample():
    # Two tracks, one unused. Twelve constants and three alpha samples.
    header = struct.pack("<4s7I", b"YIMA", 0x9F670000, 324, 0x10010, 0x31313232, 0, 2, 32)
    entries = struct.pack("<IIHHI", 0, 0, 0, 0, 64) + struct.pack("<IIHHI", 1, 3, 0, 1, 168)
    channels = b"".join(struct.pack("<HHI", 3 if i == 12 else 1, 1, 272 + 4 * i) for i in range(13))
    values = struct.pack("<12I", *range(12)) + bytes([0, 31, 5, 0])
    return header + entries + bytes(104) + channels + values


CSV = (
    b"track,frames,flag8,frame,diffuseR,diffuseG,diffuseB,ambientR,ambientG,ambientB,"
    b"specularR,specularG,specularB,emissionR,emissionG,emissionB,alpha\n"
    b"0,0,0,,,,,,,,,,,,,,\n"
    b"1,3,0,0,0,1,2,3,4,5,6,7,8,9,10,11,0\n"
    b"1,3,0,1,,,,,,,,,,,,,31\n"
    b"1,3,0,2,,,,,,,,,,,,,5\n"
)


def test_material_layout():
    assert material.to_csv(sample()) == CSV
    assert material.from_csv(b"\xef\xbb\xbf" + CSV.replace(b"\n", b"\r\n")) == sample()
    assert material.encode(material.decode(sample())) == sample()
    narc.check_resource("test_matanm.bin", sample())


@pytest.mark.parametrize("offset,value", [
    (6, 0x68), (24, 3), (28, 16), (44, 0), (48, 2), (52, 0), (56, 2), (58, 0),
    (60, 164), (64, 1), (168, 2), (170, 0), (172, 20), (272, 32), (273, 1), (323, 1),
])
def test_bad_material(offset, value):
    data = bytearray(sample())
    data[offset] = value
    with pytest.raises(ValueError):
        material.decode(bytes(data))


@pytest.mark.parametrize("old,new", [
    (b"track", b"slot"), (b"0,0,0,", b"0,0,0,1"), (b"1,3,", b"2,3,"),
    (b",31\n", b",32\n"), (b",31\n", b",-1\n"), (b",31\n", b",\n"),
    (b",5\n", b",\n"), (b"1,3,0,1,", b"1,3,1,1,"), (b"1,3,0,1,", b"1,3,0,0,"),
    (b"1,3,0,2,", b"1,3,0,2,8"), (b"1,3,0,0,0,", b"1,3,0,0,,"),
    (b"1,3,", b"1,512,"), (b"1,3,0,", b"1,3,1,"), (b",31\n", b",31,\n"),
])
def test_bad_csv(old, new):
    with pytest.raises(ValueError):
        material.from_csv(CSV.replace(old, new), sample())


def test_length_and_padding():
    for frames in (1, 2, 5, 511):
        track = material.Track(frames, 1, [bytes([12])] * 12 + [bytes([31]) * frames])
        blob = material.encode([track])
        assert len(blob) == 200 + ((frames + 3) & ~3)
        assert material.decode(blob) == [track]
        assert material.from_csv(material.to_csv(blob)) == blob
    with pytest.raises(ValueError, match="length"):
        material.encode([material.Track(512, 0, [bytes([0])] * 13)])


def test_material_build(tmp_path):
    name = "test_matanm.bin"
    archive = tmp_path / "test.narc.lz"
    original = lz.compress(narc.pack([(name, sample())]), lz.LZ11)
    archive.write_bytes(original)
    directory = tmp_path / "materials"
    narc.export(archive, directory, materials=True)
    source = directory / "test_matanm.csv"
    assert source.read_bytes() == CSV
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
    source.write_bytes(CSV + b"2,0,0,,,,,,,,,,,,,,\n")
    with pytest.raises(ValueError, match="track count"):
        narc.build(archive, directory, output)
    assert output.read_bytes() == original
    edited = CSV.replace(b"1,3,0,1,", b"1,3,0,1,8").replace(b"1,3,0,2,", b"1,3,0,2,9")
    source.write_bytes(edited)
    narc.build(archive, directory, output)
    [(child, blob)] = narc.parse(lz.decompress(output.read_bytes()))
    assert child == name and material.to_csv(blob) == edited
    parent, inner = pac_inventory.inventory(
        {"Data_arc_pac/effect.pac": pac.pack_pac([(archive.name, original)])}
    )
    assert parent.access == inner.access == "editor"
    (directory / name).write_bytes(sample())
    with pytest.raises(ValueError, match="conflicting"):
        narc.build(archive, directory, output)
