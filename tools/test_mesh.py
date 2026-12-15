"""Synthetic display lists for the local-space OBJ preview."""

import csv
import struct
import sys

import geometry
import materials
import mesh
import nsb
import pytest
import teximage
from PIL import Image
from test_materials import material
from test_teximage import block, dictionary, mixed_model


@pytest.mark.parametrize(
    "mode,count,expected",
    [
        (0, 6, [(0, 1, 2), (3, 4, 5)]),
        (1, 8, [(0, 1, 2, 3), (4, 5, 6, 7)]),
        (2, 5, [(0, 1, 2), (2, 1, 3), (2, 3, 4)]),
        (3, 6, [(0, 1, 3, 2), (2, 3, 5, 4)]),
    ],
)
def test_face_order(mode, count, expected):
    assert list(mesh.faces(mode, count)) == expected


@pytest.mark.parametrize(
    "mode,count", [(0, 0), (0, 4), (1, 3), (2, 2), (3, 2), (3, 5), (4, 6)]
)
def test_bad_primitives(mode, count):
    with pytest.raises(ValueError):
        list(mesh.faces(mode, count))


def model():
    first = (
        bytes([0x40, 0x21, 0x23, 0x25])
        + struct.pack("<IIhhh2xhh", 0, 512, 0, 0, 4096, 4096, 0)
        + bytes([0x26, 0x41, 0x40, 0x27])
        + struct.pack("<hhIhh", 0, 8192, 0, 4096, -4096)
        + bytes([0x28, 0x24, 0x41, 0])
        + struct.pack("<II", 1023 | (256 << 10), 64 | (960 << 10) | (32 << 20))
    )
    second = (
        bytes([0x40, 0x14, 0x24, 0x25])
        + struct.pack("<IIIhh", 3, 1, 0, 4096, 0)
        + bytes([0x25, 0x25, 0x41, 0])
        + struct.pack("<hhhh", 0, 4096, 4096, 4096)
    )
    size = 44 + 64 + 32 + len(first) + len(second)
    return (
        struct.pack("<5I5xB10x4H", size, 44, 44, 44, size, 2, 10, 3, 2, 1)
        + struct.pack(
            "<BBHHH12xHHII16s16s", 0, 2, 64, 8, 20, 4, 12, 64, 80, b"Face #1", b"Back"
        )
        + struct.pack("<HHIII", 0, 16, 1, 32, len(first))
        + struct.pack("<HHIII", 0, 16, 0, 16 + len(first), len(second))
        + first
        + second
    )


def test_local_coordinates_and_shape_boundaries():
    text = mesh.wavefront(model())
    assert mesh.MATRIX_WARNING in text
    assert [s for s in text.splitlines() if not s.startswith("#")] == [
        "o shape_000_Face__1",
        "vn -1 0 0",
        "v 0 0 1",
        "v 1 0 1",
        "v 0 0 2",
        "f 1//1 2//1 3//1",
        "v 0 1 -1",
        "v -0.000244140625 1.0625 -1",
        "v 1 -1 0.5",
        "f 4//1 5//1 6//1",
        "o shape_001_Back",
        "v 0 0 0",
        "v 1 0 0",
        "v 0 1 0",
        "v 1 1 0",
        "f 7 8 10 9",
    ]


def test_zero_normal():
    data = bytearray(model())
    struct.pack_into("<I", data, 148, 0)
    text = mesh.wavefront(bytes(data))
    assert "vn " not in text
    assert "f 1 2 3\n" in text


@pytest.mark.parametrize("offset", [36, 38, 40, 42])
def test_bad_counts(offset):
    data = bytearray(model())
    data[offset] ^= 1
    with pytest.raises(ValueError, match="count"):
        mesh.wavefront(bytes(data))


def test_position_overflow():
    data = bytearray(model())
    struct.pack_into("<h", data, 176, 32767)
    with pytest.raises(ValueError, match="overflow"):
        mesh.wavefront(bytes(data))


def test_missing_face_counts():
    with pytest.raises(ValueError, match="missing model face counts"):
        mesh.wavefront(b"")


def test_no_initial_position():
    data = bytearray(model())
    data[142] = 0x25
    with pytest.raises(ValueError, match="initial vertex"):
        mesh.wavefront(bytes(data))


def test_preview_cli_uses_current_tables(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "mesh"
    folder.mkdir()
    binary = folder / "MDL0.bin"
    binary.write_bytes(model())
    geometry.export(folder, kind="vertices")
    geometry.export(folder, kind="normals")
    for name in ("vertices.csv", "normals.csv"):
        table = folder / name
        rows = list(csv.reader(table.read_text().splitlines()))
        rows[1][-3:] = ["0", "0", "-1"]
        with table.open("w", newline="") as stream:
            csv.writer(stream).writerows(rows)
    output = tmp_path / "out" / "new mesh.obj"
    monkeypatch.setattr(
        sys, "argv", ["nsb.py", "preview-obj", str(folder), str(output)]
    )
    nsb.main()
    assert mesh.MATRIX_WARNING in capsys.readouterr().err
    text = output.read_text()
    assert "vn 0 0 -1\nv 0 0 -1\nv 1 0 -1\n" in text
    assert binary.read_bytes() == model()
    with pytest.raises(FileExistsError):
        nsb.main()
    assert output.read_text() == text
    with pytest.raises(ValueError, match="output file"):
        mesh.preview_obj(folder, binary)
    (folder / "vertices.csv").write_text("bad")
    with pytest.raises(ValueError, match="vertices.csv"):
        mesh.preview_obj(folder, tmp_path / "invalid.obj")
    assert not (tmp_path / "invalid.obj").exists()


def scene(data):
    data += bytes(-len(data) % 4)
    return struct.pack("<4xII12xBB18x", 44, 44 + len(data), 2, 2) + data


@pytest.mark.parametrize("op", [4, 0x24, 0x44])
def test_scene_assignments_in_draw_order(op):
    commands = bytes(
        [0x66, 0, 0, 0, 0, 0, 2, 0, 1, 0x0B, op, 0, 5, 1, 4, 1, 5, 0, 0x2B, 1]
    )
    assert mesh.shape_materials(scene(commands)) == {1: 0, 0: 1}


@pytest.mark.parametrize(
    "data",
    [
        [5, 0, 1],
        [4, 2, 5, 0, 1],
        [4, 0, 5, 2, 1],
        [4, 0, 5, 0, 5, 0, 1],
        [4, 0, 5, 0, 1],
        [4, 0, 5, 0, 5, 1, 1, 1],
        [4, 0, 5, 0, 5, 1, 1, 0, 0, 0, 0],
        [0x66],
        [0xFF],
        [4, 0, 5, 1],
    ],
)
def test_invalid_scene_commands(data):
    with pytest.raises(ValueError):
        mesh.shape_materials(scene(bytes(data)))


def textured_model():
    drawing = bytes([4, 0, 5, 0, 1, 0, 0, 0])
    section = struct.pack("<HH", 44, 84)
    section += dictionary({b"Face #1": struct.pack("<I", 128)}, 4)
    section += dictionary({b"Tile": struct.pack("<HBB", 124, 1, 0)}, 4)
    section += dictionary({b"Red": struct.pack("<HBB", 125, 1, 0)}, 4)
    record = bytearray(material(0x1FCE, 44))
    struct.pack_into("<HH", record, 32, 8, 8)
    section += bytes(4) + record
    stream = bytes([0x40, 0x21, 0x22, 0x24])
    stream += struct.pack("<IIhhI", 0, 512, -64, 32, 0)
    stream += bytes([0x22, 0x24, 0x24, 0x41])
    stream += struct.pack("<hhII", 192, 128, 64, 64 << 10)
    shape = dictionary({b"Triangle": struct.pack("<I", 40)}, 4)
    shape += struct.pack("<HHIII", 0, 16, 5, 16, len(stream)) + stream
    start = 44 + len(drawing) + len(section)
    total = start + len(shape)
    return (
        struct.pack("<5I4xBB10x4H", total, 44, 52, start, total, 1, 1, 3, 1, 1, 0)
        + drawing
        + section
        + shape
    )


def texture_block(mode=2):
    return block(mode).replace(b"Unused" + bytes(10), b"Other_pl" + bytes(8))


@pytest.mark.parametrize("mode", [1, 2, 3, 4, 6, 7])
def test_material_and_uv_references(mode):
    data = textured_model()
    surfaces, library, images = mesh.material_library(data, texture_block(mode))
    text = mesh.wavefront(data, surfaces)
    assert "mtllib model.mtl\n" in text
    assert "usemtl material_000_Face__1\n" in text
    assert "vt -0.5 0.75\n" in text
    assert "vt 1.5 0\n" in text
    assert "f 1/1/1 2/2/1 3/2/1\n" in text
    assert (
        "newmtl material_000_Face__1\nKd 1 0 0\nKa 0 1 0\nKs 0 0 1\nKe 1 1 1\n"
        in library
    )
    assert "map_Kd texture_001.png" in library
    assert set(images) == {"texture_001.png"}
    assert images["texture_001.png"].mode == "RGBA"


def test_textured_preview_cli(tmp_path, monkeypatch):
    folder = tmp_path / "model"
    folder.mkdir()
    (folder / "MDL0.bin").write_bytes(textured_model())
    (folder / "TEX0.bin").write_bytes(texture_block())
    geometry.export(folder)
    materials.export(folder)
    teximage.export(folder)
    coords = folder / "texcoords.csv"
    coords.write_text(coords.read_text().replace(",-4,2\n", ",2,4\n"))
    colors = folder / "materials.csv"
    colors.write_text(colors.read_text().replace(",31,0,0,0,31,0,", ",0,31,0,0,31,0,"))
    with Image.open(folder / "texture_001.png") as original:
        edited = original.copy()
    edited.putpixel((0, 0), 1)
    edited.save(folder / "texture_001.png", bits=8)
    output = tmp_path / "new folder"
    monkeypatch.setattr(
        sys, "argv", ["nsb.py", "preview-textured", str(folder), str(output)]
    )
    nsb.main()
    assert "vt 0.25 0.5\n" in (output / "model.obj").read_text()
    assert "Kd 0 1 0\n" in (output / "model.mtl").read_text()
    with Image.open(output / "texture_001.png") as preview:
        assert preview.getpixel((0, 0)) == (255, 0, 0, 255)
    with pytest.raises(FileExistsError):
        nsb.main()
    assert (folder / "MDL0.bin").read_bytes() == textured_model()


def test_missing_texture_and_bad_dimensions(tmp_path):
    with pytest.raises(ValueError, match="missing texture"):
        mesh.preview_textured(textured_model(), None, tmp_path / "bad")
    data = bytearray(textured_model())
    data[52 + 128 + 32] = 16
    with pytest.raises(ValueError, match="wrong dimensions"):
        mesh.preview_textured(bytes(data), texture_block(), tmp_path / "bad")
    assert not (tmp_path / "bad").exists()


def test_compressed_preview_and_unused_texture(tmp_path):
    _, _, data, _, _ = mixed_model(tmp_path)
    model = textured_model().replace(b"Tile" + bytes(12), b"Other" + bytes(11))
    model = model.replace(b"Red" + bytes(13), b"Other_pl" + bytes(8))
    data = bytes(data).replace(b"Red" + bytes(13), b"Tile_pl" + bytes(9))
    _, library, images = mesh.material_library(model, data)
    assert set(images) == {"texture_000.png"}
    assert "map_Kd texture_000.png" in library
    image = images["texture_000.png"]
    assert image.getpixel((0, 0)) == (255, 0, 0, 255)
    assert image.getpixel((3, 0)) == (0, 0, 0, 0)


def test_missing_or_unexpected_uvs():
    surfaces = {0: mesh.Surface("Test", (8, 8))}
    with pytest.raises(ValueError, match="missing texture coordinates"):
        mesh.wavefront(model(), surfaces)
    with pytest.raises(ValueError, match="coordinates without texture"):
        mesh.wavefront(textured_model(), {0: mesh.Surface("Test", None)})


def transformed_model(flags, tail, mode=1):
    data = bytearray(textured_model())
    at = 52 + 128
    struct.pack_into("<H", data, at + 2, 44 + len(tail))
    struct.pack_into("<I", data, at + 20, mode << 30)
    struct.pack_into("<H", data, at + 30, 0x1FC0 | flags)
    struct.pack_into("<ii", data, at + 36, 4096, 4096)
    data[at + 44 : at + 44] = tail
    for pos in (0, 12, 16):
        value = struct.unpack_from("<I", data, pos)[0]
        struct.pack_into("<I", data, pos, value + len(tail))
    return bytes(data)


@pytest.mark.parametrize(
    "flags,tail,expected",
    [
        (13, struct.pack("<ii", 8192, 12288), ["vt -1 2.25", "vt 3 0"]),
        (7, struct.pack("<ii", 1024, 512), ["vt -0.75 0.625", "vt 1.25 -0.125"]),
        (
            5,
            struct.pack("<4i", 8192, 12288, 1024, 512),
            ["vt -1.5 1.875", "vt 2.5 -0.375"],
        ),
        (11, struct.pack("<hh", 4096, 0), ["vt 0.25 -0.5", "vt 1 1.5"]),
        (
            1,
            struct.pack("<iihhii", 8192, 8192, 4096, 0, 2048, 0),
            ["vt -0.5 -1", "vt 1 3"],
        ),
    ],
)
def test_static_transform_cases(flags, tail, expected):
    model = transformed_model(flags, tail)
    raw, library, images = mesh.material_library(model, texture_block())
    surfaces, newlib, newimages = mesh.material_library(
        model, texture_block(), apply_transforms=True
    )
    assert library == newlib
    assert newimages["texture_001.png"].tobytes() == images["texture_001.png"].tobytes()
    before = mesh.wavefront(model, raw)
    after = mesh.wavefront(model, surfaces)
    assert [s for s in before.splitlines() if s.startswith("vt ")] == [
        "vt -0.5 0.75",
        "vt 1.5 0",
    ]
    assert [s for s in after.splitlines() if s.startswith("vt ")] == expected
    assert [s for s in before.splitlines() if not s.startswith(("vt ", "#"))] == [
        s for s in after.splitlines() if not s.startswith(("vt ", "#"))
    ]


def test_nonsquare_rotation_and_magnification():
    data = bytearray(transformed_model(11, struct.pack("<hh", 4096, 0)))
    record = materials.records(bytes(data))[0]
    struct.pack_into("<HH", data, record.offset + 32, 64, 16)
    transform = materials.transforms(bytes(data))[0]
    matrix = mesh.texture_matrix(bytes(data), record, transform)
    assert matrix == mesh.TextureMatrix(0, -1024, 16384, 0, 0, 1048576)
    assert matrix.apply(512, 128) == (512, 128)
    struct.pack_into("<ii", data, record.offset + 36, 8192, 2048)
    assert mesh.texture_matrix(bytes(data), record, transform) == mesh.TextureMatrix(
        0, -2048, 8192, 0, 0, 524288
    )


def test_matrix_signed_truncation():
    data = transformed_model(1, struct.pack("<iihhii", 4097, 4095, -1, 4095, -1, 1))
    matrix = mesh.texture_matrix(
        data, materials.records(data)[0], materials.transforms(data)[0]
    )
    assert matrix.ss == 4095 and matrix.tt == 4094
    assert matrix.ts == -2 and matrix.st == 1
    assert matrix.offset_s == 392 and matrix.offset_t == 248
    assert mesh.signed_word(0xFFFFFFFF) == -1
    assert mesh.signed_word(-0x80000001) == 0x7FFFFFFF


def test_generation_modes():
    model = transformed_model(13, struct.pack("<ii", 8192, 8192), 0)
    surfaces, _, _ = mesh.material_library(
        model, texture_block(), apply_transforms=True
    )
    assert surfaces[0].transform is None
    for mode in (2, 3):
        model = transformed_model(13, struct.pack("<ii", 8192, 8192), mode)
        with pytest.raises(ValueError, match="unsupported texture generation"):
            mesh.material_library(model, texture_block(), apply_transforms=True)


def test_cli_applies_current_transform_table(tmp_path, monkeypatch):
    folder = tmp_path / "model"
    folder.mkdir()
    model = transformed_model(13, struct.pack("<ii", 4096, 4096))
    (folder / "MDL0.bin").write_bytes(model)
    (folder / "TEX0.bin").write_bytes(texture_block())
    materials.export(folder, transform=True)
    table = folder / "transforms.csv"
    rows = list(csv.reader(table.read_text().splitlines()))
    rows[1][3:5] = ["2", "3"]
    with table.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    for apply in (False, True):
        output = tmp_path / str(apply)
        args = ["nsb.py", "preview-textured", str(folder), str(output)]
        if apply:
            args.append("--apply-transforms")
        monkeypatch.setattr(sys, "argv", args)
        nsb.main()
        text = (output / "model.obj").read_text()
        assert ("vt -1 2.25\n" if apply else "vt -0.5 0.75\n") in text
    assert (folder / "MDL0.bin").read_bytes() == model
