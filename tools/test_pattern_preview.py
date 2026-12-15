"""Single-frame PAT0 previews with independently selected textures and palettes."""

import csv
import struct
import sys

import materials
import mesh
import nsb
import pat0
import pytest
from PIL import Image
from test_mesh import texture_block, textured_model, transformed_model
from test_nodes import EMPTY
from test_pat0 import animation, table
from test_scene import assemble
from test_teximage import dictionary
from test_vis0 import animation as visibility


def pattern():
    track = struct.pack("<HHhH", 2, 0, 2048, 56)
    keys = struct.pack("<HBBHBB", 0, 0, 0, 2, 0, 1)
    return (
        struct.pack("<4sHBBHH", b"M\0PT", 4, 1, 2, 64, 80)
        + dictionary({b"Face #1": track}, 8)
        + keys
        + struct.pack("<16s16s16s", b"Tile", b"Red", b"Other_pl")
    )


def test_frame_selection():
    data = animation()
    assert pat0.frame(data, 0).keys["Face,L"].texture == "Closed"
    assert pat0.frame(data, 1).keys["Face,L"].texture == "Half"
    last = pat0.frame(data, 3)
    assert last.index == 3
    assert last.keys["Face,L"].texture == "Open"
    assert last.keys["Body"].palette == "Middle"
    for index in (-1, 4):
        with pytest.raises(ValueError, match="pattern frame"):
            pat0.frame(data, index)


def test_cli_combines_edited_pattern_and_visibility(tmp_path, monkeypatch):
    folder = tmp_path / "model"
    folder.mkdir()
    (folder / "MDL0.bin").write_bytes(assemble([EMPTY], [6, 0, 0, 0, 2, 0, 1]))
    (folder / "TEX0.bin").write_bytes(texture_block(4))
    anim = tmp_path / "anim"
    anim.mkdir()
    (anim / "PAT0.bin").write_bytes(pattern())
    vis = tmp_path / "vis"
    vis.mkdir()
    (vis / "VIS0.bin").write_bytes(visibility(4, 1, 13))

    def preview(name, *args):
        dest = tmp_path / name
        command = [
            "nsb.py",
            "preview-textured",
            str(folder),
            str(dest),
            "--pattern-animation",
            str(anim),
            "--apply-scene",
            *args,
        ]
        monkeypatch.setattr(sys, "argv", command)
        nsb.main()
        obj = (dest / "model.obj").read_text()
        mtl = (dest / "model.mtl").read_text()
        filename = mtl.split("map_Kd ")[1].splitlines()[0]
        with Image.open(dest / filename) as image:
            return obj, filename, image.getpixel((0, 0))

    obj, red, pixel = preview("first")
    assert "Texture pattern frame 0." in obj and "No animation" not in obj
    assert pixel == (255, 0, 0, 255)
    _, black, pixel = preview("second", "--frame", "2")
    assert red != black and pixel == (0, 0, 0, 255)
    header, a, b = table(pattern())
    b[4] = "1"
    with (anim / pat0.TABLE).open("w", newline="", encoding="utf-8-sig") as file:
        csv.writer(file).writerows([header, b, a])
    obj, filename, _ = preview(
        "edited", "--frame", "1", "--visibility-animation", str(vis)
    )
    assert "Texture pattern frame 1." in obj and "Visibility frame 1." in obj
    assert "o shape_" not in obj and filename == black
    assert (anim / "PAT0.bin").read_bytes() == pattern()
    with pytest.raises(ValueError, match="pattern frame"):
        preview("invalid", "--frame", "4")
    assert not (tmp_path / "invalid").exists()


def test_pattern_replaces_dimensions_and_magnification():
    data = bytearray(transformed_model(11, struct.pack("<hh", 4096, 0)))
    record = materials.records(bytes(data))[0]
    struct.pack_into("<HHii", data, record.offset + 32, 64, 16, 8192, 2048)
    surfaces, _, _ = mesh.material_library(
        bytes(data),
        texture_block(4),
        apply_transforms=True,
        pattern_frame=pat0.frame(pattern(), 0),
    )
    assert surfaces[0].size == (8, 8)
    assert surfaces[0].transform == mesh.TextureMatrix(0, -4096, 4096, 0, 0, 524288)


@pytest.mark.parametrize(
    "material,texture,palette,mode,message",
    [
        ("Missing", "Tile", "Red", 4, "material"),
        ("Face #1", "Missing", "Red", 4, "texture"),
        ("Face #1", "Tile", "Missing", 4, "palette"),
        ("Face #1", "Tile", "Red", 7, "unsupported"),
        ("Face #1", "Tile", "Red", 2, "addressing"),
        ("Face #1", "Tile", "Red", None, "requires model textures"),
    ],
)
def test_incompatible_bindings(tmp_path, material, texture, palette, mode, message):
    frame = pat0.Frame(0, {material: pat0.Key(0, 0, texture, palette)})
    data = texture_block(mode) if mode is not None else None
    output = tmp_path / "out"
    with pytest.raises(ValueError, match=message):
        mesh.preview_textured(textured_model(), data, output, pattern_frame=frame)
    assert not output.exists()
