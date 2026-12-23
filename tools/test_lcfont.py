"""Synthetic LCFont sheets, including unused cells and both LZ variants."""

import lcfont
import lz
import pac_inventory
import pytest
from PIL import Image


@pytest.mark.parametrize("name", sorted(lcfont.FONTS))
def test_scanlines_and_last_cell(name):
    font = lcfont.FONTS[name]
    raw = bytearray(font.length)
    stride = font.row_bytes * font.height
    raw[15 * stride] = 0x80
    raw[16 * stride + font.row_bytes - 1] = 1
    raw[-1] = 0x40
    image = lcfont.sheet(font, bytes(raw))
    width = 8 * font.row_bytes
    assert image.mode == "1"
    assert image.getpixel((15 * width, 0))
    assert image.getpixel((width - 1, font.height))
    last_x = (font.count - 1) % 16 * width + width - 7
    assert image.getpixel((last_x, image.height - 1))
    assert lcfont.glyphs(font, image) == raw
    image.putpixel((0, font.height), 255)
    raw[16 * stride] |= 0x80
    assert lcfont.glyphs(font, image.convert("L")) == raw


@pytest.mark.parametrize(
    "name,mode",
    [
        ("lc_latin08.lzbin", lz.LZ10),
        ("lc10_s.lzbin", lz.LZ11),
        ("lc_kor12.bin", None),
    ],
)
def test_file_round_trip_and_inventory(tmp_path, name, mode):
    folder = tmp_path / "LCFont"
    folder.mkdir()
    original = folder / name
    raw = bytes(lcfont.FONTS[name].length)
    blob = lz.compress(raw, mode) if mode else raw
    original.write_bytes(blob)
    png = tmp_path / "fonts" / (name + ".png")
    lcfont.export(folder, png.parent)
    output = tmp_path / "out" / name
    lcfont.rebuild(original, png, output)
    assert output.read_bytes() == blob
    (row,) = pac_inventory.member_rows(lcfont.ARCHIVE, name, {name: blob})
    assert (row.access, row.options, row.decoded_size) == ("editor", "fonts", len(raw))
    assert pac_inventory.editor("other", name, original.suffix, raw) == ""
    with Image.open(png) as image:
        edited = image.copy()
    edited.putpixel((1, 0), 255)
    edited.save(png)
    lcfont.rebuild(original, png, output)
    data = output.read_bytes()
    if mode:
        assert data[0] == mode
        data = lz.decompress(data)
    assert data == b"\x40" + raw[1:]
    with pytest.raises(ValueError, match="overwrite"):
        lcfont.export(folder, png.parent)
    for path in (original, png):
        with pytest.raises(ValueError, match="separate"):
            lcfont.rebuild(original, png, path)
    assert original.read_bytes() == blob


def test_reject_padding_and_invalid_pixels():
    font = lcfont.FONTS["lc08.lzbin"]
    image = Image.new("1", font.size)
    image.putpixel((13 * 8, image.height - 8), 255)
    with pytest.raises(ValueError, match="unused cells"):
        lcfont.glyphs(font, image)
    with pytest.raises(ValueError, match="sheet"):
        lcfont.glyphs(font, Image.new("1", (1, 1)))
    with pytest.raises(ValueError, match="opaque"):
        lcfont.glyphs(font, image.convert("RGB"))
    with pytest.raises(ValueError, match="pure"):
        lcfont.glyphs(font, Image.new("L", font.size, 127))
    image.info["transparency"] = 0
    with pytest.raises(ValueError, match="opaque"):
        lcfont.glyphs(font, image)


def test_reject_wrong_member_or_length(tmp_path):
    with pytest.raises(ValueError, match="unknown"):
        lcfont.layout("lc_kor14.bin", b"")
    with pytest.raises(ValueError, match="decoded bytes"):
        lcfont.layout("lc_kor10.bin", bytes(66239))
    with pytest.raises(ValueError, match="decoded bytes"):
        pac_inventory.editor("LCFont", "lc08.lzbin", ".lzbin", bytes(56937))
    with pytest.raises(ValueError, match="no LCFont"):
        lcfont.export(tmp_path, tmp_path / "fonts")
    source = tmp_path / "lc_latin08.lzbin"
    source.write_bytes(bytes(2048))
    with pytest.raises(ValueError, match="header"):
        lcfont.decode(source)


def test_locate_all_supported_slots():
    assert lcfont.locate("lc_latin08.lzbin", 0x41) == (65, 8, 32)
    assert lcfont.locate("lc12.lzbin", 0x82A0) == (283, 176, 204)
    ranges = [
        (0x8140, 0x84FC),
        (0x8754, 0x875D),
        (0x889F, 0x9872),
        (0x989F, 0x9FFC),
        (0xE040, 0xEAA4),
    ]
    codes = [
        n
        for low, high in ranges
        for n in range(low, high + 1)
        if 0x40 <= n % 256 <= 0xFC and n % 256 != 0x7F
    ]
    assert len(codes) == 7117
    for i, code in enumerate(codes):
        assert lcfont.locate("lc08.lzbin", code) == (i, i % 16 * 8, i // 16 * 8)


@pytest.mark.parametrize(
    "code", [-1, 0x41, 0x817F, 0x81FD, 0x8540, 0x875E, 0x9873, 0xEAA5]
)
def test_locate_rejects_gaps(code):
    with pytest.raises(ValueError):
        lcfont.locate("lc10.lzbin", code)


@pytest.mark.parametrize("height", [10, 12])
def test_korean_hangul(height):
    name = f"lc_kor{height}.bin"
    codes = [lead * 256 + trail for lead in range(0xB0, 0xC9) for trail in range(0xA1, 0xFF)]
    assert len(codes) == 2350
    for slot, code in enumerate(codes, 959):
        assert lcfont.locate(name, code) == (slot, slot % 16 * 16, slot // 16 * height)
        assert lcfont.locate(name, code, alternate=True)[0] == slot


def test_korean_symbols():
    name = "lc_kor12.bin"
    assert lcfont.locate(name, 0xA1A4) == (279, 112, 204)
    assert len(lcfont.KOREAN_SYMBOLS) == 110
    changed = {}
    for code in lcfont.KOREAN_SYMBOLS:
        default = lcfont.locate(name, code)[0]
        alternate = lcfont.locate(name, code, alternate=True)[0]
        if default != alternate:
            changed[code] = (default, alternate)
    assert changed == {
        **{0xA3B0 + i: (80 + i, 499 + i) for i in range(10)},
        0xA3CC: (108, 520), 0xA3D0: (112, 524),
    }


@pytest.mark.parametrize("height", [10, 12])
def test_korean_wide_slots(height):
    name = f"lc_kor{height}.bin"
    slot = 352
    for lead in (0x81, 0x82, 0x83, 0x84, 0x87):
        for trail in range(0x40, 0xFD):
            code = lead * 256 + trail
            try:
                bytes((lead, trail)).decode("cp932")
            except UnicodeDecodeError:
                with pytest.raises(ValueError, match="Korean"):
                    lcfont.locate(name, code)
                continue
            for alternate in (False, True):
                assert lcfont.locate(name, code, alternate=alternate) == (slot, slot % 16 * 16, slot // 16 * height)
            slot += 1
    assert slot == 959
    assert lcfont.locate(name, 0x817C)[0] == 412
    assert lcfont.locate(name, 0x824F)[0] == 499
    assert lcfont.locate(name, 0xA3B0)[0] == 80


@pytest.mark.parametrize(
    "code", [-1, 0x41, 0x813F, 0x817F, 0x8540, 0x879D, 0xA1A2, 0xA4A1, 0xAFFE, 0xB0A0, 0xB0FF,
             0xB100, 0xC8A0, 0xC8FF, 0xC9A1, 0x1B0A1]
)
def test_korean_rejects_gaps_and_fallbacks(code):
    with pytest.raises(ValueError, match="Korean"):
        lcfont.locate("lc_kor10.bin", code)


def test_locate_unknown_mappings():
    with pytest.raises(ValueError, match="verified"):
        lcfont.locate("lc10_s.lzbin", 0x8140)
    with pytest.raises(ValueError, match="Korean"):
        lcfont.locate("lc12.lzbin", 0x82A0, alternate=True)
    with pytest.raises(ValueError, match="Latin"):
        lcfont.locate("lc_latin10.lzbin", 256)
