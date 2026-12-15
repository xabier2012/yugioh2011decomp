"""Static visibility in BYYP scene streams and OBJ previews."""

import csv
import struct
import sys
from io import StringIO

import lz
import mesh
import nsb
import pytest
import visibility
from test_mesh import model as two_shapes
from test_mesh import texture_block
from test_nodes import EMPTY, model
from test_scene import assemble


def scene_model(script):
    template = two_shapes()
    header = bytearray(template[:44] + bytes(20))
    node = model(EMPTY)[64:-12]
    script = bytes(script + [1])
    script += bytes(-len(script) % 4)
    start = 64 + len(node)
    shapes = start + len(script)
    size = shapes + len(template) - 44
    header[23] = 1
    struct.pack_into("<5I", header, 0, size, start, shapes, shapes, size)
    return bytes(header) + node + script + template[44:]


def repeated(a=0x80, b=0x43):
    return scene_model([0x26, 0, 0, 0, 1, 2, 0, a, 5, 0, 2, 0, b, 5, 1])


def table(data):
    return list(csv.reader(StringIO(visibility.export_csv(data))))


def rebuild(data, rows):
    stream = StringIO()
    csv.writer(stream).writerows(rows)
    stream.seek(0)
    return visibility.build(data, stream)


def test_repeated_node_and_independent_flags(tmp_path):
    data = repeated()
    header, first, last = table(data)
    assert first == ["5", "0", "Part,0", "0", "0", "0"]
    assert last == ["10", "0", "Part,0", "1", "1", "1"]
    assert rebuild(data, [header, last, first]) == data
    source = tmp_path / "test.lznsbmd"
    template = lz.compress(nsb.Resource(".lznsbmd", "Test", data).encode(), lz.LZ11)
    source.write_bytes(template)
    folder = tmp_path / "edit"
    nsb.export(source, folder)
    visibility.export(folder)
    assert nsb.rebuild(template, folder) == template
    first[-1], last[-1] = "1", "0"
    with (folder / "visibility.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        csv.writer(stream).writerows([header, last, first])
    assert nsb.parse(nsb.rebuild(template, folder)).payload == repeated(0x81, 0x42)
    assert (folder / "MDL0.bin").read_bytes() == data


def test_group_covers_multiple_draws_in_command_order():
    data = scene_model([2, 0, 1, 4, 0, 5, 1, 4, 1, 5, 0])
    header, row = table(data)
    assert row[3] == "1 0"
    row[-1] = "0"
    changed = rebuild(data, [header, row])
    assert "o shape_" not in mesh.wavefront(changed, visible_only=True)
    assert mesh.wavefront(changed).count("o shape_") == 2


def test_preview_reindexes_faces_after_hidden_shape():
    data = repeated()
    text = mesh.wavefront(data, visible_only=True, apply_scene=True)
    assert "shape_000" not in text and "shape_001" in text
    assert text.count("\nv ") == 4 and "\nvn " not in text
    assert "f 1 2 4 3\n" in text
    assert mesh.wavefront(data, apply_scene=True).count("\nv ") == 10


def test_cli_uses_current_visibility(tmp_path, monkeypatch):
    folder = tmp_path / "model"
    folder.mkdir()
    data = assemble([EMPTY], [6, 0, 0, 0, 2, 0, 0])
    (folder / "MDL0.bin").write_bytes(data)
    (folder / "TEX0.bin").write_bytes(texture_block())
    monkeypatch.setattr(sys, "argv", ["nsb.py", "visibility", str(folder)])
    nsb.main()
    path = folder / "visibility.csv"
    for visible in ("0", "1"):
        output = tmp_path / visible
        header, row = table(data)
        row[-1] = visible
        with path.open("w", newline="") as stream:
            csv.writer(stream).writerows([header, row])
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "nsb.py",
                "preview-textured",
                str(folder),
                str(output),
                "--visible-only",
                "--apply-scene",
            ],
        )
        nsb.main()
        text = (output / "model.obj").read_text()
        assert text.count("\nf ") == int(visible)
        assert text.count("\nv ") == int(visible) * 3
        assert text.count("\nvt ") == int(visible) * 2
        assert text.count("\nvn ") == int(visible)
    assert (tmp_path / "0/model.mtl").read_bytes() == (
        tmp_path / "1/model.mtl"
    ).read_bytes()


@pytest.mark.parametrize(
    "script,message",
    [
        ([5, 0], "before first"),
        ([2, 1, 0], "unknown visibility node"),
        ([2, 0, 0, 5, 2], "invalid or duplicate"),
        ([2, 0, 0, 5, 0, 5, 0], "duplicate"),
        ([2, 0, 0, 5, 0], "incomplete"),
        ([2, 0, 0, 2, 0, 1, 5, 0, 5, 1], "incomplete"),
    ],
)
def test_invalid_groups(script, message):
    with pytest.raises(ValueError, match=message):
        visibility.export_csv(scene_model(script))


@pytest.mark.parametrize(
    "column,value,message",
    [
        (0, "4", "unknown"),
        (1, "1", "stale"),
        (2, "wrong", "stale"),
        (3, "1", "stale"),
        (4, "1", "stale"),
        (5, "", "0 or 1"),
        (5, "2", "0 or 1"),
        (5, "true", "0 or 1"),
    ],
)
def test_invalid_cells(column, value, message):
    rows = table(repeated())
    rows[1][column] = value
    with pytest.raises(ValueError, match=f"line 2: .*{message}"):
        rebuild(repeated(), rows)


def test_stale_guard_and_completeness():
    header, a, b = table(repeated())
    assert rebuild(repeated(0, 1), [header, a, b]) == repeated(0, 1)
    with pytest.raises(ValueError, match="stale"):
        rebuild(repeated(1, 1), [header, a, b])
    for rows, message in [
        ([a, b], "header"),
        ([header, a, a], "duplicate"),
        ([header, b], "missing"),
        ([header, a[:-1]], "columns"),
    ]:
        with pytest.raises(ValueError, match=message):
            rebuild(repeated(), rows)


def test_preflight_and_animation(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for folder in (a, b):
        folder.mkdir()
        (folder / "MDL0.bin").write_bytes(repeated())
    (b / "visibility.csv").write_text("edited")
    with pytest.raises(ValueError, match="overwrite"):
        visibility.export(tmp_path)
    assert not (a / "visibility.csv").exists()
    assert (b / "visibility.csv").read_text() == "edited"
    (tmp_path / "VIS0.bin").write_bytes(b"V\0AV")
    (tmp_path / "visibility.csv").write_text("edited")
    with pytest.raises(ValueError, match="visibility requires a model"):
        nsb.edited_blocks(tmp_path, "VIS0.bin", False)
