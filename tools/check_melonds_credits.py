"""Run the story ending and Continue into dae05 on a private Windows melonDS 1.1 desktop.

Use tools/check_melonds_credits.py path/to/melonDS.exe build/eur build/eur/shift-ov031.
Add --map-changes to start at std04 and run the original and edited maps.
All emulator files, including the English save, are temporary.
"""

import argparse
import shutil
import struct
import tempfile
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

import lz
import pac
from check_display_cells import expect
from check_melonds_exchange import NOTICE, STEPS, STORY, press
from check_melonds_title import (
    FIRMWARE,
    HEIGHT,
    WIDTH,
    opaque_background,
    rgb5,
    run_window,
)
from check_rpg_paths import SCRIPT_DATA, STACK, Replay
from check_story_maps import edit_maps
from check_story_save import (
    DIR_SIZE,
    DIRECTORIES,
    LOCK,
    PROFILE_SIZE,
    PROFILES,
    STORIES,
    STORY_SIZE,
    StorySave,
)
from check_story_writes import KEY, VALUE, edit_script
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP

# The two std03 visits use the same camera. The two pit visits use
# different angles. Only the rider is stationary in the opening view.
VIEWS = (
    ("std04", 0xB83DA817, "bg16", "bg16"),
    ("dae05", 0x91DA9FE0, "bg00", "bg72"),
    ("sta01", 0x38F1BD6D, "bg38", "bg16"),
    ("std03", 0xF2B876A9, "bg16", "bg38"),
    ("pit01", 0x3612ACCD, "bg72", "bg00"),
    ("std03", 0xF2B876A9, "bg16", "bg38"),
    ("pit01", 0xB2A47659, "bg72", "bg00"),
)


def check_rider(link):
    """Replay the arguments of the call at std04 +0x9320 up to model lookup."""
    story = Replay(link)
    cpu, addr = story.cpu, story.addr
    cpu.mem_write(SCRIPT_DATA + 0x35E0, b"data/Dw01_npc01.nsbmd\0")
    cpu.mem_write(SCRIPT_DATA + 4, struct.pack("<8I", 4, 0x35E0, 0, 0, 0, 0, 3, 1))
    cpu.mem_write(addr["data_ov031_02198304"] + 0x28, struct.pack("<I", SCRIPT_DATA))
    for model, stem in enumerate((None, "DwA", "DwA2")):
        cpu.mem_write(addr["gSaveProfile"] + 0x2E, bytes([model]))
        cpu.reg_write(UC_ARM_REG_R0, 0x303)
        cpu.reg_write(UC_ARM_REG_R1, SCRIPT_DATA + 4)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        story.run(addr["func_ov031_02165678"], addr["func_ov028_02151b98"])
        path = cpu.reg_read(UC_ARM_REG_R0)
        if stem is None:
            expect("empty model", path, 0)
        else:
            name = f"Data_arc_pac2/race/{stem}.nsbmd\0".encode("ascii")
            expect("profile model", cpu.mem_read(path, len(name)), name)


def start(link, map_changes=False):
    """Write a signed save with the prerequisites of the selected scene."""
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        if map_changes:
            # Command 0x303 uses the profile's Duel Runner model for actor 4.
            cart.cpu.mem_write(cart.profile + 0x2E, b"\x01")
        first = 0x295A if map_changes else 0x2960
        cart.cpu.mem_write(cart.story + 4, b"data/std04.ws\0" if map_changes else b"data/pit01.ws\0")
        for key in (*range(0x2959, first), *range(0x271F, 0x2726)):
            cart.call("Save_SetVariable", key, 1)
        before = cart.backup.copy()
        expect("fixture commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, 0, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, 0, False, language=1)
        if map_changes:
            expect("initial model", cart.cpu.mem_read(cart.profile + 0x2E, 1), b"\x01")
        for key in (*range(0x2959, 0x2961), 0x27E0):
            expect(f"initial flag {key:#x}", cart.call("Save_GetVariable", key), int(0x2959 <= key < first))
        return bytes(cart.backup)


def backgrounds(rom, map_changes=False):
    data = pac.nitrofs_files(rom)["Data_arc_pac/RPG2D.pac"]
    members = dict(pac.parse_pac(data))

    def panel(stem):
        parts = (lz.decompress(members[f"{stem}.lz{ext}"]) for ext in ("nscr", "ncgr", "nclr"))
        return opaque_background(*parts, panels=1)

    pages = [panel(f"staffroll_bg{i:02}_en") for i in range(1, 8)]
    maps = {stem: panel(stem) for stem in ("bg00", "bg16", "bg38", "bg72")} if map_changes else {}
    return panel("end_title_logo_en"), pages, panel("end_kde_logo_en"), maps


def matches(pixels, offset, rows):
    # Reject most frames before comparing all 49,152 pixels of a fully lit screen.
    for y in range(4, HEIGHT, 23):
        if rgb5(pixels[128, offset + y]) != rows[y][128]:
            return False
    return all(rgb5(pixels[x, offset + y]) == color for y, row in enumerate(rows) for x, color in enumerate(row))


def match_view(screen, rows):
    # The upper left corner is unobscured before the second portrait
    # slides in. Compare all 3,200 pixels, including black in bg00.
    pixels = screen.load()
    return all(rgb5(pixels[x, y]) == rows[y][x] for y in range(80) for x in range(40))


def play(root, images, *, edited=False):
    title, pages, logo, maps = images
    view = 0
    phase, last, seen = "Continue", 0, []
    notices = {step[2] for step in STEPS[1:4]}

    def inspect(user, hwnd, image):
        nonlocal phase, last, view
        screen = image.crop((0, image.height - 2 * HEIGHT, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        def advance(delay=0):
            nonlocal last
            time.sleep(delay)
            press(user, hwnd, "A", 0.13)
            last = time.monotonic()

        if phase == "Continue":
            if crc(STEPS[0][1]) == STEPS[0][2]:
                advance(1.5)
                phase = "Story"
        elif phase == "Story":
            # At uncapped speed the first press may dismiss a notice. Respond
            # only to the notice or selected Story icon currently visible.
            if crc(NOTICE) in notices:
                advance(0.7)
            elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645:
                advance(1.5)
                phase = "dialogue"
        elif phase == "dialogue":
            if maps and view < len(VIEWS):
                name, lower, original, changed = VIEWS[view]
                rect = (121, 243, 133, 259) if name == "std04" else (0, HEIGHT, WIDTH, HEIGHT + 44)
                rows = maps[changed if edited else original]
                if crc(rect) == lower and match_view(screen, rows):
                    # In dae05 both screens can be black before the time caption.
                    caption = 0x7150764C if edited else 0x0507C19C
                    if name != "dae05" or crc((6, 136, 179, 182)) == caption:
                        view += 1
            # One press just before the last character can skip the full
            # caption between samples. Wait for each complete page here.
            if crc((8, 117, 32, 128)) == 0xA581DAFA and crc((0, 0, WIDTH, 110)) == 0x9B1ADD5C:
                text = crc((6, 136, 179, 182))
                if text == 0xB66DC58C and time.monotonic() - last > 1.3:
                    advance()
                elif text == 0x92CAD48C:
                    if maps and view < len(VIEWS):
                        raise SystemExit(f"missing view {view + 1} ({VIEWS[view][0]}) before credits")
                    advance(0.65)
                    phase = "credits"
            elif time.monotonic() - last > 1.3:
                advance()
        elif phase == "credits":
            pixels = screen.load()
            if matches(pixels, 0, logo):
                if len(seen) < 2:
                    raise SystemExit(f"too few fully lit pages before the end logo: {seen}")
                phase = "save"
            elif len(seen) < len(pages) and matches(pixels, 0, title):
                for i, rows in enumerate(pages, 1):
                    if (not seen or i > seen[-1]) and matches(pixels, HEIGHT, rows):
                        seen.append(i)
                        break
        elif phase == "save":
            # The text color pulses, so use the dark outline of the stationary notice.
            pixels = screen.load()
            outline = bytes(pixels[x, y] == (16, 16, 16) for y in range(257, 282) for x in range(16, 174))
            if zlib.crc32(outline) == 0xF211D720:
                phase = "Continue again"
        elif phase == "Continue again":
            if crc((78, 279, 170, 290)) == 0x7C6BBC3F:  # Continue with New Game EX unlocked.
                advance(1.2)
                phase = "Toru"
        else:
            # Continue through unlock notices to Toru's first line in dae05.
            if crc((0, 192, 256, 236)) == 0x9E15BA44 and crc((8, 117, 32, 128)) == 0x428C3FEC:
                return seen
            if time.monotonic() - last > 1.2:
                advance()

    result = run_window(root, 540 if maps else 360, inspect)
    if result is None:
        raise SystemExit(f"timeout waiting for {phase}, pages {seen}")
    return result


def verify(link, data, map_changes=False, *, write=False):
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        expect("save length", len(data), len(cart.backup))
        cart.backup[:] = data
        cart.call("Save_SetVariable", KEY, 123)
        expect("game save", cart.call("Save_Load"), 1)
        expect("cartridge reads", cart.transfers, [
            ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
            ("read", PROFILES[0], PROFILE_SIZE), ("read", STORIES[0], STORY_SIZE),
        ])
        expect("normal load", cart.word(cart.addr["gSaveLoadState"]), 1)
        expect("saved pit01 variable", cart.call("Save_GetVariable", KEY), VALUE if write else 0)
        if map_changes:
            expect("saved model", cart.cpu.mem_read(cart.profile + 0x2E, 1), b"\x01")
        expect("new location", cart.cpu.mem_read(cart.story + 4, 14), b"data/dae05.ws\0")
        keys = (*range(0x2959, 0x2961), 0x27E0, 13, 0x2711, 0x2730)
        expect("ending flags", [cart.call("Save_GetVariable", key) for key in keys], [1] * 9 + [51, 0, 0])
        # The next menu save advances the profile while keeping the story copy from the credits.
        for generation in (3, 4):
            offset = DIRECTORIES[generation % 2]
            word = int.from_bytes(data[offset + 4:offset + 8], "little")
            expect("generation, profile and story", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1),
                   (generation, generation % 2, 0))


def swap_map_resources(rom):
    """Replace the single, equal-size script archive in a temporary ROM image."""
    files = pac.nitrofs_files(rom)
    name = "Data_arc_pac/RPG_SCRIPT_J.pac"
    before = files[name]
    after = edit_maps(files)[name]
    expect("script archive length", len(after), len(before))
    expect("unique script archive", rom.count(before), 1)
    result = rom.replace(before, after, 1)
    expect("edited script archive", pac.nitrofs_files(result)[name] == after, True)
    return result


def check(emulator, link, *, map_changes=False, edited=False, write_rom=None):
    rom = (link / "yugioh2011_eur.nds").read_bytes()
    if write_rom:
        replacement = write_rom.read_bytes()
        edit_script(pac.nitrofs_files(rom), replacement)
        rom = replacement
    if edited:
        rom = swap_map_resources(rom)
    images = backgrounds(rom, map_changes)
    with tempfile.TemporaryDirectory(prefix="byyp-credits-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        (root / "test.nds").write_bytes(rom)
        (root / "melonDS.toml").write_text(
            "LimitFPS = false\n[Instance0]\n[Instance0.Keyboard]\nA = 88\n"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        path = root / "test.sav"
        path.write_bytes(start(link, map_changes))
        pages = play(root, images, edited=edited)
        verify(link, path.read_bytes(), map_changes, write=bool(write_rom))
    route = "pit01 with saved variable 79 = 0x5a3c" if write_rom else "pit01"
    if map_changes:
        route = "std04 to pit01, 7 views, " + ("edited backgrounds and actor paths" if edited else "original backgrounds")
    print(f"{link} melonDS OK: {route}, pages {pages}, both logos, automatic save, Continue and dae05")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("links", type=Path, nargs="+")
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--write-rom", type=Path, help="also check a pit01 before_wait.csv ROM from ninja pac")
    edits.add_argument("--map-changes", action="store_true", help="check the original and edited route from std04")
    args = parser.parse_args()
    if args.write_rom and len(args.links) != 1:
        parser.error("--write-rom requires one matching original link")
    for link in args.links:
        if args.write_rom:
            check(args.emulator, link, write_rom=args.write_rom)
        if args.map_changes:
            check_rider(link)
        check(args.emulator, link, map_changes=args.map_changes)
        if args.map_changes:
            check(args.emulator, link, map_changes=True, edited=True)


if __name__ == "__main__":
    main()
