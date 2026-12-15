"""Synthetic VIS0 streams with unaligned rows and static visibility overrides."""

import csv
import struct
import sys
from io import StringIO

import lz
import mesh
import nsb
import pytest
import vis0
from test_mesh import texture_block
from test_nodes import EMPTY
from test_scene import assemble
from test_visibility import repeated


def animation(frames=3, nodes=3, bits=0xFFFFFE75):
    size = 4 * ((frames * nodes + 31) // 32)
    return struct.pack("<4sHHI", b"V\0AV", frames, nodes, 12 + size) + bits.to_bytes(
        size, "little"
    )


def rows(data):
    return list(csv.reader(StringIO(vis0.export_csv(data))))


def rebuild(data, table):
    stream = StringIO()
    csv.writer(stream).writerows(table)
    stream.seek(0)
    return vis0.build(data, stream)


def test_packed_rows_and_padding():
    data = animation()
    header, a, b, c = rows(data)
    assert header == ["frame", "source", "node_0", "node_1", "node_2"]
    assert a == ["0", "0x5", "1", "0", "1"]
    assert b == ["1", "0x6", "0", "1", "1"]
    assert c == ["2", "0x1", "1", "0", "0"]
    assert rebuild(data, [header, b, c, a]) == data
    c[-1] = "1"
    assert rebuild(data, [header, c, b, a]) == animation(bits=0xFFFFFF75)


@pytest.mark.parametrize("nodes", [1, 7, 8, 18, 31, 32, 33, 255])
def test_cross_word_boundaries(nodes):
    data = animation(35, nodes, 0)
    table = rows(data)
    expected = 0
    for bit in (0, 7, 8, 31, 32, nodes * 35 - 1):
        frame, node = divmod(bit, nodes)
        table[frame + 1][node + 2] = "1"
        expected |= 1 << bit
    changed = rebuild(data, table)
    assert changed == animation(35, nodes, expected)
    assert [r[2:] for r in rows(changed)[1:]] == [r[2:] for r in table[1:]]
    assert vis0.frame(changed, 34).values[-1] == 1
    assert rebuild(changed, rows(changed)) == changed


@pytest.mark.parametrize("index", [-1, 3])
def test_frame_out_of_range(index):
    with pytest.raises(ValueError, match="0..2"):
        vis0.frame(animation(), index)


@pytest.mark.parametrize(
    "data",
    [
        b"V\0AV",
        b"J" + animation()[1:],
        animation(0, 1, 0),
        animation(1, 0, 0),
        animation(1, 256, 0),
        animation()[:-1],
        animation() + bytes(4),
        animation()[:8] + struct.pack("<I", 20) + bytes(8),
    ],
)
def test_invalid_payload(data):
    with pytest.raises(ValueError, match="VIS0"):
        vis0.export_csv(data)


def test_table_guards():
    data = animation()
    h, a, b, c = rows(data)
    for table, message in [
        ([a, b, c], "header"),
        ([h, a, b], "missing"),
        ([h, a, b, a], "duplicate"),
        ([h, a, b, c[:-1]], "columns"),
        ([h, a, b, ["3", *c[1:]]], "unknown"),
        ([h, a, b, [*c[:-1], "2"]], "node_2"),
        ([h, a, b, [*c[:-1], ""]], "node_2"),
    ]:
        with pytest.raises(ValueError, match=message):
            rebuild(data, table)
    with pytest.raises(ValueError, match="stale"):
        rebuild(animation(bits=0xFFFFFE74), [h, a, b, c])
    assert rebuild(animation(bits=0x75), [h, a, b, c]) == animation(bits=0x75)


def test_cli_and_compressed_member(tmp_path, monkeypatch):
    folder = tmp_path / "anim"
    original = nsb.Resource(".lznsbva", "Test", animation(2, 1, 1))
    template = lz.compress(original.encode(), lz.LZ11)
    source = tmp_path / "test.lznsbva"
    source.write_bytes(template)
    nsb.export(source, folder)
    monkeypatch.setattr(sys, "argv", ["nsb.py", "visibility-frames", str(folder)])
    nsb.main()
    assert nsb.rebuild(template, folder) == template
    model = tmp_path / "model"
    model.mkdir()
    (model / "MDL0.bin").write_bytes(assemble([EMPTY], [6, 0, 0, 0, 2, 0, 0]))
    (model / "TEX0.bin").write_bytes(texture_block())

    def preview(name, *args):
        dest = tmp_path / name
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "nsb.py",
                "preview-textured",
                str(model),
                str(dest),
                "--apply-scene",
                *args,
            ],
        )
        nsb.main()
        return (dest / "model.obj").read_text()

    opts = ["--visibility-animation", str(folder)]
    assert "o shape_" not in preview("static", "--visible-only")
    assert "o shape_" in preview("first", *opts)
    assert "o shape_" not in preview("last", *opts, "--frame", "1")
    h, a, b = rows(original.payload)
    b[2] = "1"
    with (folder / vis0.TABLE).open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows([h, b, a])
    assert nsb.parse(nsb.rebuild(template, folder)).payload == animation(2, 1, 3)
    text = preview("edited", *opts, "--frame", "1", "--visible-only")
    assert "o shape_" in text and "Visibility frame 1" in text
    assert (folder / "VIS0.bin").read_bytes() == original.payload
    with pytest.raises(SystemExit):
        preview("missing", "--frame", "0")
    assert not (tmp_path / "missing").exists()


def test_override_repeated_node_and_check_node_count():
    data = repeated()
    frame = vis0.frame(animation(1, 1, 1), 0)
    assert mesh.wavefront(data, visibility_frame=frame).count("o shape_") == 2
    with pytest.raises(ValueError, match="node counts differ"):
        mesh.wavefront(data, visibility_frame=vis0.frame(animation(), 0))


def test_preflight_and_wrong_resource(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for folder in (a, b):
        folder.mkdir()
        (folder / "VIS0.bin").write_bytes(animation())
    (b / vis0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="overwrite"):
        vis0.export(tmp_path)
    assert not (a / vis0.TABLE).exists()
    assert (b / vis0.TABLE).read_text() == "edited"
    (tmp_path / "MDL0.bin").write_bytes(repeated())
    (tmp_path / vis0.TABLE).write_text("edited")
    with pytest.raises(ValueError, match="require a VIS0 animation"):
        nsb.edited_blocks(tmp_path, "MDL0.bin", False)
