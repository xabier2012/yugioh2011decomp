"""Exercise race card draws, the direct return and black01 grants in linked ARM code."""

import argparse
import struct
import time
import zlib
from functools import partial
from pathlib import Path

import bgtiles
import card_picture64
import pac
from card_prop import CID_FIRST, INDEX_MASK
from check_display_cells import SCRATCH, STACK, expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_melonds_exchange import STEPS, STORY, YES, field_session, press
from check_melonds_menu_save import check_save as check_menu_save
from check_melonds_title import HEIGHT, WIDTH, run_window
from check_race_pattern import (
    LAN03,
    RETURN_PATH,
    ROM,
    StoryReplay,
    export_pickups,
    pay_pickups,
    race_machine,
)
from check_shift import overlays
from check_story_dp import DUEL_POINTS, balance
from check_story_grant import load_field_restart, load_field_save, prepare
from check_story_race_limit import prepare as prepare_race
from check_story_race_limit import records
from check_story_rewards import card_tables, presentation
from check_story_save import PROFILES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

LISTS = ((3542, 3429, 3444), (3530, 3531, 3561), (3528, 3456, 3539), (3527, 3559, 3543), (3435, 3570, 3514))


def boundaries(link, edited, override):
    """Supply rolls on both sides of each cutoff, including the last common index."""
    game = race_machine(link, "ov034")
    cpu = game.cpu

    def supply(uc, pc, size, user):
        uc.reg_write(UC_ARM_REG_R0, next(rolls))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    rand = game.addr["rand"]
    cpu.hook_add(UC_HOOK_CODE, supply, begin=rand, end=rand)
    count = 0
    for course, prizes in enumerate(LISTS):
        exclusive, first, second = (3542, 3531, 3561) if edited and course == 3 else prizes
        for pattern, limits in enumerate(((1, 8), (5, 15), (12, 30))):
            for bonus in (0, 30):
                low, high = (100, 100) if edited and not pattern else limits
                if override and (course, pattern) == tuple(override[:2]):
                    low, high = override[2:]
                low += bonus
                high += bonus
                tag = course | (0x4000 if bonus else 0)
                for roll in sorted({0, 99, low - 1, low, high - 1, high} & set(range(100))):
                    rolls = iter((roll, 149, roll, 0, roll, 149, roll, 0))
                    label = f"tag {tag:#x}, pattern {pattern}, roll {roll}"
                    cpu.mem_write(SCRATCH, b"\x55" * 24)
                    game.call("Race_DrawRewardCards", tag, pattern, 2, 2, SCRATCH, thumb=False)
                    expect(label + " unused rolls", list(rolls), [])
                    both = (second, first) if roll < high else (3597, 3401)
                    ones = (exclusive, exclusive) if roll < low else both
                    actual = struct.unpack("<6i", cpu.mem_read(SCRATCH, 24))
                    expect(label, actual, ones + both + (-1, 0x55555555))
                    count += 1
    print(f"{count} draw cases across five lists, three patterns and both tag states")


def seeded_cards(low, high, ones):
    """Course value 3, seed 17. Each tuple gives roll, local group 1 pick and common pick."""
    draws = ((7, 3559, 3408), (25, 3543, 3508), (52, 3559, 3579), (83, 3543, 3456), (17, 3559, 3589))
    cards = []
    for i, (roll, local, common) in enumerate(draws):
        if i < ones and roll < low:
            cards.append(3527)
        else:
            cards.append(local if roll < high else common)
    return tuple(cards)


def screen_draw(game, report, seed, cards):
    """Run the second caller from its buffer clear up to the return from the draw."""
    cpu, addr = game.cpu, game.addr
    screen = addr["func_ov034_0215f96c"]
    output = addr["data_ov034_02163a34"]
    expect("screen report", cpu.mem_read(addr["gRaceScreenResult"], 4), struct.pack("<I", report))
    cpu.mem_write(output, b"\x55" * 24)
    game.call("srand", seed)
    cpu.reg_write(UC_ARM_REG_R6, 0)
    cpu.reg_write(UC_ARM_REG_R7, 0)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    cpu.emu_start(screen + 0x260, screen + 0x294, count=200000)
    expect("screen draw returned", cpu.reg_read(UC_ARM_REG_PC), screen + 0x294)
    expect("screen prizes", struct.unpack("<6i", cpu.mem_read(output, 24)), (*cards, -1, 0, 0, 0))


def direct_return(link, edited, override, *, pair_only=False):
    """Compare both callers with the linked PRNG and return the selected prizes for black01."""
    game = race_machine(link, "ov034")
    cpu, addr = game.cpu, game.addr
    report = addr["data_020b6d90"]
    for offset, value in ((0, 5), (4, 5), (0x30, 3), (0x34, 0), (0x38, 10), (0x40, 1), (0x44, 1)):
        cpu.mem_write(report + offset, struct.pack("<I", value))
    effects = addr["data_020b910c"]
    cpu.mem_write(effects + 0x2C, struct.pack("<I", 0x10001))
    cpu.mem_write(effects + 0x34, bytes(4))
    cpu.mem_write(addr["gOverlayContext"], struct.pack("<I", 0x02240000))
    for key in range(16, 22):
        game.call("Save_SetVariable", key, 77)

    def draw(seed, ones, zeros, cards):
        cpu.mem_write(report + 0x40, struct.pack("<II", ones, zeros))
        cpu.mem_write(addr["gOverlayState"], bytes(0x28))
        game.call("srand", seed)
        game.call("func_ov034_0215d220", thumb=False)
        variables = {key: game.call("Save_GetVariable", key) for key in (8, 16, 17, 18, 19, 20, 21)}
        expect(f"direct return, seed {seed}", tuple(variables.values()), (1, *cards, *([0] * (5 - len(cards))), 10))
        return variables

    if not edited:
        low, high = override[2:] if override and tuple(override[:2]) == (3, 0) else (1, 8)
        pair = seeded_cards(low, high, 1)[:2]
        variables = draw(17, 1, 1, pair)
        screen_draw(game, report, 17, pair)
        print(f"seed 17, direct and screen draws: {pair}")
        if pair_only:
            return variables
        if override and tuple(override[:2]) == (3, 0):
            return draw(17, 2, 3, seeded_cards(low, high, 2))

    # Keep the original seed 0 examples, with rolls 0, 88, 98, 45 and 22.
    pair = (3542, 3561) if edited else (3527, 3425)
    draw(0, 1, 1, pair)
    screen_draw(game, report, 0, pair)
    cards = (3542, 3542, 3561, 3561, 3531) if edited else (3527, 3425, 3508, 3565, 3507)
    return draw(0, 2, 3, cards)


def close_race(game, context, *, request, lost, status, course, mode, story):
    """Run the last race stage, including export and the real deferred request."""
    cpu, addr = game.cpu, game.addr
    effects = addr["data_020b910c"]
    overlay = addr["gOverlayState"]
    stage = addr["gGameState"] + 0xB64
    options = addr["data_ov029_02180180"]
    cpu.mem_write(options, struct.pack("<II", course, mode))
    cpu.mem_write(context + 0x110, struct.pack("<I", status))
    if lost:
        cpu.mem_write(context + 0x58, bytes(4))
    cpu.mem_write(effects + 0x2C, struct.pack("<I", 0x10001 if story else 0x10000))
    cpu.mem_write(effects + 0x34, struct.pack("<I", 0x40 | request))
    cpu.mem_write(overlay, struct.pack("<II", 29, 28) + bytes(0x20))
    cpu.mem_write(overlay + 0x28, struct.pack("<I", 1))
    cpu.mem_write(stage, struct.pack("<I", 2))
    events = []

    def observe(cpu, pc, size, name):
        if name in ("Race_ExportResult", "Overlay_RequestTransition"):
            events.append(name)
        else:
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("func_ov028_0214c940", "func_ov028_0214fec0", "func_ov029_0215d380",
                 "Heap_Free", "Race_ExportResult", "Overlay_RequestTransition"):
        entry = addr[name] & ~1
        hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=entry, end=entry))
    for _ in range(2):
        expect("race callback", game.call("func_ov029_0216a170", 0, thumb=False), 0)
        expect("closed stage", cpu.mem_read(stage, 4), struct.pack("<I", 3))
        expect("single export and request", events, ["Race_ExportResult", "Overlay_RequestTransition"])
    for hook in hooks:
        cpu.hook_del(hook)
    expect("previous index", cpu.mem_read(addr["gOverlayContext"] + 4, 4), struct.pack("<I", 29))
    expect("results request", struct.unpack("<II", cpu.mem_read(overlay, 8)), (7, 34))
    pending, callback, count = struct.unpack("<3I", cpu.mem_read(overlay + 0x20, 12))
    expect("queued callback", (pending, callback, count), (1, addr["func_ov034_0215d220"], 0))


def dispatch_result(game, link, modules, screen, lost, total):
    """Supply the overlay swap but retain the report, flags and callback in main RAM."""
    cpu, addr = game.cpu, game.addr
    overlay = addr["gOverlayState"]
    callback = int.from_bytes(cpu.mem_read(overlay + 0x24, 4), "little")
    cpu.mem_write(overlay + 0x20, bytes(8))
    _, start, size, bss, *_ = modules["ov034"]
    cpu.mem_write(start, (link / "build/arm9_ov034.bin").read_bytes())
    cpu.mem_write(start + size, bytes(bss))
    cpu.ctl_remove_cache(start, start + size)
    dp = addr["gSaveProfile"] + DUEL_POINTS
    for key in (8, *range(16, 22)):
        game.call("Save_SetVariable", key, 77)
    game.call("srand", 3918)
    # Stop at the first graphics phase if the game selects the screen.
    phase = addr["func_ov034_0215cc5c"]
    if screen:
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.emu_start(callback, phase, count=200000)
        expect("screen entry", cpu.reg_read(UC_ARM_REG_PC), phase)
    else:
        expect("return callback", game.call_entry(callback), 0)
        expect("field request", struct.unpack("<II", cpu.mem_read(overlay, 8)), (31, 28))
        expect("field callback", struct.unpack("<II", cpu.mem_read(overlay + 0x20, 8)),
               (1, addr["func_ov031_0215f568"]))
    expect("balance before payment", cpu.mem_read(dp, 4), struct.pack("<I", 1234))
    variables = {key: game.call("Save_GetVariable", key) for key in (8, 16, 17, 18, 19, 20, 21)}
    if screen:
        expected = (77,) * 7
    elif lost:
        expected = (2,) + (77,) * 6
    else:
        expected = (1, 3527, 3543, 0, 0, 0, total)
    expect("outcome, pair and DP", tuple(variables.values()), expected)
    return variables


def start_course(link, modules, settings, amount):
    game = race_machine(link, "ov029", modules=modules)
    cpu, addr = game.cpu, game.addr
    context = 0x02200000
    options = addr["data_ov029_02180180"]
    cpu.mem_write(options, bytes(settings))
    cpu.mem_write(context, struct.pack("<I", options))
    cpu.mem_write(addr["gRaceState"] + 12, struct.pack("<I", context))
    # Run the course 5/6 mode override between graphics setup and the mode switch.
    setup = addr["func_ov029_02166584"]
    cpu.reg_write(UC_ARM_REG_R5, addr["gRaceState"])
    cpu.emu_start(setup + 0x11C, setup + 0x150, count=32)
    expect("setup stop", cpu.reg_read(UC_ARM_REG_PC), setup + 0x150)
    expect("course 5 mode", int.from_bytes(cpu.mem_read(options + 4, 4), "little"), 5)
    expect("pickup values", struct.unpack("<3I", cpu.mem_read(addr["gRacePickupValues"], 12)), (amount, 50, 100))
    return game


def pickup_pair(link, files, amount, *, direct=False):
    """Run the lan03 setup, two card contacts and an optional object 2 through the direct return."""
    request = StoryReplay(link, files)
    words, name = records(files)[LAN03]
    expect("lan03 race and return", (words, name), ((4, 0, 0, 60), RETURN_PATH))
    settings = prepare_race(request, words, name)
    expect("course and requested mode", struct.unpack_from("<II", settings), (5, 0))
    expect("prize list and pattern", struct.unpack_from("<II", settings, 0x2AC), (3, 0))

    modules = overlays((link / ROM).read_bytes())

    def finish(contacts, *, request=True, lost=False, course=5, mode=5, status=0, story=True, screen=False):
        game = start_course(link, modules, settings, amount)
        close = partial(close_race, request=request, lost=lost, status=status, course=course, mode=mode, story=story)
        _, total = export_pickups(game, 0, contacts, multiplier=3, flags=0, initial=0, close=close)
        flags = game.cpu.mem_read(game.addr["data_020b910c"] + 0x34, 4)
        expected = 0x40 | (3 if lost else int(screen))
        expect("return flags", int.from_bytes(flags, "little"), expected)
        return dispatch_result(game, link, modules, screen, lost, total)

    # Vary just one exit condition after the same contacts.
    for control in ({"course": 6}, {"mode": 1}, {"status": 3}, {"story": False}):
        finish((amount,), screen=True, **control)
    finish((amount,), lost=True)
    requested = finish((amount,), screen=not direct)
    print("course 5 results request:", "direct" if direct else "screen")
    for contacts in ((), (amount,)):
        variables = finish(contacts, request=False)
        if contacts and direct:
            expect("same rewards with or without a request", requested, variables)
        # lan03 stores the return event before starting this race.
        variables[3] = 6030
        yield variables


class Grants(StoryReplay):
    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        collection = self.addr["gSaveProfile"] + COLLECTION
        expected = bytearray(COLLECTION_SIZE)
        self.cpu.mem_write(collection, bytes(expected))
        mapping = self.archives.members["bin2"]["card_intid.bin"]
        with self.maps.isolated(), b.case("black01 pickup cards", self.variables), balance(b, 100):
            self.cpu.mem_write(b.settings, struct.pack("<I", 1 << 8))
            b.expect(0x422B, 0x901, 8, start=0x4225)
            b.finish(1)
            for i in range(5):
                offset = 0x71 * i
                cid = self.variables[16 + i]
                b.read(0x423B + offset, 16 + i, cid)
                if not cid:
                    continue
                # Check the scene arguments but skip the picture and caption handlers.
                presentation(b, (0x980, 99), (0x550, 0x266E + 0x10 * i), (0x556, 0, cid),
                             (0x552, 0, 0), (0x554, 0, 2), (0xA01, 20))
                b.expect(0x4275 + offset, 0x557, cid, 1)
                index = struct.unpack_from("<H", mapping, (cid - CID_FIRST) * 2)[0] & INDEX_MASK
                with card_tables(self, "e", cid, index, grant=True):
                    b.finish()
                expected[index // 2] += 1 << (4 * (index % 2))
                expected[FLAGS + index] = 9
                expect(f"collection after {cid}", self.cpu.mem_read(collection, COLLECTION_SIZE) == expected, True)
                presentation(b, (0x980, 426), (0xA01, 60), (0x889, cid),
                             (0x882, 0xFFFF812C, 503), (0x554, 0, 3), (0xA01, 20), (0x551, 0), (0x888, 0))
                b.expect(0x42A4 + offset, 0x900, 16 + i, 0)
                b.finish()
            amount = self.variables[21]
            pay_pickups(self, 100, amount, return_event=self.variables.get(3, 0))
            expect("balance after payment", self.word(self.addr["gSaveProfile"] + DUEL_POINTS), 100 + amount)
            expect("unchanged cards after payout", self.cpu.mem_read(collection, COLLECTION_SIZE) == expected, True)
            self.remaining = [self.call("Save_GetVariable", key, thumb=True) for key in range(16, 22)]


# English system lines 503 and 520. The mask excludes the cursor and the dark background.
CARD_MESSAGES = {3527: 0x823B1C2D, 3542: 0x8AFCD4D8, 3543: 0xEA1448B8}
TEN_DP = 0x0161598B
RECEIPTS = {10: TEN_DP, 25: 0x2F4529E4}
TEXT_MASK = bytes(channel > 200 for channel in range(256))


def prize_picture(members, cid):
    index = struct.unpack_from("<H", members["bin2"]["card_intid.bin"], (cid - CID_FIRST) * 2)[0] & INDEX_MASK
    start = index * card_picture64.SIZE
    data = members["card"][card_picture64.DATA]
    image = bgtiles.to_image(data[start:start + card_picture64.SIZE])
    if image is None or image.size != (64, 64) or any(not (pixel & 15) for pixel in image.tobytes()):
        raise SystemExit(f"expected a fully opaque 64x64 reward picture for {cid}")
    return image.convert("RGB").tobytes()


def check_picture(screen, picture):
    # Compare all 4,096 pixels at DS precision. The preview and melonDS expand RGB555 differently.
    actual = screen.crop((96, 58, 160, 122)).tobytes()
    if any(a >> 3 != b >> 3 for a, b in zip(actual, picture, strict=True)):
        raise SystemExit("wrong race reward picture")


# Follow the three lan03 lines to the save point in tow04.
FIELD_STEPS = (
    ("first rider line", 0x02249E00),
    ("second rider line", 0x2A6CB6CB),
    ("last rider line", 0xABCF44EF),
    ("tow04 radar", 0xEA7A13F3),
    ("confirm save", STEPS[8][2]),
    ("Data saved", 0x6544DE0B),
)


# The radar includes the player at the save point, not at the map entrance.
RESTART_STEPS = (("tow04 save point", 0x43DFDE8C), *FIELD_STEPS[-2:])


def field_action(user, hwnd, screen, message, action):
    name, expected = action
    if name == "tow04 save point":
        if zlib.crc32(screen.crop((153, 11, 245, 97)).tobytes()) != expected:
            return False
        time.sleep(0.4)
    elif name == "tow04 radar":
        if zlib.crc32(screen.crop((153, 11, 245, 97)).tobytes()) != expected:
            return False
        time.sleep(0.9)
        press(user, hwnd, "Right", 0.23)
        time.sleep(0.4)
        press(user, hwnd, "Up", 0.7)
    elif name == "confirm save":
        if (zlib.crc32(screen.crop(YES).tobytes()) != expected
                or zlib.crc32(screen.crop((43, 198, 193, 210)).tobytes()) != 0xCDD14662):
            return False
    elif name == "Data saved":
        return message == expected
    else:
        # The last rider line spans three rows. An early A only finishes the text.
        dialogue = screen.crop((6, 136, 224, 184)).tobytes().translate(TEXT_MASK)
        if zlib.crc32(dialogue) != expected:
            return False
    time.sleep(0.9)
    press(user, hwnd, "A", 0.15)
    return True


def play_reward(root, cid, picture, *, second=None, dp=10):
    prizes = [(cid, picture)]
    if second:
        prizes.append(second)
    play_field(root, prizes, dp=dp)


def play_field(root, prizes, *, restart=False, dp=10):
    # The second Continue skips the three unlock notices.
    steps = (STEPS[0], STEPS[4]) if restart else STEPS[:5]
    step = 0
    last = 0.0
    second = len(prizes) == 2

    def inspect(user, hwnd, image):
        nonlocal step, last
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")
        if step >= len(steps):
            mask = screen.crop((6, 136, 208, 166)).tobytes().translate(TEXT_MASK)
            message = zlib.crc32(mask)
            index = step - len(steps)
            if restart:
                if message in CARD_MESSAGES.values() or message in RECEIPTS.values():
                    raise SystemExit("race prize repeated after restart")
                if field_action(user, hwnd, screen, message, RESTART_STEPS[index]):
                    if index == len(RESTART_STEPS) - 1:
                        return True
                    step += 1
                return
            if index < len(prizes):
                if message in RECEIPTS.values():
                    raise SystemExit("reached DP before the race reward")
                if message not in CARD_MESSAGES.values():
                    return
                if index and message == CARD_MESSAGES[prizes[index - 1][0]]:
                    return  # The previous caption can remain on screen after A.
                card, pixels = prizes[index]
                expect("race card name", message, CARD_MESSAGES[card])
                check_picture(screen, pixels)
                time.sleep(0.9)
                press(user, hwnd, "A", 0.13)
                step += 1
            elif index == len(prizes):
                if message in RECEIPTS.values():
                    expect("race DP receipt", message, RECEIPTS[dp])
                    if not second:
                        return True
                    time.sleep(0.9)
                    press(user, hwnd, "A", 0.15)
                    step += 1
            elif field_action(user, hwnd, screen, message, FIELD_STEPS[index - len(prizes) - 1]):
                if index == len(prizes) + len(FIELD_STEPS):
                    return True
                step += 1
            return

        def matches(box, expected):
            if box == STORY and zlib.crc32(screen.crop((55, 197, 196, 211)).tobytes()) != 0x515D3645:
                return False
            return zlib.crc32(screen.crop(box).tobytes()) == expected

        _, box, expected, key = steps[step]
        if matches(box, expected):
            time.sleep(1.5 if step == 0 or box == STORY else 0.9)
            press(user, hwnd, key, 0.13)
            last = time.monotonic()
            step += 1
        elif step and time.monotonic() - last > 3 and matches(*steps[step - 1][1:3]):
            press(user, hwnd, steps[step - 1][3], 0.13)
            last = time.monotonic()

    if not run_window(root, 200 if second else 110, inspect):
        pending = [s[0] for s in steps]
        if restart:
            pending.extend(name for name, _ in RESTART_STEPS)
        else:
            pending.extend([f"card {card}" for card, _ in prizes] + [f"{dp} DP"])
            pending.extend(name for name, _ in FIELD_STEPS)
        raise SystemExit(f"timeout waiting for {pending[step]}")


def check_presentation(emulator, link, cid, members):
    """Stage just the first ARM draw, leaving the other four slots empty."""
    picture = prize_picture(members, cid)
    save = prepare(link, race_card=cid)
    with field_session(emulator, link, save, trade=True, resume=True) as (cart, root, path):
        play_reward(root, cid, picture)
        check_menu_save(cart.backup, path.read_bytes())
    print(f"{link} melonDS OK: black01 displayed card {cid} and then the 10 DP receipt")


def check_pair_save(cart, output, *, restart=False, dp=10):
    """Load the field commit in ARM and account for every collection byte."""
    if restart:
        load_field_restart(cart, output, 100 + dp)
    else:
        load_field_save(cart, output)
        expect("balance before awards", struct.unpack_from("<I", output, PROFILES[0] + DUEL_POINTS)[0], 100)
    expect("returned map", bytes(cart.cpu.mem_read(cart.story + 4, 14)), b"data/tow04.ws\0")
    expect("paid once", cart.word(cart.profile + DUEL_POINTS), 100 + dp)
    for key in range(16, 22):
        expect(f"consumed race variable {key}", cart.call("Save_GetVariable", key), 0)
    expected = bytearray(COLLECTION_SIZE)
    for index in (87, 103):  # Wheelie Breaker and Mystical Space Typhoon
        expected[index // 2] = 0x10
        expected[FLAGS + index] = 0x0B
    expect("both race cards after reload", cart.cpu.mem_read(cart.profile + COLLECTION, COLLECTION_SIZE) == expected, True)


def check_pair(emulator, link, variables, members, *, restart=False):
    pair = variables[16], variables[17]
    expect("race pair", pair, (3527, 3543))
    dp = variables[21]
    first, second = pair
    pictures = [prize_picture(members, cid) for cid in pair]
    save = prepare(link, race_card=first, second_card=second, race_dp=dp)
    with field_session(emulator, link, save, trade=True, resume=True) as (cart, root, path):
        play_reward(root, first, pictures[0], second=(second, pictures[1]), dp=dp)
        check_pair_save(cart, path.read_bytes(), dp=dp)
        if restart:
            # Launch a fresh process in the same directory without staging the grants again.
            play_field(root, (), restart=True)
            check_pair_save(cart, path.read_bytes(), restart=True, dp=dp)
    route = "restart and second save" if restart else "field save"
    print(f"{link} melonDS {route}, ARM reload OK: {pair}, {100 + dp} DP, six reward slots cleared")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--edited", action="store_true", help="expect the global pattern 0 and course 5 card edits")
    mode.add_argument("--cutoffs", type=int, nargs=4, metavar=("LIST", "PATTERN", "EXCLUSIVE", "LOCAL"),
                      help="expect one list and pattern override with the original cards")
    mode.add_argument("--pickup-dp", type=int, choices=(10, 25),
                      help="expect this object 2 value with --pair and the original draw cutoffs")
    parser.add_argument("--melonds", type=Path, help="check the first prize and the DP receipt on Windows")
    parser.add_argument("--pair", action="store_true", help="grant two cards and check a field save with melonDS")
    parser.add_argument("--direct", action="store_true", help="expect the course 5 story screen bypass")
    parser.add_argument("--restart", action="store_true", help="reopen the pair save in melonDS and save again")
    args = parser.parse_args()
    if args.direct and args.pickup_dp is None:
        parser.error("--direct requires --pair --pickup-dp")
    if args.restart and not (args.pair and args.melonds):
        parser.error("--restart requires --pair and --melonds")
    if args.pickup_dp is not None and not args.pair:
        parser.error("--pickup-dp requires --pair")
    if args.pair and args.pickup_dp is None and args.cutoffs != [3, 0, 40, 60]:
        parser.error("--pair requires --cutoffs 3 0 40 60 or --pickup-dp")
    if args.cutoffs:
        course, pattern, low, high = args.cutoffs
        if not (0 <= course < 5 and 0 <= pattern < 3 and 0 <= low <= high <= 100):
            parser.error("use list 0..4, pattern 0..2 and 0 <= exclusive <= local <= 100")
    files = pac.nitrofs_files((args.link / ROM).read_bytes())
    if args.pickup_dp is not None:
        cases = pickup_pair(args.link, files, args.pickup_dp, direct=args.direct)
    else:
        boundaries(args.link, args.edited, args.cutoffs)
        cases = [direct_return(args.link, args.edited, args.cutoffs, pair_only=args.pair)]
    for variables in cases:
        if args.melonds and variables[16] not in CARD_MESSAGES:
            parser.error("no English melonDS reference for this prize")
        story = Grants(args.link, files)
        story.variables = variables
        story.story_requests("black01", False)
        expect("consumed slots", story.remaining, [0] * 6)
        cards = [variables[i] for i in range(16, 21) if variables[i]]
        print(f"{args.link} OK: black01 granted {cards}, paid {variables[21]} DP")
    if args.melonds and args.pair:
        check_pair(args.melonds, args.link, variables, story.archives.members, restart=args.restart)
    elif args.melonds:
        check_presentation(args.melonds, args.link, variables[16], story.archives.members)


if __name__ == "__main__":
    main()
