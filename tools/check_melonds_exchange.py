"""Trade with Helio or resume after a trade on an isolated Windows melonDS 1.1 desktop."""

import ctypes as ct
import shutil
import tempfile
import time
import zlib
from contextlib import ExitStack, contextmanager
from pathlib import Path

from check_display_cells import expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window
from check_rpg_paths import Replay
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

# English RGB rectangles relative to the two stacked 256 x 192 screens.
NOTICE = (10, 258, 233, 269)
STORY = (22, 242, 65, 287)
RADAR = (153, 11, 245, 97)
YES = (76, 278, 175, 288)
STEPS = (
    ("Continue", (85, 265, 166, 278), 0xD454955E, "A"),
    ("pack", NOTICE, 0x0D0DFCAB, "A"),
    ("structure deck", NOTICE, 0xBE664E56, "A"),
    ("duel disk", NOTICE, 0x40ACAD51, "A"),
    # The unselected icon is visible while the menu still saves the unlocks.
    ("selected story icon", STORY, 0x9F6B22A6, "A"),
    ("car02 radar", RADAR, 0xB629633E, "A"),
    ("decline save", YES, 0x9DE305A1, "B"),
    ("back in field", RADAR, 0xB629633E, "A"),
    ("confirm save", YES, 0x9DE305A1, "A"),
    ("Data saved", (10, 138, 72, 148), 0x10106B2D, None),
)


# The field menu animates the option borders. Check the title and the
# highlighted row's interior separately. The reward name varies by draw.
CHOICES = (53, 198, 200, 209)
EXIT = (36, 252, 205, 272)
OFFER = (104, 360, 219, 383)
TRADE_STEPS = (
    *STEPS[:5],
    ("Helio radar", RADAR, 0xD02A3685, "A"),
    ("Talk", CHOICES, 0xD63A9E37, "Down"),
    ("Duel", CHOICES, 0xD63A9E37, "Down"),
    ("Trade", CHOICES, 0xD63A9E37, "A"),
    ("trade question", (5, 136, 188, 183), 0x1BD7BDA9, "A"),
    ("Card Selection", (53, 192, 207, 218), 0x7E6DD2FA, "A"),
    ("To selected card", (3, 192, 104, 210), 0xC7872FDF, "A"),
    ("one offered card", OFFER, 0xFBDBC748, "B"),
    ("Exit Card Selection", EXIT, 0x1BE6C7AB, "A"),
    ("You received", (5, 136, 84, 150), 0x20860B82, "A"),
    ("Helio reply", (5, 136, 203, 150), 0x2E06C87A, "A"),
    ("field return", (42, 223, 174, 257), 0x827DB957, "walk"),
    ("confirm save", YES, 0x9DE305A1, "A"),
    STEPS[-1],
)
KEYS = {"A": (88, 0x2D), "B": (90, 0x2C), "Down": (83, 0x1F), "Right": (68, 0x20), "Left": (74, 0x24), "Up": (87, 0x11)}


def press(user, hwnd, button, duration, *, keys=KEYS):
    key, scan = keys[button]
    if not user.PostMessageW(hwnd, 0x100, key, (scan << 16) | 1):
        raise ct.WinError(ct.get_last_error())
    time.sleep(duration)
    if not user.PostMessageW(hwnd, 0x101, key, (scan << 16) | 0xC0000001):
        raise ct.WinError(ct.get_last_error())


def resumed_radar(screen):
    # Walking for a fixed time can move the saved player by a frame. Check
    # the static part of car02 and the pink player marker near actor 5.
    if zlib.crc32(screen.crop((153, 11, 245, 76)).tobytes()) != 0xF6BABA3B:
        return None
    for x in range(204, 209):
        for y in range(81, 86):
            if all(screen.getpixel((x + dx, y + dy)) == (251, 65, 227) for dx in (0, 1) for dy in (0, 1)):
                return x, y
    return None


# Title, attribute and the two 66-pixel fields in the upper panel.
# Stop above the dithered bottom edge, which differs between columns.
# The list below uses a separate renderer and keeps its original order.
TRADE_PANELS = (
    ("Hydro Pressure Cannon", 0x9BA54051, 0x2C0FF0EA, 0x6BF4EA6E, 0xF96F0DEC),
    ("Locomotion R-Genex", 0x91B8DCB3, 0x45470807, 0xE89A636F, 0x3B85AC56),
    ("Naturia Barkion", 0x172CF2CE, 0x2E436C52, 0xE89A636F, 0xFFBEABFA),
)


def trade_panels(def_first):
    checks = {}
    for i, (name, title, attribute, left, right) in enumerate(TRADE_PANELS):
        if i and def_first:
            left, right = right, left
        checks[name] = (
            ((0, 0, 256, 20), title), ((0, 176, 112, 192), attribute),
            ((116, 176, 182, 188), left), ((186, 176, 252, 188), right),
            ((145, 280, 232, 295), 0xCE92119F), ((145, 312, 232, 327), 0x85FA3376),
        )
    return checks


def play(root, trade, resume, *, panels=None):
    # On a second boot the unlocks are already saved. Continue goes to the menu.
    steps = TRADE_STEPS if trade else STEPS
    if resume:
        steps = (STEPS[0], *STEPS[4:])
    if panels:
        # Stop on the last card without offering it or writing a field save.
        _, box, crc, _ = TRADE_STEPS[10]
        rows = [(name, box, crc, "Down" if i + 1 < len(panels) else None) for i, name in enumerate(panels)]
        steps = (*TRADE_STEPS[:10], *rows)
    step = 0
    last = 0
    marker = None
    started = time.monotonic()
    retried_story = False
    last_crc = None

    def inspect(user, hwnd, image):
        nonlocal step, last, marker, retried_story, last_crc
        label, box, expected, button = steps[step]
        screen = image.crop((0, image.height - 2 * HEIGHT, WIDTH, image.height)).convert("RGB")

        def matches(rect, crc):
            return zlib.crc32(screen.crop(rect).tobytes()) == crc

        last_crc = zlib.crc32(screen.crop(box).tobytes())
        # A fade can consume the menu press. Retry once only if both parts
        # of the selected Story screen are still visible before the first radar.
        if (box == RADAR and steps[step - 1][1] == STORY and not retried_story
                and time.monotonic() - last > 2.2 and matches(STORY, STEPS[4][2])
                and matches((55, 197, 196, 211), 0x515D3645)):
            retried_story = True
            print("Story still selected, retrying A", flush=True)
            press(user, hwnd, "A", 0.18)
            return

        if resume and box == RADAR:
            position = resumed_radar(screen)
            if position is None or marker is not None and marker != position:
                return
            marker = position
        elif last_crc != expected:
            # During a fade the first press can be ignored. Retry only on
            # the previous screen, never during the random card animation.
            if time.monotonic() - last > 2.2:
                if box == EXIT and matches(OFFER, 0xFBDBC748):
                    press(user, hwnd, "B", 0.18)
                    last = time.monotonic()
                elif label == "You received" and matches(EXIT, 0x1BE6C7AB):
                    press(user, hwnd, "A", 0.18)
                    last = time.monotonic()
            return
        # The last notification can still cover the menu title when the icon returns.
        if box == STORY and not matches((55, 197, 196, 211), 0x515D3645):
            return
        if box == YES and not matches((43, 198, 193, 210), 0xCDD14662):
            return
        if panels and label in panels and not all(matches(*check) for check in panels[label]):
            return
        if box == CHOICES:
            row = ("Talk", "Duel", "Trade").index(label)
            if screen.getpixel((60, 250 + 32 * row)) != (0, 113, 154):
                return
        print(f"{time.monotonic() - started:.1f}s {label}", flush=True)
        if button is None:
            return True
        if trade:
            # Wait through fades, the menu save and the rest of the random card name.
            time.sleep(3 if label == "You received" else 2 if step == 0 or box in (STORY, RADAR) or button == "walk"
                       else 0.85)
        else:
            time.sleep(1.25 if box == STORY else 0.7)
        if button == "walk":
            # The same two directions as the linked walk, with the emulator capped at 60 fps.
            press(user, hwnd, "Right", 43 / 60)
            press(user, hwnd, "Down", 27 / 60)
            time.sleep(0.5)
            press(user, hwnd, "A", 0.13)
        else:
            press(user, hwnd, button, 0.15 if trade and button != "Down" else 0.09)
        step += 1
        last = time.monotonic()

    if not run_window(root, 180 if trade else 60, inspect):
        raise SystemExit(f"timed out waiting for {steps[step][0]}, last rectangle CRC {last_crc!r}, marker {marker}")


@contextmanager
def field_session(emulator, link, backup, *, trade, resume=False, keys=None, rom=None, language="EN"):
    """Sign a fixture or reuse the emulator's bytes unchanged on an isolated desktop."""
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        # Save_InitBackup invalidates the section tags if the signature is absent.
        cart.backup[:] = backup
        if not resume:
            expect("write signature", cart.call("Save_WriteSignature"), 0)
            expect("signature transfers", cart.transfers, [("read", 0, 4), ("write", 0, 16)])
            expect("signed sections", cart.backup[16:] == backup[16:], True)
        with tempfile.TemporaryDirectory(prefix="byyp-exchange-") as tmp:
            root = Path(tmp)
            shutil.copyfile(emulator, root / "melonDS.exe")
            shutil.copyfile(rom or link / "yugioh2011_eur.nds", root / "test.nds")
            if keys is None:
                keys = KEYS if trade else {k: KEYS[k] for k in ("A", "B")}
            keyboard = "".join(f"{button} = {key}\n" for button, (key, _) in keys.items())
            (root / "melonDS.toml").write_text(
                f"LimitFPS = {str(trade).lower()}\n[Instance0]\n[Instance0.Keyboard]\n{keyboard}"
                f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index(language)}\n", encoding="ascii",
            )
            path = root / "test.sav"
            path.write_bytes(cart.backup)
            yield cart, root, path


def check_trade_stats(emulator, link, rom, files, def_first):
    """Open the selection screen with the original English trade fixture."""
    import fw_font
    import lcfont
    import pac
    from check_exchange_entry import enter
    from check_shift import overlays

    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    fonts = tuple(dict(pac.parse_pac(files[path])) for path in (fw_font.ARCHIVE, lcfont.ARCHIVE))
    _, (backup, _) = enter(link, overlays(rom), files, cards, fonts, make_save=True)
    with field_session(emulator, link, backup, trade=True) as (_, root, _):
        play(root, True, False, panels=trade_panels(def_first))
    print(f"{link} melonDS OK: Equip, 2500/2000 and 2500/1800, DEF first={def_first}, list unchanged")


@contextmanager
def field_save(emulator, link, backup, *, trade, resume=False):
    """Run through a field save and load the new directory from the cartridge."""
    with field_session(emulator, link, backup, trade=trade, resume=resume) as (cart, root, path):
        play(root, trade, resume)
        output = path.read_bytes()
        expect("save length", len(output), len(cart.backup))
        expect("cartridge changed", output != cart.backup, True)
        # First boot publishes a menu profile and a field save. On the next
        # boot only the field save advances, leaving generation 4 intact.
        versions = ((3, 1, 0), (4, 0, 1)) if not resume else ((4, 0, 1), (5, 1, 0))
        for generation, profile, story in versions:
            offset = DIRECTORIES[generation % 2]
            word = int.from_bytes(output[offset + 4:offset + 8], "little")
            expect("published directory", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1),
                   (generation, profile, story))
        if resume:
            for start, size in ((DIRECTORIES[0], DIR_SIZE), (PROFILES[0], PROFILE_SIZE), (STORIES[1], STORY_SIZE)):
                expect("previous copy intact", output[start:start + size] == backup[start:start + size], True)
        _, profile, story = versions[-1]
        cart.backup[:] = output
        expect("read emulator save", cart.call("Save_Load"), 1)
        expect("valid emulator profile", cart.word(cart.addr["gSaveLoadState"]), 1)
        expect("emulator save reads", cart.transfers, [
            ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
            ("read", PROFILES[profile], PROFILE_SIZE), ("read", STORIES[story], STORY_SIZE),
        ])
        yield cart


def check_exchange(emulator, link, backup, collection, saved):
    with field_save(emulator, link, backup, trade=False) as cart:
        actual = cart.cpu.mem_read(cart.profile + COLLECTION, COLLECTION_SIZE)
        expect("collection after emulator save", actual == collection, True)
        story = cart.cpu.mem_read(cart.story, STORY_SIZE)
        expect("story after emulator save", story == saved, True)
    print(f"{link} melonDS OK: Continue, three notices, car02, B then A, Data saved, collection and story")


def check_trade(emulator, link, backup, collection, *, excluded_index=None):
    with field_save(emulator, link, backup, trade=True) as cart:
        actual = cart.cpu.mem_read(cart.profile + COLLECTION, COLLECTION_SIZE)
        # The first English row in this collection is Hydro Pressure Cannon.
        offered = 3421
        changes = {}
        for index in range(FLAGS * 2):
            shift = 4 * (index % 2)
            before = collection[index // 2] >> shift & 15
            after = actual[index // 2] >> shift & 15
            if before != after:
                changes[index] = (before, after)
        expect("one payment", changes.pop(offered, None), (5, 4))
        expect("one reward", len(changes), 1)
        received, (before, after) = changes.popitem()
        expect("new copy", (received > 0, after), (True, before + 1))
        expect("allowed reward", received != excluded_index, True)
        for index, (old, new) in enumerate(zip(collection[FLAGS:], actual[FLAGS:], strict=True)):
            if index == received:
                # The picture flag, acquired bit and first-acquisition marker.
                expect("reward flags", new, old | 3 | (0 if old & 1 else 8))
            elif old != new:
                expect("picture flag only", new, old | 2)
        expect("saved map", cart.cpu.mem_read(cart.story + 4, 14), b"data/car02.ws\0")
        keys = (1, 48, 0x27E0, 0x272E, 0x2730)
        expect("saved trade flags", [cart.call("Save_GetVariable", key) for key in keys], [1, 0, 1, 0, 0])
        saved = cart.cpu.mem_read(cart.story, STORY_SIZE)
        output = bytes(cart.backup)
    with field_save(emulator, link, output, trade=False, resume=True) as cart:
        expect("resumed collection", cart.cpu.mem_read(cart.profile + COLLECTION, COLLECTION_SIZE) == actual, True)
        expect("resumed story", cart.cpu.mem_read(cart.story, STORY_SIZE) == saved, True)
    print(f"{link} melonDS trade OK: Helio, one offer, reward index {received}, two boots, two field saves")
