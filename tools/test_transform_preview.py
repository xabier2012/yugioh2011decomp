"""SRT0 frame sampling, matrix overrides and textured OBJ exports."""

import csv
import struct
import sys

import mesh
import nsb
import pytest
import srt0
from test_mesh import texture_block, transformed_model
from test_pattern_preview import pattern
from test_srt0 import animation, rows


def test_signed_interpolation_and_full_rate_tail():
    values = [srt0.frame(animation(), i).transforms["Face,L"] for i in range(6)]
    assert values[0].scale == (4096, 32768)
    assert values[0].rotation == (0, 4096)
    assert [v.translation[0] for v in values] == [
        -2147483648,
        1073739776,
        -4096,
        -2048,
        0,
        2147483647,
    ]
    assert [v.translation[1] for v in values] == [
        -32768,
        -24577,
        -16385,
        -8193,
        -1,
        32767,
    ]


def test_step_four_wraps_before_shift():
    data = bytearray(animation()[:112])
    struct.pack_into("<I", data, 60, 0x80000004)
    data.extend(struct.pack("<3i", 0x60000000, 0, 1))
    # At the midpoint the reader adds the two samples once before halving.
    assert [
        srt0.frame(bytes(data), i).transforms["Face,L"].translation[1]
        for i in (1, 2, 3)
    ] == [0x08000000, 0x30000000, 0x18000000]


@pytest.mark.parametrize("index", [-1, 6])
def test_bad_frame(index):
    with pytest.raises(ValueError, match="transform frame"):
        srt0.frame(animation(), index)


def test_wrong_model(tmp_path):
    output = tmp_path / "out"
    with pytest.raises(ValueError, match="unknown transform material"):
        mesh.preview_textured(
            transformed_model(15, b""),
            texture_block(),
            output,
            transform_frame=srt0.frame(animation(), 0),
        )
    assert not output.exists()


@pytest.mark.parametrize("mode", [0, 1])
def test_cli_overrides_static_matrix_and_reads_edits(tmp_path, monkeypatch, mode):
    model = tmp_path / "model"
    folder = tmp_path / "animation"
    pat = tmp_path / "pattern"
    for path in (model, folder, pat):
        path.mkdir()
    original = transformed_model(13, struct.pack("<ii", 8192, 8192), mode)
    (model / "MDL0.bin").write_bytes(original)
    (model / "TEX0.bin").write_bytes(texture_block(4))
    (pat / "PAT0.bin").write_bytes(pattern())
    data = bytearray(animation().replace(b"Face,L\0", b"Face #1"))
    for offset in (40, 88):
        struct.pack_into("<i", data, offset, 4096)
    struct.pack_into("<4i3h", data, 96, 0, 2048, 0, 0, 0, 2048, 0)
    (folder / "SRT0.bin").write_bytes(data)

    def preview(name, *args):
        dest = tmp_path / name
        command = [
            "nsb.py",
            "preview-textured",
            str(model),
            str(dest),
            "--transform-animation",
            str(folder),
            *args,
        ]
        monkeypatch.setattr(sys, "argv", command)
        nsb.main()
        obj = (dest / "model.obj").read_text()
        assert "No animation" not in obj and "Static texture matrices" not in obj
        return obj, [line for line in obj.splitlines() if line.startswith("vt ")]

    obj, uv = preview("first")
    assert "Texture transform frame 0" in obj
    assert uv == ["vt -0.5 0.75", "vt 1.5 0"]
    obj, uv = preview("second", "--frame", "1")
    assert uv == ["vt -0.75 0.625", "vt 1.25 -0.125"]
    table = rows(bytes(data))
    table[5][5] = "-0.5"
    with (folder / srt0.TABLE).open("w", newline="", encoding="utf-8-sig") as file:
        csv.writer(file).writerows(table[:1] + table[:0:-1])
    obj, uv = preview(
        "edited", "--frame", "1", "--apply-transforms", "--pattern-animation", str(pat)
    )
    assert "Texture pattern frame 1" in obj and "Texture transform frame 1" in obj
    assert uv == ["vt -0.25 0.625", "vt 1.75 -0.125"]
    assert (folder / "SRT0.bin").read_bytes() == data
    assert (model / "MDL0.bin").read_bytes() == original
