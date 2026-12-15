"""Synthetic Nitro 3D scenes with stack, display list and camera transforms."""

import csv
import struct
import sys

import mesh
import nodes
import nsb
import pytest
import scene
from test_mesh import model as two_shapes
from test_mesh import texture_block, textured_model
from test_nodes import EMPTY, model

# Rotate the X axis onto Y, then translate by one along X.
ROOT = struct.pack("<HH3i2h", 0x28C, 0, 4096, 0, 0, 0, 4096)
CHILD = struct.pack("<HH3i", 6, 0, 8192, 0, 0)
SCALED = struct.pack("<HH6i", 3, 0, 8192, 4096, 4096, 2048, 4096, 4096)


def assemble(records, commands, *, mode=0, stream=None):
    """Insert a node section and scene commands into a textured triangle."""
    template = textured_model()
    header = bytearray(template[:44] + bytes(20))
    node_data = model(*records)[64:-12]
    script = bytes(commands + [4, 0, 5, 0, 1])
    script += bytes(-len(script) % 4)
    shape = struct.unpack_from("<I", template, 12)[0]
    mats = template[52:shape]
    shapes = template[shape:]
    if stream is not None:
        shapes = shapes[:52] + struct.pack("<I", len(stream)) + stream
    start = len(header) + len(node_data)
    mat = start + len(script)
    end = mat + len(mats) + len(shapes)
    struct.pack_into("<5I", header, 0, end, start, mat, mat + len(mats), end)
    header[21] = mode
    header[23] = len(records)
    struct.pack_into("<ii", header, 28, 8192, 2048)
    return bytes(header) + node_data + script + mats + shapes


def lines(data):
    return [
        s
        for s in mesh.wavefront(data, apply_scene=True).splitlines()
        if s.startswith(("v ", "vn "))
    ]


def test_parent_and_local_position_scale():
    data = assemble([ROOT, CHILD], [6, 0, 0, 0, 6, 1, 0, 0, 11])
    assert lines(data) == ["vn 0 -1 0", "v 1 2 0", "v 1 4 0", "v -1 2 0"]
    original = mesh.wavefront(data)
    assert "v 1 0 0\n" in original
    assert "vn -1 0 0\n" in original


def test_restore_parent_and_draw_from_sibling():
    data = assemble(
        [ROOT, CHILD, EMPTY],
        [0x26, 0, 0, 0, 1, 0x66, 1, 0, 0, 2, 1, 0x46, 2, 0, 0, 1, 3, 2, 11, 0x2B],
    )
    assert lines(data) == ["vn 0 -1 0", "v 1 2 0", "v 1 3 0", "v 0 2 0"]


def test_inline_restore_scale_and_inherited_components():
    stream = (
        bytes([0x40, 0x22, 0x21, 0x24])
        + struct.pack("<4I", 0, 0, 512, 64)
        + bytes([0x14, 0x25, 0x1B, 0x28])
        + struct.pack("<Ihh3iI", 1, 4096, 0, 12288, 4096, 4096, 1)
        + bytes([0x41, 0, 0, 0])
    )
    data = assemble([ROOT, CHILD], [0x26, 0, 0, 0, 1, 6, 1, 0, 0], stream=stream)
    assert lines(data) == ["vn 0 -1 0", "v 1 3 0", "v 1 1 0", "v 1 3.000732421875 0"]
    assert mesh.MATRIX_WARNING in mesh.wavefront(data)
    assert mesh.MATRIX_WARNING not in mesh.wavefront(data, apply_scene=True)


def test_display_list_restore_carries_over_in_draw_order():
    template = two_shapes()
    header = bytearray(template[:44] + bytes(20))
    data = model(ROOT, CHILD)[64:-12]
    script = bytes([0x26, 0, 0, 0, 1, 6, 1, 0, 0, 5, 1, 5, 0, 1, 0, 0])
    start = 64 + len(data)
    shapes = start + len(script)
    size = shapes + len(template) - 44
    header[23] = 2
    struct.pack_into("<5I", header, 0, size, start, shapes, shapes, size)
    model_data = bytes(header) + data + script + template[44:]
    placement = scene.placements(model_data)
    # Shape 1 restores the root before shape 0 draws, despite OBJ dictionary order.
    assert placement.starts[1].origin == (4096, 8192, 0)
    assert placement.starts[0].origin == (4096, 0, 0)
    assert lines(model_data)[1] == "v 1 0 1"
    assert lines(model_data)[-4] == "v 1 0 0"


def test_repeated_extreme_scaling_fails_before_output():
    data = bytearray(assemble([ROOT], [6, 0, 0, 0] + [11] * 60))
    struct.pack_into("<i", data, 28, 0x7FFFFFFF)
    with pytest.raises(ValueError, match="overflow"):
        scene.placements(bytes(data))
    with pytest.raises(ValueError, match="position overflow"):
        scene.Matrix().scale((4096, 4096, 8192)).point((0, 0, 1e308))


def test_parent_inverse_is_applied_after_translation():
    data = assemble([SCALED, CHILD], [6, 0, 0, 2, 6, 1, 0, 1], mode=1)
    assert lines(data) == ["vn -1 0 0", "v 4 0 0", "v 5 0 0", "v 4 1 0"]


def test_billboard_keeps_origin_and_axis_lengths():
    data = assemble([ROOT, SCALED], [6, 0, 0, 0, 6, 1, 0, 0, 7, 1])
    assert lines(data) == ["vn -1 0 0", "v 1 0 0", "v 3 0 0", "v 1 1 0"]
    assert "axis-aligned camera" in mesh.wavefront(data, apply_scene=True)


@pytest.mark.parametrize(
    "commands,message",
    [
        ([3, 1], "uninitialized"),
        ([0x26, 0, 0, 0, 32], "slot"),
        ([6, 1, 0, 0], "node"),
        ([6, 0, 1, 0], "parent"),
        ([6, 0, 0, 1], "cache"),
        ([6, 0, 0, 0, 7, 1], "billboard"),
        ([6, 0, 0, 0, 6, 0, 0, 0], "node"),
        ([], "placement"),
    ],
)
def test_invalid_scene(commands, message):
    data = assemble([ROOT], commands, mode=1)
    with pytest.raises(ValueError, match=message):
        scene.placements(data)


def test_cli_applies_node_edits_and_preserves_surfaces(tmp_path, monkeypatch):
    folder = tmp_path / "input"
    folder.mkdir()
    data = assemble([ROOT, SCALED], [6, 0, 0, 0, 6, 1, 0, 0])
    (folder / "MDL0.bin").write_bytes(data)
    (folder / "TEX0.bin").write_bytes(texture_block())
    for kind, values in [
        ("translations", ["-2", "0", "0"]),
        ("rotations", ["1", "0", "0", "0", "1", "0", "0", "0", "1"]),
        ("scales", ["3", "1", "1", "auto", "auto", "auto"]),
    ]:
        nodes.export(folder, kind)
        path = folder / f"{kind}.csv"
        header, row = csv.reader(path.read_text().splitlines())
        row[-len(values) :] = values
        with path.open("w", newline="") as stream:
            csv.writer(stream).writerows([header, row])
    local, output = tmp_path / "local", tmp_path / "scene"
    for dest, flags in [(local, []), (output, ["--apply-scene", "--apply-transforms"])]:
        monkeypatch.setattr(
            sys, "argv", ["nsb.py", "preview-textured", str(folder), str(dest), *flags]
        )
        nsb.main()
    assert "v 0 0 0\n" in (local / "model.obj").read_text()
    assert "v -2 0 0\nv" in (output / "model.obj").read_text()
    assert "v 1 0 0\n" in (output / "model.obj").read_text()
    for path in local.iterdir():
        if path.suffix != ".obj":
            assert (output / path.name).read_bytes() == path.read_bytes()
    assert (folder / "MDL0.bin").read_bytes() == data
