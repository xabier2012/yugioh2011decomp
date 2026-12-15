"""Synthetic font.pac sheets, nibble order, padding and source selection."""

import fw_font as fw
import pac_inventory
import pytest
from PIL import Image


@pytest.mark.parametrize("name", sorted(fw.FONTS))
def test_round_trip(tmp_path, name):
    font = fw.FONTS[name]
    raw = bytearray(font.offset(font.count))
    raw[font.offset(16)] = 0xA3
    raw[-1] = 0x5E
    if font.latin:
        raw[35] = 0x87
    source = tmp_path / name
    source.write_bytes(raw)
    folder = tmp_path / "edit"
    fw.export(source, folder)
    png = folder / (name + ".png")
    assert fw.sources(folder) == {name: png.as_posix()}
    output = tmp_path / "rebuilt" / name
    fw.rebuild(png, output)
    assert output.read_bytes() == raw
    with Image.open(png) as image:
        edited = image.copy()
    assert edited.getpixel((0, font.size)) == 51
    assert edited.getpixel((1, font.size)) == 170
    x = ((font.count - 1) % 16 + 1) * font.size - 1
    assert edited.getpixel((x, edited.height - 1)) == 85
    edited.putpixel((1, font.size), 255)
    edited.save(png)
    raw[font.offset(16)] = 0xF3
    if font.latin:
        widths = png.with_suffix(".csv")
        lines = widths.read_text().splitlines()
        assert lines[71:73] == ["0x46,7", "0x47,8"]
        lines[72] = "0x47,15"
        widths.write_text("\n".join([lines[0], *reversed(lines[1:])]))
        raw[35] = 0xF7
        with pytest.raises(ValueError, match="separate"):
            fw.rebuild(png, widths)
    fw.rebuild(png, output)
    assert output.read_bytes() == raw
    (row,) = pac_inventory.member_rows(fw.ARCHIVE, name, {name: bytes(raw)})
    assert (row.access, row.options, row.decoded_size) == ("editor", "fw-fonts", len(raw))
    with pytest.raises(ValueError, match="expected"):
        fw.layout(name, raw[:-1])
    with pytest.raises(ValueError, match="overwrite"):
        fw.export(source, folder)
    with pytest.raises(ValueError, match="separate"):
        fw.rebuild(png, png)


def test_ranges():
    small = fw.FONTS["fw_r0808a.bin"]
    large = fw.FONTS["fw_r1212a.bin"]
    assert fw.locate(large, 0x82A0) == (283, 132, 204)
    assert fw.locate(small, 0x897C)[0] == 690
    assert len(fw.WIDE_CODES) == large.count
    for code, slot in [(0x8140, 0), (0x8180, 63), (0x83D6, 525), (0x8754, 526),
                       (0x875D, 535), (0x889F, 536), (0x9FFC, 4953),
                       (0xE040, 4954), (0xEAA4, 6933)]:
        assert fw.locate(large, code)[0] == slot
    for code in (0x813F, 0x817F, 0x81FD, 0x83D7, 0x875E, 0x889E, 0xA040, 0xEAA5):
        with pytest.raises(ValueError):
            fw.locate(large, code)
    with pytest.raises(ValueError):
        fw.locate(small, 0x897D)
    with pytest.raises(ValueError):
        fw.locate(fw.FONTS["fw_r1212l.bin"], 256)


def test_invalid_pixels():
    font = fw.FONTS["fw_r0808a.bin"]
    image = Image.new("L", font.dimensions)
    with pytest.raises(ValueError, match="opaque"):
        fw.glyphs(font, image.convert("RGBA"))
    with pytest.raises(ValueError, match="sheet"):
        fw.glyphs(font, Image.new("L", (1, 1)))
    image.putpixel((24, image.height - 8), 255)
    with pytest.raises(ValueError, match="unused"):
        fw.glyphs(font, image)
    image.putpixel((24, image.height - 8), 1)
    with pytest.raises(ValueError, match="multiples"):
        fw.glyphs(font, image)


@pytest.mark.parametrize("last", ["0,1", "255,16", "255,-1", "256,0", "-1,1", ""])
def test_invalid_advances(tmp_path, last):
    path = tmp_path / "fw_r0808l.bin.csv"
    path.write_text("code,advance\n" + "".join(f"{i},0\n" for i in range(255)) + last)
    with pytest.raises(ValueError):
        fw.advances(path)


def test_source_pairs(tmp_path):
    latin = tmp_path / "fw_r0808l.bin.png"
    latin.touch()
    with pytest.raises(ValueError, match="CSV"):
        fw.sources(tmp_path)
    latin.with_suffix(".csv").touch()
    latin.rename(tmp_path / "fw_r0808a.bin.png")
    with pytest.raises(ValueError, match="CSV"):
        fw.sources(tmp_path)
    (tmp_path / "unknown.png").touch()
    with pytest.raises(ValueError, match="PNG"):
        fw.sources(tmp_path)
