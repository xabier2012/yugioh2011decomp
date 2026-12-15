"""Single-frame MAT0 previews and composition with PAT0 and VIS0."""

import csv
import struct
import sys

import mat0
import mesh
import nsb
import pytest
from test_mat0 import animation, rows
from test_mesh import texture_block, textured_model
from test_nodes import EMPTY
from test_pattern_preview import pattern
from test_scene import assemble
from test_teximage import dictionary
from test_vis0 import animation as visibility


def test_material_channels_and_step_four_interpolation():
    frames = [mat0.frame(animation(), i) for i in range(7)]
    assert [f.values["Body"].alpha for f in frames] == [0, 7, 15, 23, 31, 12, 8]
    for index, frame in enumerate(frames):
        assert frame.index == index
        value = frame.values["Face,L"]
        assert value.colors == (index + 1 if index else 0x7C1F, 31, 0, 0)
        assert value.alpha == 20
        assert frame.values["Body"].colors == (0x7FFF, 0, 0, 0)


@pytest.mark.parametrize("index", [-1, 7])
def test_bad_material_frame(index):
    with pytest.raises(ValueError, match="material frame"):
        mat0.frame(animation(), index)


def test_unknown_material_stops_before_writing(tmp_path):
    out = tmp_path / "out"
    with pytest.raises(ValueError, match="unknown animated material"):
        mesh.preview_textured(
            textured_model(),
            texture_block(),
            out,
            material_frame=mat0.frame(animation(), 0),
        )
    assert not out.exists()


def single_track():
    base = 0x20060000
    record = struct.pack("<5I", base | 31, base | 992, base | 31744, base, 0x80040040)
    return (
        struct.pack("<4sHH", b"M\0AM", 6, 0)
        + dictionary({b"Face #1": record}, 20)
        + bytes([31, 0, 13, 0])
    )


def test_material_cli_and_shared_frame(tmp_path, monkeypatch):
    model = tmp_path / "model"
    model.mkdir()
    (model / "MDL0.bin").write_bytes(assemble([EMPTY], [6, 0, 0, 0, 2, 0, 1]))
    (model / "TEX0.bin").write_bytes(texture_block(4))
    anim, pat, vis = (tmp_path / name for name in ("mat", "pat", "vis"))
    for folder in (anim, pat, vis):
        folder.mkdir()
    (anim / "MAT0.bin").write_bytes(single_track())
    (pat / "PAT0.bin").write_bytes(pattern())
    (vis / "VIS0.bin").write_bytes(visibility(4, 1, 11))

    def preview(name, *args):
        dest = tmp_path / name
        command = [
            "nsb.py",
            "preview-textured",
            str(model),
            str(dest),
            "--apply-scene",
            "--material-animation",
            str(anim),
            *args,
        ]
        monkeypatch.setattr(sys, "argv", command)
        nsb.main()
        return (dest / "model.obj").read_text(), (dest / "model.mtl").read_text()

    obj, mtl = preview("first")
    assert "Material frame 0." in obj and "No animation" not in obj
    assert "Kd 1 0 0\nKa 0 1 0\nKs 0 0 1\nKe 0 0 0\nd 1\n" in mtl
    _, last = preview("last", "--frame", "5")
    assert f"d {13 / 31:.8g}\n" in last

    header, *keys = rows(single_track())
    keys[0][4:7] = ["0", "31", "31"]
    keys[5][-1] = "11"
    with (anim / mat0.TABLE).open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([header, *reversed(keys)])
    opts = ["--pattern-animation", str(pat), "--visibility-animation", str(vis)]
    obj, mtl = preview("combined", "--frame", "2", *opts)
    assert "Material frame 2." in obj and "Texture pattern frame 2." in obj
    assert "Visibility frame 2." in obj and "o shape_" not in obj
    assert "Kd 0 1 1\n" in mtl and f"d {21 / 31:.8g}\n" in mtl
    assert "map_Kd texture_001_palette_0.png" in mtl
    assert (anim / "MAT0.bin").read_bytes() == single_track()
    with pytest.raises(ValueError, match="pattern frame"):
        preview("out_of_bounds", "--frame", "5", *opts[:2])
    assert not (tmp_path / "out_of_bounds").exists()
