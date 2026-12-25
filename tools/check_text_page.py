"""Check the linked text page helpers. Run tools/check_text_page.py build/eur build/eur/shift."""

import argparse
import struct
from pathlib import Path

from check_display_cells import SCRATCH, Machine, expect

PAGE = SCRATCH
TILES = SCRATCH + 0x100
OUTPUT = SCRATCH + 0x400
CANARY = b"\xA5" * 4


def check_palette(m):
    # Each pair tests both exact endpoints and the fourteen rounded steps.
    pairs = [(0xFFFF, 0), (0x1234, 0xF234), (0x7C1F, 0x03E0)]
    pairs.extend((i | (31 - i) << 5, (31 - i) << 10 | i << 5) for i in range(32))
    for foreground, background in pairs:
        m.cpu.mem_write(OUTPUT - 4, CANARY * 10)
        m.call("TextPage_BuildPalette", OUTPUT, foreground, background)
        colors = [background]
        for i in range(1, 15):
            rgb = 0
            for shift in (0, 5, 10):
                a, b = (color >> shift & 31 for color in (background, foreground))
                rgb |= (a + ((b - a) * i + 8) // 16) << shift
            colors.append(rgb)
        colors.append(foreground)
        expect("palette", m.cpu.mem_read(OUTPUT - 4, 40), CANARY + struct.pack("<16H", *colors) + CANARY)


def check_state(m):
    cpu = m.cpu
    state = m.addr["gTextState"]
    default = m.addr["gTextPage"]
    expect("single byte location", m.addr["gTextSingleByte"], state + 8)
    cpu.mem_write(state, CANARY * 11)
    cpu.mem_write(default, CANARY * 22)
    cpu.mem_write(PAGE - 4, CANARY * 24)
    m.call("TextPage_Init", PAGE, 0x10013, 0xABCD000E)
    page = bytearray(0x58)
    struct.pack_into("<III", page, 0, 19, 0, 14)
    page[0x28] = 0xFF
    page[0x40] = 15
    expect("fresh page", cpu.mem_read(PAGE - 4, 0x60), CANARY + page + CANARY)

    words = bytearray(CANARY * 11)
    for lang in (*range(8), 0xFFFFFFFF):
        m.call("Font_SetLanguage", lang)
        struct.pack_into("<I", words, 0x24, lang)
        words[8:12] = struct.pack("<I", lang not in (0, 6))
        expect("language and encoding", cpu.mem_read(state, 44), words)
    for local in (False, True):
        colors = (0x1234FEDC, 0x43218000) if local else (0x20005, 0x30004)
        if local:
            m.call("TextPage_SetPageColors", PAGE, *colors)
            struct.pack_into("<HH", page, 0x40, 0xFEDC, 0x8000)
        else:
            m.call("TextPage_SetColors", *colors)
        for offset, value in zip((0x18, 0x28), colors):
            struct.pack_into("<I", words, offset, value)
        expect("full color words", cpu.mem_read(state, 44), words)
        expect("default page", cpu.mem_read(default, 0x58), CANARY * 16 + struct.pack("<HH", 5, 4) + CANARY * 5)
        expect("default color", m.call("TextPage_GetColor"), 5)
        expect("local colors", cpu.mem_read(PAGE, 0x58), page)

    m.call("TextPage_SetWrapWidth", PAGE, 0x10004)
    m.call("TextPage_SetAdvances", PAGE, 0x108, 0x20C)
    m.call("TextPage_SetMargins", PAGE, 0x10002, 0x40001)
    struct.pack_into("<I", page, 4, 0x10004)
    struct.pack_into("<II", page, 0x18, 8, 12)
    struct.pack_into("<HH", page, 0x3A, 2, 1)
    for advance in (0, 0x10F, -1):
        m.call("TextPage_SetSpaceAdvance", PAGE, advance & 0xFFFFFFFF)
        if advance >= 0:
            struct.pack_into("<I", page, 0x20, advance & 0xFF)
        struct.pack_into("<H", page, 0x36, int(advance >= 0))
        expect("page metrics", cpu.mem_read(PAGE - 4, 0x60), CANARY + page + CANARY)

    cpu.mem_write(PAGE + 12, struct.pack("<II", 73, 94))
    m.call("TextPage_GetPen", PAGE, OUTPUT, OUTPUT + 4)
    expect("pen", struct.unpack("<II", cpu.mem_read(OUTPUT, 8)), (73, 94))
    m.call("TextPage_GetPen", PAGE, PAGE + 16, OUTPUT)
    expect("pen store before second read", cpu.mem_read(OUTPUT, 4), struct.pack("<I", 73))
    cpu.mem_write(OUTPUT, b"\x00\x80a")
    for full in (0, 1, 0x8001):
        cpu.mem_write(PAGE + 0x32, struct.pack("<H", full))
        for ptr in (0, OUTPUT, OUTPUT + 1, OUTPUT + 2):
            cpu.mem_write(PAGE + 0x44, struct.pack("<I", ptr))
            expect("next", m.call("TextPage_GetNext", PAGE), ptr)
            expect("end", m.call("TextPage_IsAtEnd", PAGE), int(ptr in (0, OUTPUT)))
            expect("full", m.call("TextPage_IsFull", PAGE), full)


def check_tilemap(m):
    for width, height in ((0, 2), (19, 0), (1, 1), (19, 3), (32, 4)):
        m.call("TextPage_Init", PAGE, width, height)
        m.cpu.mem_write(TILES - 4, CANARY * 66)
        m.call("TextPage_FillTilemap", PAGE, TILES, 0xBFF, 5)
        entries = [0xA5A5] * 128
        for y in range(height):
            for x in range(width):
                entries[y * 32 + x] = 0x5000 | (0xBFF + y * width + x)
        expect("map", m.cpu.mem_read(TILES - 4, 264), CANARY + struct.pack("<128H", *entries) + CANARY)
        # Recolor a rectangle with its own width and height, preserving both flip bits.
        m.call("TextPage_SetTilemapPalette", PAGE, TILES, 6, 2, 9)
        for i in range(128):
            if i // 32 < 2 and i % 32 < 6:
                entries[i] = 0x9000 | (entries[i] & 0xFFF)
        expect("recolored map", m.cpu.mem_read(TILES - 4, 264), CANARY + struct.pack("<128H", *entries) + CANARY)


def check_text_page(root):
    m = Machine(root, duel=False, hooks=[])
    check_palette(m)
    check_state(m)
    check_tilemap(m)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for link in parser.parse_args().links:
        check_text_page(link)
        print(f"{link} text pages OK: 35 palettes, page state, pen, end and full flags, 5 tilemaps")
