"""Synthetic MDL0 material references and TEX0 image streams."""

import struct

import lz
import nsb
import pytest
import tex0
import teximage
from PIL import Image


def dictionary(entries, stride):
    count = len(entries)
    size = 16 + (4 + stride + 16) * count
    table = 12 + count * 4
    return (
        struct.pack("<BBHHH", 0, count, size, 8, table)
        + bytes(table - 8)
        + struct.pack("<HH", stride, 4 + stride * count)
        + b"".join(entries.values())
        + b"".join(name.ljust(16, b"\0") for name in entries)
    )


def model(name=b"Tile", palette=b"Red", index=0):
    # The material section has two dictionaries, one shared list of users.
    ref = struct.pack("<HBB", 88, 1, 0)
    data = struct.pack("<HH4B", 8, 48, 0, 1, 0, 0)
    data += dictionary({name: ref}, 4) + dictionary({palette: ref}, 4)
    data += bytes([index, 0, 0, 0])
    size = 20 + len(data)
    return struct.pack("<5I", size, 20, 20, size, size) + data


def record(mode, offset=0):
    flags = (mode << 26) | offset
    if mode in (2, 3, 4):
        flags |= 1 << 29
    return struct.pack("<II", flags, 0x80004008)


def block(mode=2, alias=b"Red", offset=0):
    # Keep one compressed record before the edited texture in dictionary order.
    textures = dictionary({b"Other": record(5), b"Tile": record(mode, offset)}, 8)
    palettes = dictionary({b"Unused": bytes(4), alias: struct.pack("<HH", 2, 0)}, 4)
    data = bytes([0xE4] + [0] * (8 * teximage.BITS[mode] - 1))
    if mode in (1, 4, 6):
        data = bytes([1 if mode == 4 else 0xE1]) + data[1:]
    colors = bytes(16) + struct.pack("<HH", 0, 31) + bytes(60)
    start = 60 + len(textures) + len(palettes)
    header = bytearray(60)
    end = start + len(data)
    struct.pack_into("<4sI", header, 0, b"TEX0", end + 24 + len(colors))
    struct.pack_into("<HH", header, 12, len(data) // 8, 60)
    struct.pack_into("<I", header, 20, start)
    struct.pack_into("<HH", header, 28, 2, 60)
    struct.pack_into("<II", header, 36, end, end + 16)
    struct.pack_into(
        "<HHII", header, 48, len(colors) // 8, 0, 60 + len(textures), end + 24
    )
    return bytes(header) + textures + palettes + data + bytes(range(24)) + colors


@pytest.mark.parametrize(
    "mode,first,changed",
    [
        (1, [225, 0], bytes([225, 1])),
        (2, [0, 1, 2, 3], bytes([0xE0])),
        (3, [4, 14], bytes([0x14])),
        (4, [1, 0], bytes([1, 1])),
        (6, [225, 0], bytes([225, 1])),
    ],
)
def test_export_and_pack_indices(tmp_path, mode, first, changed):
    data = block(mode)
    resource = nsb.Resource(".lznsbmd", "Test", model(), data)
    source = tmp_path / "model.lznsbmd"
    source.write_bytes(lz.compress(resource.encode(), lz.LZ11))
    folder = tmp_path / "edits"
    nsb.export(source, folder)
    tex0.export_palettes(folder)
    teximage.export(folder)
    table = folder / "textures.csv"
    assert f"texture_001.png,Tile,{mode},8,8,Red,8," in table.read_text()
    assert ",material," in table.read_text()
    assert not (folder / "texture_000.png").exists()
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        teximage.export(folder)
    path = folder / "texture_001.png"
    with Image.open(path) as png:
        assert png.mode == "P" and png.size == (8, 8)
        assert list(png.tobytes()[: len(first)]) == first
        assert png.getpalette()[3:6] == [255, 0, 0]
        if mode in (1, 6):
            assert png.convert("RGBA").getpixel((0, 0)) == (
                255,
                0,
                0,
                255 if mode == 1 else 28 * 255 // 31,
            )
        else:
            assert png.info["transparency"] == 0
        image = png.copy()
    image.putpixel((1, 0), 0 if mode == 2 else 1)
    image.save(path, bits=8)
    want = bytearray(data)
    start = struct.unpack_from("<I", data, 20)[0]
    want[start : start + len(changed)] = changed
    assert nsb.parse(nsb.rebuild(source.read_bytes(), folder)).texture == want
    want[start] ^= 1
    (folder / "TEX0.bin").write_bytes(want)
    with pytest.raises(ValueError, match="stale"):
        nsb.rebuild(source.read_bytes(), folder)


def test_combined_edits_use_current_palette(tmp_path):
    data = block(4)
    (tmp_path / "TEX0.bin").write_bytes(data)
    (tmp_path / "MDL0.bin").write_bytes(model())
    tex0.export_palettes(tmp_path)
    palette = tmp_path / "palette.csv"
    palette.write_text(
        palette.read_text().replace("\n9,31,31,0,0\n", "\n9,31,0,31,0\n")
    )
    teximage.export(tmp_path)
    path = tmp_path / "texture_001.png"
    with Image.open(path) as image:
        assert image.convert("RGB").getpixel((0, 0)) == (0, 255, 0)
        edited = image.copy()
    edited.putpixel((1, 0), 2)
    edited.save(path)
    updated = tex0.apply_palette(data, palette)
    want = bytearray(updated)
    want[struct.unpack_from("<I", data, 20)[0] + 1] = 2
    assert teximage.apply(updated, model(), tmp_path) == want
    assert updated != data
    path.unlink()
    with pytest.raises(ValueError, match="missing"):
        teximage.apply(updated, model(), tmp_path)


def test_fallback_binding_and_bad_references():
    (item,) = teximage.indexed(block(alias=b"Tile_pl"), model(name=b"Other"))
    assert item.binding == "name" and item.first == 8
    with pytest.raises(ValueError, match="unknown palette"):
        teximage.indexed(block(), model(palette=b"Missing"))
    with pytest.raises(ValueError, match="material index"):
        teximage.indexed(block(), model(index=1))
    with pytest.raises(ValueError, match="gap or overlap"):
        teximage.layout(block(offset=1))


@pytest.mark.parametrize("pos", [0, 12, 61, 62, 66, 80, 84, 88, 92, 96])
def test_bad_stream_or_dictionary(pos):
    data = bytearray(block())
    data[pos] ^= 1
    with pytest.raises(ValueError):
        teximage.layout(bytes(data))


@pytest.mark.parametrize("mode,value", [(4, 32), (2, 4), (3, 16)])
def test_bad_png(mode, value):
    (item,) = teximage.indexed(block(mode), model())
    with pytest.raises(ValueError, match="index"):
        item.encode(Image.new("P", (8, 8), value))
    with pytest.raises(ValueError, match="indexed PNG"):
        item.encode(Image.new("RGB", (8, 8)))
    with pytest.raises(ValueError, match="indexed PNG"):
        item.encode(Image.new("P", (16, 8)))


def test_preflight_guards(tmp_path):
    for folder in (tmp_path / "first", tmp_path / "second"):
        folder.mkdir()
        (folder / "MDL0.bin").write_bytes(model())
        (folder / "TEX0.bin").write_bytes(block())
    path = folder / "texture_001.png"
    path.write_bytes(b"keep")
    with pytest.raises(ValueError, match="overwrite"):
        teximage.export(tmp_path)
    assert path.read_bytes() == b"keep"
    assert not list(tmp_path.rglob("textures.csv"))
    with pytest.raises(ValueError, match="manifest"):
        teximage.apply(block(), model(), folder)
    assert not teximage.indexed(block(7), model())


def mixed_model(tmp_path, mode=2):
    data = bytearray(block(mode).replace(b"Unused\0\0", b"Other_pl"))
    pixels, table = struct.unpack_from("<II", data, 36)
    data[pixels:table] = b"\xe4\0\0\0" * 3 + b"\x55" * 4
    struct.pack_into("<4H", data, table, 0, 0x4000, 0xC000, 0x8003)
    struct.pack_into("<HH", data, table + 8, 31, 31 << 5)
    source = tmp_path / "model.lznsbmd"
    resource = nsb.Resource(".lznsbmd", "Mixed", model(), bytes(data))
    source.write_bytes(lz.compress(resource.encode(), lz.LZ11))
    folder = tmp_path / "split"
    nsb.export(source, folder)
    teximage.export(folder, kind="blocks")
    return source, folder, data, pixels, table


def test_block_planes_and_palette_preview(tmp_path):
    source, folder, data, pixels, table = mixed_model(tmp_path)
    teximage.export(folder)
    tex0.export_palettes(folder)
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    assert (
        "block_000.png,Other,5,8,8,Other_pl,0,8,name,"
        in (folder / "blocks.csv").read_text()
    )
    csv_path = folder / "block_000.csv"
    assert csv_path.read_text() == "x,y,mode,base\n0,0,0,0\n1,0,1,0\n0,1,3,0\n1,1,2,6\n"
    png = folder / "block_000.png"
    with Image.open(png) as picture:
        assert picture.mode == "P"
        assert picture.tobytes()[:8] == bytes(range(4)) * 2
        image = picture.copy()
    image.putpixel((5, 0), 0)
    image.save(png, bits=8)
    csv_path.write_text(
        csv_path.read_text().replace("0,1,3,0", "0,1,2,0"), encoding="utf-8-sig"
    )
    palette = folder / "palette.csv"
    palette.write_text(
        palette.read_text().replace("\n0,31,31,0,0\n", "\n0,31,0,0,31\n")
    )
    path = folder / "texture_001.png"
    with Image.open(path) as picture:
        other = picture.copy()
    other.putpixel((0, 0), 3)
    other.save(path, bits=8)
    data[pixels + 4] = 0xE0
    data[pixels - 16] = 0xE7
    struct.pack_into("<H", data, table + 4, 0x8000)
    struct.pack_into("<H", data, table + 8, 31 << 10)
    assert nsb.parse(nsb.rebuild(source.read_bytes(), folder)).texture == data
    preview = tmp_path / "out" / "color.png"
    teximage.preview_blocks(folder, 0, preview)
    with Image.open(preview) as rgba:
        assert rgba.mode == "RGBA"
        assert rgba.getpixel((5, 0)) == (0, 0, 255, 255)
        assert rgba.getpixel((3, 0)) == (0, 0, 0, 0)
        assert rgba.getpixel((3, 4)) == (0, 0, 0, 255)
    with pytest.raises(FileExistsError):
        teximage.preview_blocks(folder, 0, preview)
    with pytest.raises(ValueError, match="slot"):
        teximage.preview_blocks(folder, 1, tmp_path / "bad.png")


@pytest.mark.parametrize("index", [2, 3, 4])
def test_last_pair_checks_edited_indices(tmp_path, index):
    source, folder, _, _, _ = mixed_model(tmp_path)
    png = folder / "block_000.png"
    with Image.open(png) as image:
        edited = image.copy()
    edited.putpalette(bytes(768))
    edited.putpixel((7, 7), index)
    edited.save(png, bits=8)
    with pytest.raises(ValueError, match="exceeds|0 to 3"):
        nsb.rebuild(source.read_bytes(), folder)
    if index < 4:
        # The same pixel is valid after moving the block to a full four-color range.
        table = folder / "block_000.csv"
        table.write_text(table.read_text().replace("1,1,2,6", "1,1,2,4"))
        assert nsb.rebuild(source.read_bytes(), folder) != source.read_bytes()


@pytest.mark.parametrize("part", ["blocks.csv", "block_000.png", "block_000.csv"])
def test_block_files_are_one_set(tmp_path, part):
    source, folder, _, _, _ = mixed_model(tmp_path)
    (folder / part).unlink()
    with pytest.raises(ValueError, match="missing"):
        nsb.rebuild(source.read_bytes(), folder)
    with pytest.raises(ValueError, match="overwrite"):
        teximage.export(folder, kind="blocks")


@pytest.mark.parametrize("descriptors", [True, False])
def test_block_manifest_checks_both_planes(tmp_path, descriptors):
    source, folder, data, pixels, table = mixed_model(tmp_path)
    data[table if descriptors else pixels] ^= 1
    (folder / "TEX0.bin").write_bytes(data)
    with pytest.raises(ValueError, match="stale"):
        nsb.rebuild(source.read_bytes(), folder)


def test_nttx_still_requires_full_mode_two_palette():
    import nttx
    import txblocks

    packed = bytes(4) + struct.pack("<H", 0x8003)
    model_info = txblocks.ModelTexture((4, 4), 8)
    assert list(txblocks.descriptors(packed, model_info)) == [(2, 6)]
    with pytest.raises(ValueError, match="exceeds"):
        list(txblocks.descriptors(packed, nttx.Texture(5, (4, 4), 0, 8)))


def test_all_direct_words_round_trip(tmp_path):
    data = struct.pack("<65536H", *range(65536))
    item = teximage.Direct(
        teximage.Texture(0, b"All", 7, (256, 256), 0, len(data), False)
    )
    image = item.image(data, 0)
    assert image.getpixel((31, 0)) == (255, 0, 0, 0)
    assert image.getpixel((224, 3)) == (0, 255, 0, 0)
    assert image.getpixel((0, 124)) == (0, 0, 255, 0)
    assert image.getpixel((0, 128)) == (0, 0, 0, 255)
    assert image.getpixel((255, 255)) == (255, 255, 255, 255)
    assert item.encode(image) == data
    path = tmp_path / "all.png"
    image.save(path)
    with Image.open(path) as png:
        assert item.encode(png) == data


def test_direct_and_compressed_edits_do_not_overlap(tmp_path):
    source, folder, data, blocks, _ = mixed_model(tmp_path, 7)
    teximage.export(folder, kind="direct")
    assert nsb.rebuild(source.read_bytes(), folder) == source.read_bytes()
    table = folder / "direct.csv"
    assert "direct_001.png,Tile,7,8,8,,,,," in table.read_text()
    path = folder / "direct_001.png"
    with Image.open(path) as png:
        assert png.mode == "RGBA"
        assert png.getpixel((0, 0)) == (32, 57, 0, 0)
        edited = png.copy()
    edited.putpixel((0, 0), (255, 0, 0, 0))
    edited.putpixel((7, 7), (0, 128, 255, 255))
    edited.save(path)
    other = folder / "block_000.png"
    with Image.open(other) as png:
        indices = png.copy()
    indices.putpixel((0, 0), 3)
    indices.save(other, bits=8)
    data[blocks] |= 3
    struct.pack_into("<H", data, blocks - 128, 0x001F)
    struct.pack_into("<H", data, blocks - 2, 0xFE00)
    assert nsb.parse(nsb.rebuild(source.read_bytes(), folder)).texture == data
    with pytest.raises(ValueError, match="overwrite"):
        nsb.build(source, folder, path)
    assert (folder / "TEX0.bin").read_bytes() != data


@pytest.mark.parametrize("filename", ["direct.csv", "direct_001.png"])
def test_direct_files_must_stay_together(tmp_path, filename):
    source, folder, *_ = mixed_model(tmp_path, 7)
    teximage.export(folder, kind="direct")
    (folder / filename).unlink()
    with pytest.raises(ValueError, match="missing"):
        nsb.rebuild(source.read_bytes(), folder)
    with pytest.raises(ValueError, match="overwrite"):
        teximage.export(folder, kind="direct")


def test_direct_stale_pixels(tmp_path):
    source, folder, data, pos, _ = mixed_model(tmp_path, 7)
    teximage.export(folder, kind="direct")
    data[pos - 1] ^= 128
    (folder / "TEX0.bin").write_bytes(data)
    with pytest.raises(ValueError, match="stale"):
        nsb.rebuild(source.read_bytes(), folder)


@pytest.mark.parametrize(
    "mode,size,alpha",
    [
        ("RGB", (8, 8), 255),
        ("P", (8, 8), 255),
        ("RGBA", (8, 4), 255),
        ("RGBA", (8, 8), 1),
        ("RGBA", (8, 8), 128),
        ("RGBA", (8, 8), 254),
    ],
)
def test_bad_direct_png(tmp_path, mode, size, alpha):
    source, folder, *_ = mixed_model(tmp_path, 7)
    teximage.export(folder, kind="direct")
    image = Image.new(mode, size)
    if mode == "RGBA":
        image.putpixel((0, 0), (1, 2, 3, alpha))
    image.save(folder / "direct_001.png")
    with pytest.raises(ValueError, match="direct_001.png.*(RGBA|alpha)"):
        nsb.rebuild(source.read_bytes(), folder)


def test_reject_animated_direct_texture(tmp_path):
    source, folder, *_ = mixed_model(tmp_path, 7)
    teximage.export(folder, kind="direct")
    first = Image.new("RGBA", (8, 8), "red")
    second = Image.new("RGBA", (8, 8), "blue")
    first.save(folder / "direct_001.png", save_all=True, append_images=[second])
    with pytest.raises(ValueError, match="single RGBA"):
        nsb.rebuild(source.read_bytes(), folder)
