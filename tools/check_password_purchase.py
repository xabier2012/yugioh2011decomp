"""Check a 1000 to 1234 DP password price edit through overlay 11 and the collection."""

import argparse
import struct
import time
import zlib
from pathlib import Path

import pac
from check_display_cells import ARGS, SOURCE, Machine, expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_shift import overlays
from check_story_dp import DUEL_POINTS, PROFILE_SIZE
from check_story_save import PROFILES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

DRAGON = 0x0FA7
ELF = 0x0FA8
PASSWORDS = {DRAGON: 0x89631139, ELF: 0x15025844}  # Eight keypad nibbles
COSTS = "card_pwcost.bin"
HOOKS = (
    "File_Load", "Heap_Free", "G2S_GetBG0ScrPtr", "G2S_GetBG1ScrPtr", "Touch_Init", "func_02034b80",
    "func_ov011_02141f04", "func_ov011_02142490", "func_ov011_02142b1c", "func_ov011_02142d1c",
)


class PasswordMachine(Machine):
    def __init__(self, link, rom):
        super().__init__(link, duel=False, hooks=HOOKS)
        start, size = overlays(rom)["ov011"][1:3]
        code = (link / "build/arm9_ov011.bin").read_bytes()
        expect("password overlay size", len(code), size)
        self.cpu.mem_write(start, code)
        self.cpu.mem_map(0x04001000, 0x1000)
        self.cards = dict(pac.parse_pac(pac.nitrofs_files(rom)["Data_arc_pac/bin2.pac"]))
        self.call("Card_InitFiles", SOURCE)
        self.loaded = None
        for offset, buffer, name in (
            (0x38, 0x02310000, "card_prop.bin"),
            (0x3C, 0x02320000, "card_intid.bin"),
            (0x10, 0x02330000, "card_pack.bin"),
        ):
            self.store(SOURCE + offset, buffer)
            self.cpu.mem_write(buffer, self.cards[name])

    def store(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value))

    def word(self, address):
        return int.from_bytes(self.cpu.mem_read(address, 4), "little")

    def hook(self, cpu, pc, size, name):
        target, arg, message = (cpu.reg_read(reg) for reg in ARGS[:3])
        result = 0
        if name == "File_Load":
            path = bytes(cpu.mem_read(target, 64)).split(b"\0")[0].decode("ascii").lower()
            expect("unused loader buffer", self.loaded, None)
            self.loaded = path.split("/")[-1]
            result = 0x02340000
            cpu.mem_write(result, self.cards[self.loaded])
        elif name == "Heap_Free":
            expect("free file buffer", target, 0x02340000)
            self.loaded = None
        elif name == "G2S_GetBG0ScrPtr":
            result = 0x02350000
        elif name == "G2S_GetBG1ScrPtr":
            result = 0x02351000
        elif name == "func_ov011_02141f04":
            self.events.append((arg, message))
            self.store(target + 8, arg)
            self.store(target + 0x10, message)
        elif name == "func_ov011_02142b1c":
            self.store(target + 8, arg)
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def buy(self, cid, price, dp, *, count=0, packs=1, cancel=False):
        profile = self.addr["gSaveProfile"]
        state = self.addr["data_ov011_02145a54"]
        dialog = self.addr["data_ov011_021459ec"]
        picture = self.addr["data_ov011_02145a24"]
        dirty = self.addr["gGameState"] + 0x34
        self.cpu.mem_write(profile, bytes(PROFILE_SIZE))
        self.cpu.mem_write(dialog, bytes(state + 0x84 - dialog))
        self.events.clear()
        self.store(dirty, 0)
        self.store(profile + DUEL_POINTS, dp)
        self.store(profile + 0x23A8, packs)
        self.call("Card_SetOwnedCount", cid, count)
        self.store(state + 0x18, PASSWORDS[cid])
        self.call("func_ov011_02144424", state, thumb=False)
        expect("released tables", self.loaded, None)
        expect("password CID", self.word(state + 0x20), cid)
        expect("price", self.word(state), price)
        expect("waiting", self.word(state + 0x28), 1)

        # Finish the waiting animation, then run the actual decision and dialog setup.
        self.store(picture + 4, 0x181)
        self.store(dialog + 0xC, 2)
        self.store(dialog + 0x24, 1)
        self.call("func_ov011_02143d74", state, thumb=False)
        expect("decision", self.word(state + 0x28), 2)
        choice = (1, 9)
        if count == 9:
            choice = (0, 13)
        elif not price:
            choice = (0, 11)
        elif dp < price:
            choice = (0, 10)
        expect("wait and purchase dialogs", self.events, [(2, 2), choice])
        expect("no early debit", self.word(profile + DUEL_POINTS), dp)
        # A confirms or dismisses a refusal. B backs out of the offer.
        self.store(dialog + 0xC, 1)
        self.store(dialog + 0x24, 8)
        self.store(self.addr["gDuelSetup"] + 0x54, 2 if cancel else 1)
        self.call("func_ov011_02141850", dialog, thumb=False)
        bought = int(choice == (1, 9) and not cancel)
        expect("balance", self.word(profile + DUEL_POINTS), dp - bought * price)
        expect("copies", self.call("Card_GetOwnedCount", cid), count + bought)
        expect("password flag", self.call("Card_TestFlag", cid, 5), bought)
        expect("save request", self.word(dirty), bought)


def check(link, edited):
    base = PasswordMachine(link, (link / "yugioh2011_eur.nds").read_bytes())
    changed = PasswordMachine(link, edited.read_bytes())
    costs = bytearray(base.cards[COSTS])
    expect("original price", struct.unpack_from("<H", costs, 245 * 2)[0], 1000)
    struct.pack_into("<H", costs, 245 * 2, 1234)
    expect("only the chosen price differs in bin2", changed.cards == {**base.cards, COSTS: costs}, True)
    for machine, price in ((base, 1000), (changed, 1234)):
        for dp in sorted({price, price - 1, 1233, 1234}):
            machine.buy(DRAGON, price, dp)
        machine.buy(DRAGON, price, price, cancel=True)
        machine.buy(DRAGON, price, price, count=9)
        machine.buy(ELF, 150, 1234)
        # Pack 32 unlocks the dragon alone. Pack 1 above covers both cards.
        machine.buy(DRAGON, price, 1234, packs=1 << 31)
        machine.buy(ELF, 0, 1234, packs=1 << 31)
    print("Password machine ARM OK: 1000 -> 1234 DP, refusal, cancellation, copy limit and 150 DP control")


def play(root):
    from check_melonds_exchange import STEPS, STORY, press
    from check_melonds_purchase import BUTTONS, HELP
    from check_melonds_shop import tap_screen
    from check_melonds_title import HEIGHT, WIDTH, run_window

    steps = [
        *STEPS[:3],
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x738047C9, "A"),
        ("deck", HELP, 0x3B6241BA, "Down"),
        ("turbo deck", HELP, 0xB6134BEB, "Down"),
        ("Get Cards", HELP, 0x5763B792, "Down"),
        ("Card List", HELP, 0xE03CB2ED, "Down"),
        ("Password", HELP, 0xEC7466A4, "A"),
        ("1234 DP", (178, 199, 248, 211), 0x1DC0C8AD, (93, 122)),
    ]
    # Wait for each entered digit before tapping the next button.
    digits = {"8": 0x01AF6B53, "9": 0xB8F9C2DE, "6": 0xF623D08D, "3": 0xFA24422A, "1": 0x0C5C7DD9}
    for i, (digit, point) in enumerate(zip("89631139", (
        (139, 122), (139, 89), (139, 55), (48, 55), (48, 55), (139, 55), (139, 122), (188, 138),
    ), strict=True)):
        x = 37 + i * 24
        steps.append((f"digit {i + 1}", (x, 86, x + 14, 107), digits[digit], point))
    steps.extend([
        ("1234 DP offer", (14, 258, 233, 283), 0x39FCE3D3, "A"),
        ("acquired", (15, 266, 233, 277), 0xB9A94CDB, "A"),
        ("empty balance", (178, 199, 248, 211), 0xBFB8C098, None),
        ("leave keypad", (166, 304, 210, 356), 0xE6DBE25A, (236, 173)),
        ("back in menu", HELP, 0xEC7466A4, None),
        ("save complete", (13, 264, 240, 290), 0xDF07AC16, None),
    ])
    moved = 0

    def inspect(user, hwnd, image):
        nonlocal moved
        name, box, expected, button = steps[0]
        if time.monotonic() - moved < (2.5 if name == "save complete" else 0.7):
            return
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")
        if zlib.crc32(screen.crop(box).tobytes()) != expected:
            return
        if name == "1234 DP offer":
            expect("dragon title", zlib.crc32(screen.crop((46, 5, 199, 18)).tobytes()), 0x613BECC3)
        if isinstance(button, tuple):
            tap_screen(user, hwnd, *button)
        elif button:
            press(user, hwnd, button, 0.12, keys=BUTTONS)
        moved = time.monotonic()
        steps.pop(0)
        if not steps:
            return True

    if not run_window(root, 150, inspect):
        raise SystemExit(f"password machine timed out at {steps[0][0]}")


def check_saved(output):
    before, after = (output[p:p + PROFILE_SIZE] for p in PROFILES)
    expect("profile CRC", zlib.crc32(after[:-4]), struct.unpack_from("<I", after, PROFILE_SIZE - 4)[0])
    expect("starting DP", struct.unpack_from("<I", before, DUEL_POINTS)[0], 1234)
    expect("remaining DP", struct.unpack_from("<I", after, DUEL_POINTS)[0], 0)
    collection = bytearray(before[COLLECTION:COLLECTION + COLLECTION_SIZE])
    expect("no initial copy", collection[245 // 2] >> 4, 0)
    expect("previously acquired", collection[FLAGS + 245], 1)
    collection[245 // 2] |= 0x10
    collection[FLAGS + 245] |= 0x22
    collection[FLAGS] |= 2  # The picture flag also changes at index zero.
    expect("saved collection", after[COLLECTION:COLLECTION + COLLECTION_SIZE] == collection, True)


def melonds(emulator, link, edited):
    from check_melonds_exchange import field_session
    from check_melonds_purchase import BUTTONS
    from check_melonds_shop import start

    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    save = bytearray(start(link, deck, salida=True, pack_total=50, balance=1234, structure_deck=1))
    save[PROFILES[1] + COLLECTION + FLAGS + 245] |= 1
    end = PROFILES[1] + PROFILE_SIZE - 4
    struct.pack_into("<I", save, end, zlib.crc32(save[PROFILES[1]:end]))
    with field_session(emulator, link, save, trade=True, resume=True, keys=BUTTONS, rom=edited) as (_, root, path):
        play(root)
        check_saved(path.read_bytes())
    print("Password machine melonDS OK: 1234 DP offer, zero remaining and one saved copy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path, help="original build providing the code and baseline ROM")
    parser.add_argument("edited", type=Path, help="PAC ROM with internal ID 245 priced at 1234 DP")
    parser.add_argument("--melonds", type=Path, help="also play the edited ROM in Windows melonDS 1.1")
    args = parser.parse_args()
    check(args.link, args.edited)
    if args.melonds:
        melonds(args.melonds, args.link, args.edited)
