"""Exercise field card grants and ownership queries through the overlay 31 dispatcher."""

import argparse
import struct
import time
import zlib
from contextlib import ExitStack
from pathlib import Path

import pac
from check_display_cells import expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_melonds_exchange import STEPS, STORY, YES, field_session, press
from check_melonds_menu_save import check_save as check_menu_save
from check_melonds_title import HEIGHT, WIDTH, run_window
from check_rpg_paths import SOURCE, Replay
from check_story_dp import DUEL_POINTS
from check_story_pack import Draw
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

HANDCUFFS = 0x1E1F
INDEX = 2852


def check_grants(story, double):
    start = story.addr["gSaveProfile"] + COLLECTION
    cpu = story.cpu

    def query(cid, count):
        story.store(SOURCE + 4, cid)
        story.store(SOURCE + 0x104, 0xFFFFFFFF)
        story.call("func_ov031_02165678", 0x558, SOURCE + 4)
        expect("ownership result", story.word(SOURCE + 0x104), count)
        expect("query table", story.word(story.addr["sCardDb"] + 0x10), story.addr["gStoryCountFiles"])

    # Use both nibbles. No other count or acquisition flag may change.
    for cid, index in ((HANDCUFFS, INDEX), (0x183A, 1657)):
        shift = 4 * (index % 2)
        for initial in (0, 1, 7, 8, 9):
            for requested in (1, 2, 3):
                expected = bytearray(COLLECTION_SIZE)
                expected[index // 2] = initial << shift | 5 << (4 - shift)
                expected[FLAGS + index] = 0x21 if initial else 0x20
                cpu.mem_write(start, bytes(expected))
                query(cid, initial)
                expect("read-only query", cpu.mem_read(start, COLLECTION_SIZE) == expected, True)
                cpu.mem_write(SOURCE + 4, struct.pack("<II", cid, requested))
                story.call("func_ov031_02165678", 0x557, SOURCE + 4)
                expect("grant table", story.word(story.addr["sCardDb"] + 0x10), story.addr["gStoryGrantFiles"])
                added = 2 if double and cid == HANDCUFFS and requested == 1 else requested
                count = min(9, initial + added)
                expected[index // 2] = count << shift | 5 << (4 - shift)
                expected[FLAGS + index] |= 1 if initial else 9
                query(cid, count)
                expect(f"collection after {cid:#x} {initial}+{added}", cpu.mem_read(start, COLLECTION_SIZE) == expected,
                       True)


def prepare(link, *, black=False, race_card=None, second_card=None, race_dp=10):
    """Stage the bar pickup, first black01 route or course 5 return in an isolated story save."""
    if second_card is not None and race_card is None:
        raise ValueError("the second race card needs a first card")
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        cart.store(cart.profile + DUEL_POINTS, 100)
        cart.cpu.mem_write(cart.profile + 0x2E, b"\x01")
        cart.cpu.mem_write(cart.profile + 0x2A4, struct.pack("<H", 49))
        if black or race_card is not None:
            cart.cpu.mem_write(cart.story + 4, b"data/black01.ws\0")
            if race_card is None:
                cart.call("Save_SetVariable", 0x27D8, 1)
            else:
                # lan03 sets the first three values before the race.
                for key, value in ((0x2917, 1), (3, 6030), (0x2729, 1), (8, 1), (16, race_card), (21, race_dp)):
                    cart.call("Save_SetVariable", key, value)
                if second_card is not None:
                    # Enter tow04 from lan03 and skip the subsequent cutscene to reach its save point.
                    for key, value in ((17, second_card), (0, 200), (0x28B8, 1)):
                        cart.call("Save_SetVariable", key, value)
        else:
            cart.cpu.mem_write(cart.story + 4, b"data/bar01.ws\0")
            for actor, z in ((0, -0x1D000), (7, -0x2D000), (4, -0xD000)):
                cart.cpu.mem_write(cart.story + 0x390 + 12 * actor, struct.pack("<iii", -0xA000, 0, z))
        for key, value in ((1, 1), (0x27E0, 1), (15, 7)):
            cart.call("Save_SetVariable", key, value)
        before = cart.backup.copy()
        expect("fixture commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, 100, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        return bytes(cart.backup)


def at_pickup(screen):
    """The pink radar marker must reach the former pickup before pressing A."""
    return any(
        all(screen.getpixel((x, y + dy)) == (251, 65, 227) for x in (193, 194) for dy in (0, 1))
        for y in range(29, 32)
    )


def play(root, dp=None, *, restart=False):
    # The lower radar crop excludes the player dot. Mask the scenery behind the dialogue.
    radar = (154, 62, 245, 94)
    message = (6, 136, 208, 166)
    steps = [
        *STEPS[:5],
        ("bar", radar, 0xE6761EFD, "Up"),
        ("on the ground", message, 0x386627D1, "A"),
        ("a card", message, 0xF48C5A0D, "A"),
        ("Handcuffs Dragon", message, 0x6D2CFB0C, "A"),
        ("return to field", radar, 0xE6761EFD, "Down"),
        STEPS[8],
        ("Data saved", message, 0x6544DE0B, None),
    ]
    if restart:
        # Continue no longer posts unlock notices. Revisit the same spot before saving again.
        steps = [STEPS[0], STEPS[4], steps[5], ("try pickup", radar, 0xE6761EFD, "A"), *steps[-3:]]
    elif dp is not None:
        # Only the two controlled English receipts have reference images.
        receipts = {30: 0xBC66267D, 60: 0x3BEABD86}
        steps[7:9] = [
            ("DP Code", message, 0xE96DDD67, "A"),
            (f"{dp} DP", message, receipts[dp], "A"),
        ]
    step = 0
    entered = None

    def inspect(user, hwnd, image):
        nonlocal step, entered
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")
        name, box, expected, key = steps[step]

        def crc(rect):
            pixels = screen.crop(rect).tobytes()
            if rect == message:
                pixels = bytes(channel > 200 for channel in pixels)
            return zlib.crc32(pixels)

        if restart and name == "return to field" and crc(message) == 0x386627D1:
            raise SystemExit("pickup dialogue returned after restart")
        if crc(box) != expected:
            # The menu can absorb A during the save animation. Retry only on the same selection.
            if (name == "bar" and entered is not None and time.monotonic() - entered > 3
                    and crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645):
                press(user, hwnd, "A", 0.17)
                entered = None
            return
        if box == STORY and crc((55, 197, 196, 211)) != 0x515D3645:
            return
        if box == YES and crc((43, 198, 193, 210)) != 0xCDD14662:
            return
        if name == "Handcuffs Dragon":
            expect("card picture", crc((88, 38, 166, 123)), 0xCA0C2AD5)
        if restart and name in ("try pickup", "return to field") and not at_pickup(screen):
            return
        if key is None:
            return True
        time.sleep(1.5 if step == 0 or box == STORY else 0.9)
        if box == radar and key != "A":
            if restart:
                press(user, hwnd, key, 0.28)
            else:
                press(user, hwnd, key, 0.15 if key == "Up" else 0.26)
            time.sleep(0.5)
            if restart and name == "bar":
                step += 1
                return
            key = "A"
        press(user, hwnd, key, 0.13)
        if name == "try pickup":
            # A dialogue removes the radar. Do not walk away on the last pre-dialogue frame.
            time.sleep(1.5)
        if box == STORY:
            entered = time.monotonic()
        step += 1

    if not run_window(root, 125, inspect):
        raise SystemExit(f"timeout waiting for {steps[step][0]}")


def load_field_save(cart, output):
    """Distinguish a real field save from the earlier Continue write."""
    # Continue publishes profile 0. The field save publishes profile 1 and story 0.
    menu = bytearray(output)
    for offset, size in ((DIRECTORIES[1], DIR_SIZE), (PROFILES[1], PROFILE_SIZE), (STORIES[0], STORY_SIZE)):
        menu[offset:offset + size] = cart.backup[offset:offset + size]
    check_menu_save(cart.backup, menu)
    word, = struct.unpack_from("<I", output, DIRECTORIES[1] + 4)
    expect("field generation and slots", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (3, 1, 0))
    start = PROFILES[0] + COLLECTION
    expect("empty initial collection", not any(output[start:start + COLLECTION_SIZE]), True)
    for start, size in ((PROFILES[1], PROFILE_SIZE), (STORIES[0], STORY_SIZE)):
        data = output[start:start + size]
        expect("section CRC", int.from_bytes(data[-4:], "little"), zlib.crc32(data[:-4]))
    cart.backup[:] = output
    expect("load", cart.call("Save_Load"), 1)
    expect("load state", cart.word(cart.addr["gSaveLoadState"]), 1)
    expect("save reads", cart.transfers, [
        ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
        ("read", PROFILES[1], PROFILE_SIZE), ("read", STORIES[0], STORY_SIZE),
    ])


def check_save(cart, output, copies, *, dp=0):
    load_field_save(cart, output)
    expect("sparkle available", output[PROFILES[0] + 0x28AB] & 1, 0)
    expect("initial sparkle actor", struct.unpack_from("<H", output, STORIES[1] + 0x42)[0], 7)
    if dp:
        expect("starting DP", struct.unpack_from("<I", output, PROFILES[0] + DUEL_POINTS)[0], 100)
    check_loaded(cart, copies, dp)


def load_field_restart(cart, output, balance):
    """Require a new field commit and keep the previous save as a fallback."""
    expect("save length", len(output), len(cart.backup))
    word, = struct.unpack_from("<I", output, DIRECTORIES[0] + 4)
    expect("restart generation and slots", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (4, 0, 1))
    for start, size in ((DIRECTORIES[1], DIR_SIZE), (PROFILES[1], PROFILE_SIZE), (STORIES[0], STORY_SIZE)):
        expect("previous copy intact", output[start:start + size] == cart.backup[start:start + size], True)
    cart.backup[:] = output
    cart.load_copy(0, balance, False, language=1, story_index=1)


def check_restart(cart, output, copies):
    load_field_restart(cart, output, 100)
    check_loaded(cart, copies, 0)


def check_loaded(cart, copies, dp):
    expect("loaded map", bytes(cart.cpu.mem_read(cart.story + 4, 14)), b"data/bar01.ws\0")
    expect("loaded DP", cart.word(cart.profile + DUEL_POINTS), 100 + dp)
    for key, value in ((0x4F18, 1), (15, 0), (0x27E0, 1)):
        expect(f"loaded variable {key:#x}", cart.call("Save_GetVariable", key), value)
    expected = bytearray(COLLECTION_SIZE)
    if copies:
        expected[INDEX // 2] = copies
        expected[FLAGS + INDEX] = 0x0B  # acquired, pictured and new
    expect("loaded collection", cart.cpu.mem_read(cart.profile + COLLECTION, COLLECTION_SIZE) == expected, True)


def pickup(emulator, link, double, *, restart=False):
    with field_session(emulator, link, prepare(link), trade=True, resume=True) as (cart, root, path):
        play(root)
        copies = 2 if double else 1
        check_save(cart, path.read_bytes(), copies)
        if restart:
            play(root, restart=True)
            check_restart(cart, path.read_bytes(), copies)
        result = "restart and second save" if restart else "field save"
        print(f"{link} melonDS OK: Handcuffs Dragon x{copies}, 100 DP, pickup cleared, {result} reloaded")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--double", action="store_true", help="expect the single Handcuffs Dragon bonus")
    parser.add_argument("--melonds", type=Path, help="run the seed 2 pickup in a controlled Windows build")
    parser.add_argument("--restart", action="store_true", help="revisit the pickup and save again in melonDS")
    args = parser.parse_args()
    if args.restart and not args.melonds:
        parser.error("--restart requires --melonds")
    if args.melonds:
        for root in args.links:
            pickup(args.melonds, root, args.double, restart=args.restart)
        return
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    for root in args.links:
        check_grants(Draw(root, files, cards), args.double)
        print(f"{root} OK: 30 grants, 60 ownership queries, Handcuffs Dragon bonus {args.double}")


if __name__ == "__main__":
    main()
