"""Synthetic model trees for the YIMD editor and archive build."""

import struct

import lz
import narc
import pac
import pac_inventory
import pytest
import yimd
import yimd_material
import yimd_texture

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
    struct.pack_into("<II", data, 32, 0, 96)
    struct.pack_into("<II", data, 56, 0, 96)
    struct.pack_into("<II", data, 48, 4, 96)
    struct.pack_into("<I", data, 0x2C, 512)
    struct.pack_into("<6I", data, 0x40, 0, 512, 0, 512, 0, 512)
    for index, links in enumerate([(-1, 1, -1), (0, 2, 3), (1, -1, -1), (0, -1, -1)]):
        struct.pack_into("<bbbb", data, 96 + 104 * index + 64, *links, index % 2)
    return bytes(data)


def textured_model():
    data = bytearray(model()[:512]) + bytearray(124)
    struct.pack_into("<I", data, 0x2C, len(data))
    struct.pack_into("<6I", data, 0x40, 0, 512, 2, 512, 1, 616)
    struct.pack_into("<IHH6I", data, 512, 5, 8, 8, 576, 16, 592, 8, 0, 123)
    struct.pack_into("<IHH6I", data, 544, 2, 8, 8, 600, 16, 0, 0, 1, 234)
    struct.pack_into("<2I", data, 616, 624, 12)
    return data


def test_texture_payloads():
    textures, palettes = yimd_texture.decode(textured_model())
    assert textures == [(5, 8, 8, 576, 16, 592, 8, 0), (2, 8, 8, 600, 16, 0, 0, 1)]
    # Like m4773, the final palette is word-aligned but not eight-byte aligned.
    assert palettes == [(624, 12)]


def test_no_texture_payloads():
    data = model()
    assert yimd_texture.decode(data) == ([], [])
    header = b"palette,index,red,green,blue\n"
    assert yimd_texture.to_csv(data) == header
    assert yimd_texture.from_csv(header, data) == data
    with pytest.raises(ValueError, match="unknown"):
        yimd_texture.from_csv(header + b"0,0,0,0,0\n", data)


def test_palette_index_continues_across_upload_boundary():
    data = textured_model()
    size = 0x4004
    data[624:] = bytes(size)
    struct.pack_into("<I", data, 0x2C, len(data))
    struct.pack_into("<I", data, 620, size)
    source = yimd_texture.to_csv(data)
    assert source.endswith(b"0,8191,0,0,0\n0,8192,0,0,0\n0,8193,0,0,0\n")
    edited = source.replace(b"0,8192,0,0,0", b"0,8192,23,7,4")
    assert yimd_texture.from_csv(edited, data) == data[:-4] + struct.pack("<HH", 0x10F7, 0)


def test_palette_keys_and_high_bit():
    data = textured_model()
    data[616:] = struct.pack("<4I4H", 632, 4, 636, 4, 0x801F, 0x03E0, 0x7C00, 0xFFFF)
    struct.pack_into("<I", data, 0x2C, len(data))
    struct.pack_into("<I", data, 0x50, 2)
    source = yimd_texture.to_csv(data)
    assert source == (b"palette,index,red,green,blue\n0,0,31,0,0\n0,1,0,31,0\n"
                      b"1,0,0,0,31\n1,1,31,31,31\n")
    assert yimd_texture.from_csv(source, data) == data
    header, *rows = source.splitlines(keepends=True)
    edited = header + b"".join(reversed(rows)).replace(b"1,1,31,31,31", b"1,1,1,2,3")
    assert yimd_texture.from_csv(edited, data) == data[:-2] + struct.pack("<H", 0x8C41)


@pytest.mark.parametrize("old,new,reason", [
    (b"palette", b"bank", "header"),
    (b"0,0,0,0,0\n", b"", "missing color"),
    (b"0,1,0,0,0", b"0,0,0,0,0", "duplicate"),
    (b"0,1,0,0,0", b"1,1,0,0,0", "unknown"),
    (b"0,1,0,0,0", b"0,6,0,0,0", "unknown"),
    (b"0,1,0,0,0", b"0,1,-1,0,0", "channels"),
    (b"0,1,0,0,0", b"0,1,0,32,0", "channels"),
    (b"0,1,0,0,0", b"0,1,0,0", "columns"),
    (b"0,1,0,0,0", b'0,1,0,0,"0', "invalid YIMD palette CSV"),
])
def test_bad_palette_csv(old, new, reason):
    data = textured_model()
    source = yimd_texture.to_csv(data)
    with pytest.raises(ValueError, match=reason):
        yimd_texture.from_csv(source.replace(old, new), data)


@pytest.mark.parametrize("materials", [False, True])
def test_palette_archive(tmp_path, materials):
    data = textured_model()
    name = "test_mdl.bin"
    archive = tmp_path / "test.narc.lz"
    original = lz.compress(narc.pack([(name, data)]), lz.LZ11)
    archive.write_bytes(original)
    directory = tmp_path / "source"
    narc.export(archive, directory, model_palettes=True, model_materials=materials)
    palette = directory / "test_mdl.palettes.csv"
    nodes = directory / "test_mdl.csv"
    output = tmp_path / "out.narc.lz"
    assert (directory / "test_mdl.materials.csv").exists() == materials
    narc.build(archive, directory, output)
    assert output.read_bytes() == original
    with pytest.raises(ValueError, match="overwrite"):
        narc.build(archive, directory, palette)
    colors = palette.read_bytes()
    palette.write_bytes(colors.replace(b"0,5,0,0,0", b"0,5,32,31,31"))
    with pytest.raises(ValueError, match=r"test_mdl\.palettes\.csv: line 7: color channels"):
        narc.build(archive, directory, output)
    assert output.read_bytes() == original
    nodes.write_bytes(MOVED)
    palette.write_bytes(colors.replace(b"0,5,0,0,0", b"0,5,31,31,31"))
    narc.build(archive, directory, output)
    expected = yimd.from_csv(MOVED, data)[:-2] + b"\xff\x7f"
    assert narc.parse(lz.decompress(output.read_bytes())) == [(name, expected)]
    nodes.unlink()
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    (directory / name).write_bytes(data)
    with pytest.raises(ValueError, match="missing model node CSV"):
        narc.build(archive, directory, output)


@pytest.mark.parametrize(("offset", "value"), [
    (0x2C, 632), (0x40, 1), (0x48, 3), (0x4C, 508), (0x50, 3), (0x54, 620),
    (512, 7), (516, 8 << 16 | 9), (520, 580), (524, 12), (528, 0), (532, 4),
    (560, 616), (564, 8), (616, 620), (620, 0), (620, 10), (620, 16),
])
def test_invalid_texture_payloads(offset, value):
    data = textured_model()
    struct.pack_into("<I", data, offset, value)
    with pytest.raises(ValueError, match="YIMD"):
        yimd_texture.decode(data)


def material_model():
    data = bytearray(model())
    record = b"paint,blue\0".ljust(64, b"!") + bytes([1, 0, 0, 0, 2, 31, 0, 255, 255, 1, 2, *range(12), 99])
    data[96:96] = record
    struct.pack_into("<II", data, 32, 1, 96)
    struct.pack_into("<I", data, 52, 184)
    struct.pack_into("<5I", data, 68, 600, 0, 0, 0, 0)
    return bytes(data)


def test_material_archive(tmp_path):
    data = material_model()
    name = "test_mdl.bin"
    archive = tmp_path / "test.narc.lz"
    archive.write_bytes(lz.compress(narc.pack([(name, data)]), lz.LZ11))
    directory = tmp_path / "source"
    narc.export(archive, directory, model_materials=True)
    nodes = directory / "test_mdl.csv"
    materials = directory / "test_mdl.materials.csv"
    source = materials.read_bytes()
    assert nodes.read_bytes() == CSV
    assert yimd_material.from_csv(source, data) == data
    with pytest.raises(ValueError, match="overwrite"):
        narc.build(archive, directory, materials)
    nodes.write_bytes(MOVED)
    materials.write_bytes(source.replace(b"2,31,1,2,0,", b"3,0,2,0,17,"))
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    expected = bytearray(yimd.from_csv(MOVED, data))
    expected[96 + 0x44:96 + 0x46] = bytes([3, 0])
    expected[96 + 0x49:96 + 0x4C] = bytes([2, 0, 17])
    assert narc.parse(lz.decompress(output.read_bytes())) == [(name, expected)]
    nodes.unlink()
    with pytest.raises(ValueError, match="overwrite"):
        narc.export(archive, directory)
    (directory / name).write_bytes(data)
    with pytest.raises(ValueError, match="missing model node CSV"):
        narc.build(archive, directory, output)


@pytest.mark.parametrize("old,new", [
    (b"0,\"paint", b"1,\"paint"), (b"blue", b"red"), (b"1,0,0,0,2", b"2,0,0,0,2"),
    (b"2,31", b"1,31"), (b"2,31", b"2,32"), (b"31,1,2", b"31,1,3"),
    (b"10,11", b"10,-1"), (b"10,11", b"10,32"), (b"faces", b"face"),
])
def test_bad_material_csv(old, new):
    data = material_model()
    source = yimd_material.to_csv(data)
    with pytest.raises(ValueError):
        yimd_material.from_csv(source.replace(old, new), data)


def test_material_count():
    data = material_model()
    header, row = yimd_material.to_csv(data).splitlines(keepends=True)
    with pytest.raises(ValueError, match="expected original"):
        yimd_material.from_csv(header, data)
    with pytest.raises(ValueError, match="extra"):
        yimd_material.from_csv(header + row * 2, data)
    empty = bytearray(data[:96] + data[184:])
    struct.pack_into("<I", empty, 32, 0)
    struct.pack_into("<I", empty, 52, 96)
    struct.pack_into("<I", empty, 68, 512)
    assert yimd_material.from_csv(header, empty) == empty


@pytest.mark.parametrize("offset,value", [
    (32, 2), (36, 92), (60, 92), (96 + 10, 65), (96 + 0x47, 0), (96 + 0x48, 254), (96 + 0x45, 32),
])
def test_bad_material_template(offset, value):
    data = bytearray(material_model())
    data[offset] = value
    with pytest.raises(ValueError):
        yimd_material.to_csv(data)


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


@pytest.mark.parametrize("static", [False, True])
def test_visibility_archive(tmp_path, static):
    data = model()
    name = "test_mdl.bin"
    archive = tmp_path / "test.narc.lz"
    archive.write_bytes(lz.compress(narc.pack([(name, data)]), lz.LZ11))
    directory = tmp_path / "source"
    narc.export(archive, directory, node_visibility=True, static_transforms=static)
    source = directory / "test_mdl.csv"
    rows = source.read_bytes().splitlines()
    assert rows[0].endswith(b",visible")
    assert [row[-1:] for row in rows[1:]] == [b"0", b"1", b"0", b"1"]
    assert yimd.from_csv(source.read_bytes(), data) == data
    rows[2] = rows[2][:-1] + b"0"
    rows[3] = rows[3][:-1] + b"1"
    source.write_bytes(b"\n".join(rows))
    output = tmp_path / "out.narc.lz"
    narc.build(archive, directory, output)
    expected = bytearray(data)
    expected[96 + 104 + 67] = 0
    expected[96 + 208 + 67] = 1
    assert narc.parse(lz.decompress(output.read_bytes())) == [(name, expected)]
    legacy = yimd.to_csv(data, static_transforms=static)
    assert yimd.from_csv(legacy, expected) == expected


@pytest.mark.parametrize("value", [b"-1", b"2", b"true", b""])
def test_bad_visibility(value):
    source = yimd.to_csv(model(), node_visibility=True)
    with pytest.raises(ValueError, match="node 0: visible"):
        yimd.from_csv(source.replace(b"1,-1,0\n", b"1,-1," + value + b"\n", 1), model())


def test_bad_template_visibility():
    data = bytearray(model())
    data[96 + 67] = 255
    with pytest.raises(ValueError, match="invalid initial visibility"):
        yimd.to_csv(data, node_visibility=True)


def test_display_lists_and_commands():
    data = bytearray(96)
    struct.pack_into("<II", data, 0x28, 0, 96)
    assert yimd.display_lists(data) == []
    struct.pack_into("<II", data, 0x28, 2, 96)
    data.extend(struct.pack("<4I", 112, 24, 136, 8))
    data.extend(struct.pack("<8I", 0x40, 1, 0x23, 0x14, 0x41, 0x41, 0x14, 3))
    first, second = yimd.display_lists(data)
    assert list(yimd.commands(data, *first)) == [(112, 0x40), (120, 0x23), (132, 0x41)]
    assert list(yimd.commands(data, *second)) == [(136, 0x14)]
    with pytest.raises(ValueError, match="truncated YIMD geometry command"):
        list(yimd.commands(data, 112, 16))
    with pytest.raises(ValueError, match="unknown YIMD geometry opcode"):
        list(yimd.commands(data, 116, 4))


@pytest.mark.parametrize("offset,size", [(100, 8), (108, 8), (104, 0), (104, 7), (104, 12), (104, 4)])
def test_bad_display_list(offset, size):
    data = bytearray(112)
    struct.pack_into("<II", data, 0x28, 1, 96)
    struct.pack_into("<II", data, 96, offset, size)
    with pytest.raises(ValueError, match="display list"):
        yimd.display_lists(data)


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
