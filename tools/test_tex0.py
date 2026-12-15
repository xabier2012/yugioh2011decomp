"""Synthetic model palettes, including multiple names for one color range."""

import struct

import lz
import nsb
import pytest
import tex0


def dictionary(entries, stride):
    count = len(entries)
    size = 16 + (4 + stride + 16) * count
    table = 12 + count * 4
    return (
        struct.pack("<BBHHH", 0, count, size, 8, table)
        + bytes(table - 8)
        + struct.pack("<HH", stride, 4 + stride * count)
        + b"".join(entries)
        + bytes(16 * count)
    )


COLORS = struct.pack("<8H", 0x8001, 0x7FFF, 32, 1024, 0, 3, 5, 6)


def texture(entries=((0, 0), (0, 0)), colors=COLORS):
    textures = dictionary([bytes(8)], 8)
    palettes = dictionary([struct.pack("<HH", *p) for p in entries], 4)
    start = 60 + len(textures) + len(palettes)
    header = bytearray(60)
    struct.pack_into("<4sI", header, 0, b"TEX0", start + 28 + len(colors))
    struct.pack_into("<HH", header, 12, 2, 60)
    struct.pack_into("<I", header, 20, start)
    struct.pack_into("<HH", header, 28, 1, 60)
    struct.pack_into("<II", header, 36, start + 16, start + 24)
    flags = 0x8000 if any(kind for _, kind in entries) else 0
    struct.pack_into(
        "<HHII", header, 48, len(colors) // 8, flags, 60 + len(textures), start + 28
    )
    return bytes(header) + textures + palettes + bytes(range(28)) + colors


def test_rebuild_edited_model_with_aliases(tmp_path):
    base = nsb.Resource(
        ".lznsbmd", "Sample", struct.pack("<5I", 20, 20, 20, 20, 20), texture()
    )
    source = tmp_path / "model.lznsbmd"
    source.write_bytes(lz.compress(base.encode(), lz.LZ11))
    folder = tmp_path / "split"
    nsb.export(source, folder)
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    tex0.export_palettes(folder)
    table = folder / "palette.csv"
    header, *rows = table.read_text().splitlines()
    assert header == "index,source_rgb555,red,green,blue"
    assert len(rows) == 8
    assert rows[:4] == ["0,1,1,0,0", "1,32767,31,31,31", "2,32,0,1,0", "3,1024,0,0,1"]
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    rows[0] = "0,1,7,18,29"
    table.write_bytes(
        ("\r\n".join([header, *reversed(rows)]) + "\r\n").encode("utf-8-sig")
    )
    # Independent edits in the image region must survive palette conversion.
    data = bytearray(texture())
    data[-17] ^= 1
    binary = folder / "TEX0.bin"
    binary.write_bytes(data)
    edited = nsb.parse(nsb.rebuild(source.read_bytes(), folder))
    assert (
        edited.texture
        == data[:-16] + struct.pack("<H", 0x8000 | 7 | 18 << 5 | 29 << 10) + COLORS[2:]
    )
    assert binary.read_bytes() == data
    data[-16] ^= 1
    binary.write_bytes(data)
    with pytest.raises(ValueError, match="palette.csv.*unknown"):
        nsb.rebuild(source.read_bytes(), folder)
    with pytest.raises(ValueError, match="overwrite"):
        nsb.build(source, folder, table)


@pytest.mark.parametrize(
    "pos",
    [
        0,
        4,
        12,
        14,
        20,
        28,
        30,
        36,
        40,
        48,
        50,
        52,
        53,
        56,
        60,
        61,
        62,
        64,
        66,
        76,
        78,
        104,
        105,
        106,
        108,
        110,
        124,
        126,
    ],
)
def test_bad_header_ranges_or_dictionary(pos):
    data = bytearray(texture())
    data[pos] ^= 1
    with pytest.raises(ValueError):
        tex0.palette_start(data)


@pytest.mark.parametrize("entries", [((2, 0),), ((1, 0),), ((0, 2),), ((2, 1),), ()])
def test_invalid_palette_reference(entries):
    with pytest.raises(ValueError, match="palette"):
        tex0.palette_start(texture(entries))


def test_export_existing_blocks_without_overwriting(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "TEX0.bin").write_bytes(texture(((0, 0), (1, 1))))
    binary = second / "TEX0.bin"
    binary.write_bytes(b"TEX0")
    with pytest.raises(ValueError, match="truncated"):
        tex0.export_palettes(tmp_path)
    assert not (first / "palette.csv").exists()
    binary.write_bytes(texture((), b""))
    tex0.export_palettes(tmp_path)
    assert not (second / "palette.csv").exists()
    table = first / "palette.csv"
    assert tex0.apply_palette((first / "TEX0.bin").read_bytes(), table) == texture(
        ((0, 0), (1, 1))
    )
    with pytest.raises(ValueError, match="no palette"):
        tex0.apply_palette(binary.read_bytes(), table)
    with pytest.raises(ValueError, match="no TEX0 palettes"):
        tex0.export_palettes(second)
    table.write_text("keep")
    with pytest.raises(ValueError, match="overwrite"):
        tex0.export_palettes(tmp_path)
    assert table.read_text() == "keep"


@pytest.mark.parametrize(
    "row",
    [
        "",
        "0,1,1,2,3\n0,1,1,2,3",
        "8,0,0,0,0",
        "0,1,-1,2,3",
        "0,1,3,32,2",
        "0,1,1,2",
        "0,2,1,2,3",
        "0,1,x,2,3",
        '"0,1,2',
    ],
)
def test_reject_bad_table(tmp_path, row):
    table = tmp_path / "palette.csv"
    table.write_text("index,source_rgb555,red,green,blue\n" + row)
    with pytest.raises(ValueError, match="palette.csv"):
        tex0.apply_palette(texture(), table)


def test_animation_cannot_have_a_palette(tmp_path):
    source = tmp_path / "item.lznsbca"
    item = nsb.Resource(".lznsbca", "A", b"J\0AC")
    source.write_bytes(lz.compress(item.encode(), lz.LZ11))
    folder = tmp_path / "edits"
    nsb.export(source, folder)
    (folder / "palette.csv").touch()
    with pytest.raises(ValueError, match="requires a TEX0"):
        nsb.rebuild(source.read_bytes(), folder)
