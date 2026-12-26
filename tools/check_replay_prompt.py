"""Verify the replay-save prompt reached by check_duel_cleanup.py."""

import json
import struct
import zlib

import game_text
import lz
import pac
from check_display_cells import ARGS, expect
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_SP

# End pen, maximum line width and CRC32 of the 8 KiB tile buffer on the original link.
PROMPTS = {
    "j": (193, 8, 0, 0x9837F766),
    "e": (215, 8, 215, 0x1B597570),
    "g": (56, 20, 193, 0xE968B410),
    "f": (78, 20, 239, 0x240D58AE),
    "i": (51, 20, 215, 0x4F0D745E),
    "s": (51, 20, 235, 0xA321FC35),
    "k": (3, 8, 0, 0xD8F49994),
}
TOO_LONG = (214, 8, 214, 0x26BE3E59)
EDITED = (33, 8, 0, 0x1B6EC6E4)


def edited_game(archives):
    """Grow Korean row 1838 and reverse the edit from the repacked PAC."""
    archive = "Data_arc_pac/bin2.pac"
    keys = ("game_indx_k.bin", "game_text_k.bin")

    def read(data):
        members = dict(pac.parse_pac(data))
        return tuple(members[key] for key in keys)

    def write(data, pair):
        replacements = dict(zip(keys, pair))
        return pac.pack_pac([(name, replacements.get(name, raw)) for name, raw in pac.parse_pac(data)])

    data = archives[archive]
    original = read(data)
    lines = game_text.export_lines("k", *original)
    edited = lines.copy()
    edited[1838] = json.dumps({"id": 1838, "text": "\uc800\uc7a5?"})
    changed = write(data, game_text.build_files("game", "k", *original, edited))
    pair = read(changed)
    expect("original offsets", struct.unpack_from("<3I", original[0], 1837 * 4), (20048, 20052, 20056))
    expect("edited offsets", struct.unpack_from("<3I", pair[0], 1837 * 4), (20048, 20052, 20060))
    expect("edited CP949", pair[1][20052:20060], bytes.fromhex("c0 fa c0 e5 3f 00 00 00"))
    restored = write(changed, game_text.build_files("game", "k", *pair, lines))
    expect("restored bin2.pac", restored == data, True)
    return {**archives, archive: changed}


def graphics(mode, suffix, recorded):
    """Return all open attempts and the ten members passed to Display_LoadGraphics."""
    common = ("Sita_BG4", "MojiWaku256x64", "BG_Ue", "Dialog_Cursor", "Alart_cursor",
              "timelimit_ita", "timelimit_number")
    paths = [f"/ReplaySave/{name}.LZ5bg" for name in common]
    suffixes = (suffix, "e") if suffix == "k" else (suffix,)
    paths.extend(f"/ReplaySave/Alart_button_{s}.LZ5bg" for s in suffixes)
    icons = "wf" if mode == 2 else "wl"
    paths.append(f"/Duel2D/{icons}_icons_obj16.LZ5bg")
    if recorded:
        paths.extend(f"/ReplaySave/YesNoButton_OBJ_{s}.LZ5bg" for s in suffixes)
    else:
        paths.append("/ReplaySave/OKButton_OBJ.LZ5bg")
    return paths, [path for path in paths if not path.endswith("_k.LZ5bg")]


def show_prompt(path, length, *, edited=False, remaining=None):
    m, cpu = path.m, path.cpu
    suffix = LANGUAGES[path.language]
    recorded = length != 0
    message = 1838 if recorded else 1837
    index = path.members["bin2"][f"game_indx_{suffix}.bin"]
    start, end = struct.unpack_from("<II", index, 4 * message)
    text = path.members["bin2"][f"game_text_{suffix}.bin"][start:end]
    page, buffer = m.addr["gTextPage"], m.addr["sCardTextBuffer"]
    opens, loads = graphics(m.mode, suffix, recorded)
    drawings, loaded = [], []

    def observe(cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == "Display_LoadGraphics":
            source = path.paths[-1]
            folder, member = source.lstrip("/").lower().split("/")
            data = lz.decompress(path.members[folder][member])
            expect(source, cpu.mem_read(m.word(args[0]), len(data)) == data, True)
            loaded.append(source)
        elif name == "GameText_Get":
            drawings.append((name, args[0]))
        elif name == "TextPage_DrawOutlined":
            expect("prompt bytes", cpu.mem_read(buffer, len(text)), text)
            stack = struct.unpack("<2I", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 8))
            drawings.append((name, *args, *stack))
        else:
            drawings.append((name, *args))

    names = ("GameText_Get", "Display_LoadGraphics", "TextPage_DrawOutlined", "TextPage_FillTilemap")
    hooks = [path.hook(name, observe) for name in names]
    # Use the CPU copy path and back both sub-engine VRAM windows.
    m.store(m.addr["gGxDmaChannel"], -1)
    resumed = remaining is not None
    if not resumed:
        cpu.mem_map(0x06200000, 0x20000)
        cpu.mem_map(0x06600000, 0x20000)
        remaining = 10800 if m.phase == 0 else 0
    for tick in range(17):
        expect("fade result", m.call_entry(m.word(m.game), limit=3000000), 0)
        stage = (2, 0) if tick == 16 else (1, tick + 1)
        expect("prompt stage", (m.word(m.config + 0x64), m.word(m.config + 0x68)), stage)
        expect("replay available", m.word(m.config + 0x6C), int(recorded))
        for display in (0x04000000, 0x04001000):
            expect("blend targets", m.word(display + 0x50) & 0xFFFF, 0xBF if tick == 16 else 0xFF)
            expect("blend level", m.word(display + 0x54), 16 - tick)
    # Later messages reuse the same drawing functions with different text.
    for hook in hooks:
        cpu.hook_del(hook)
    expect("replay length", m.word(m.word(m.game + 0x1C74)), length)
    expect("timer", m.word(m.game + 0x1C68), remaining)
    expect("timed prompt", m.word(m.game + 0x1C6C), 1 << 16 if recorded and m.phase == 0 else 0)
    expect("live allocations", m.word(m.overlay + 0x28), 2)
    expect("graphics", loaded, loads)
    expect("drawing", drawings, [
        ("GameText_Get", message),
        ("TextPage_DrawOutlined", page, buffer, 0x06010020, 3, 8, 10),
        ("TextPage_FillTilemap", page, 0x06001A02, 1, 2),
    ])
    files = ["/LCFont/LC08.LZbin", *opens, f"bin2/GAME_Indx_{suffix}.bin", f"bin2/GAME_Text_{suffix}.bin"]
    if suffix == "k":
        fonts = ["lcfont/LC_KOR10.bin"] * (3 if edited else 0)
    else:
        font = "font/fw_r1010a.bin" if suffix == "j" else "font/fw_r1010l.bin"
        count = (18, 18, 20, 21, 18, 20)[path.language] if recorded else 19
        if resumed:
            # One Latin sheet read remains on the second English prompt.
            count = 1
        fonts = [font] * count
    expect("prompt files", path.paths, files + fonts)

    levels = (0, 2, 4, 6, 8, 10, 12, 14, 16, 17, 19, 21, 23, 25, 27, 31)
    expect("grayscale", cpu.mem_read(0x05000040, 32), struct.pack("<16H", *(v * 0x421 for v in levels)))
    for row in range(8):
        tile = 0x2001 + 30 * row
        expect("tile row", cpu.mem_read(0x06001A02 + row * 64, 60), struct.pack("<30H", *range(tile, tile + 30)))
    pen = [m.word(page + offset) for offset in (0x0C, 0x10, 0x24)]
    pixels = cpu.mem_read(0x06010020, 8192)
    expected = EDITED if edited else PROMPTS[suffix] if recorded else TOO_LONG
    expect("prompt layout", (*pen, zlib.crc32(pixels)), expected)
