"""Check password access and prices through overlay 11, the keypad and the saved collection."""

import argparse
import struct
import time
import zlib
from pathlib import Path

import pac
from card_text import LANGUAGES
from check_display_cells import ARGS, SOURCE, Machine, expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_shift import overlays
from check_story_dp import DUEL_POINTS, PROFILE_SIZE
from check_story_save import DIR_SIZE, DIRECTORIES, PROFILES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

DRAGON = 0x0FA7
ELF = 0x0FA8
PASSWORDS = {DRAGON: 0x89631139, ELF: 0x15025844}  # Eight keypad nibbles
COSTS = "card_pwcost.bin"
HOOKS = (
    "File_Load", "Heap_Free", "G2S_GetBG0ScrPtr", "G2S_GetBG1ScrPtr", "Touch_Init", "func_02034b80",
    "Password_SetupMessage", "Password_ShowCard", "Password_SetPreviewVisible",
)


class PasswordMachine(Machine):
    def __init__(self, link, rom, *, hooks=HOOKS):
        super().__init__(link, duel=False, hooks=hooks)
        start, size = overlays(rom)["ov011"][1:3]
        code = (link / "build/arm9_ov011.bin").read_bytes()
        expect("password overlay size", len(code), size)
        self.cpu.mem_write(start, code)
        self.cpu.mem_map(0x04001000, 0x1000)
        self.cpu.mem_map(0x05000000, 0x1000)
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
            self.cost_reads += int(self.loaded == COSTS)
            result = 0x02340000
            cpu.mem_write(result, self.cards[self.loaded])
        elif name == "Heap_Free":
            expect("free file buffer", target, 0x02340000)
            self.loaded = None
        elif name == "G2S_GetBG0ScrPtr":
            result = 0x02350000
        elif name == "G2S_GetBG1ScrPtr":
            result = 0x02351000
        elif name == "Password_SetupMessage":
            self.events.append((arg, message))
            self.store(target + 8, arg)
            self.store(target + 0x10, message)
        elif name == "Password_ShowCard":
            self.store(target + 8, arg)
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def prepare(self, cid, price, dp, *, count=0, lists=1, locked=False, acquired=False,
                limit=9, reserve=0, default_no=False):
        profile = self.addr["gSaveProfile"]
        state = self.addr["gPasswordState"]
        dialog = self.addr["gPasswordDialog"]
        picture = self.addr["gPasswordPreview"]
        dirty = self.addr["gGameState"] + 0x34
        self.cpu.mem_write(profile, bytes(PROFILE_SIZE))
        self.cpu.mem_write(dialog, bytes(state + 0x84 - dialog))
        self.events.clear()
        self.cost_reads = 0
        self.store(dirty, 0)
        self.store(profile + DUEL_POINTS, dp)
        self.store(profile + 0x23A8, lists)
        if acquired:
            self.call("Card_SetFlag", cid, 0, 1)
        self.call("Card_SetOwnedCount", cid, count)
        self.store(state + 0x18, PASSWORDS[cid])
        self.call("Password_Submit", state, thumb=False)
        expect("released tables", self.loaded, None)
        expect("password CID", self.word(state + 0x20), cid)
        expect("cost table reads", self.cost_reads, int(not locked))
        expect("price", self.word(state), price)
        expect("waiting", self.word(state + 0x28), 1)

        # Finish the waiting animation, then run the actual decision and dialog setup.
        self.store(picture + 4, 0x181)
        self.store(dialog + 0xC, 2)
        self.store(dialog + 0x24, 1)
        self.call("Password_UpdateKeypad", state, thumb=False)
        expect("decision", self.word(state + 0x28), 2)
        choice = (1, 9)
        if count >= limit:
            choice = (0, 13)
        elif not price:
            choice = (0, 11)
        elif dp < price + reserve:
            choice = (0, 10)
        expect("wait and purchase dialogs", self.events, [(2, 2), choice])
        initial = int(default_no) if choice == (1, 9) else int(choice == (0, 10))
        expect("initial choice", self.word(dialog + 0x18), initial)
        expect("no early debit", self.word(profile + DUEL_POINTS), dp)
        return choice

    def buy(self, cid, price, dp, *, count=0, lists=1, cancel=False, locked=False, acquired=False,
            limit=9, reserve=0):
        choice = self.prepare(cid, price, dp, count=count, lists=lists, locked=locked, acquired=acquired,
                              limit=limit, reserve=reserve)
        dialog = self.addr["gPasswordDialog"]
        profile = self.addr["gSaveProfile"]
        dirty = self.addr["gGameState"] + 0x34
        # A confirms or dismisses a refusal. B backs out of the offer.
        self.store(dialog + 0xC, 1)
        self.store(dialog + 0x24, 8)
        self.store(self.addr["gDuelSetup"] + 0x54, 2 if cancel else 1)
        self.call("Password_UpdateDialog", dialog, thumb=False)
        bought = int(choice == (1, 9) and not cancel)
        expect("balance", self.word(profile + DUEL_POINTS), dp - bought * price)
        expect("copies", self.call("Card_GetOwnedCount", cid), count + bought)
        expect("password flag", self.call("Card_TestFlag", cid, 5), bought)
        expect("save request", self.word(dirty), bought)
        expect("acquired flag", self.call("Card_WasAcquired", cid), int(acquired or bought))


def check_palette(machine, magenta):
    dialog = machine.addr["gPasswordDialog"]
    before = machine.cpu.mem_read(dialog, 0x2C)
    colors = (0x3C1F, 0x7C1F) if magenta else (0x3DE0, 0x7FE0)
    palette = 0x05000600
    guard = b"\xA5" * 512
    machine.cpu.mem_map(0x05000000, 0x1000)
    for bank in (3, 5):
        for closing in (0, 1):
            for frame in range(64):
                machine.cpu.mem_write(machine.addr["gGameState"] + 0x38, struct.pack("<I", frame))
                machine.cpu.mem_write(palette, guard)
                machine.call("Password_UpdateButtonPalette", dialog, bank, closing, thumb=False)
                phase = 0 if closing else 16 - abs(16 - frame % 32)
                expected = bytearray(guard)
                for index, color in enumerate(colors, 1):
                    value = 0
                    for shift in (0, 5, 10):
                        channel = (color >> shift) & 31
                        value |= ((channel * (16 - phase) + 31 * phase) // 16) << shift
                    struct.pack_into("<H", expected, bank * 32 + index * 2, value)
                expect(f"palette {bank}, closing {closing}, frame {frame}", machine.cpu.mem_read(palette, 512), expected)
                expect("unchanged dialog", machine.cpu.mem_read(dialog, 0x2C), before)
    print(f"Password palette ARM OK: {colors[0]:04X}/{colors[1]:04X}, two cycles, closing and guards")


def check_cursor(link, offset, magenta=False):
    machine = Machine(link, duel=False, hooks=["Heap_Alloc"])
    machine.cpu.mem_write(machine.addr["func_ov011_02141700"], (link / "build/arm9_ov011.bin").read_bytes())
    check_palette(machine, magenta)
    buffer = machine.allocation = 0x023C0000
    machine.call("Display_AllocBuffers", 2)
    expect("sub-screen buffer", machine.events, [("alloc", 0xA4C, 4, 1)])
    dialog = machine.addr["gPasswordDialog"]
    touch = machine.addr["gTouch"]
    controls = buffer + 0x400

    def draw(kind, choice, *, phase=1, blink=False, point=None):
        # A dialog of height 64 with buttonY 52 draws at row 108.
        state = struct.pack("<10IHH", 0, 0, kind, phase, 0, 0, choice, 64, 52, 8, blink, 0)
        machine.cpu.mem_write(dialog, state)
        machine.cpu.mem_write(touch, bytes(0x3C))
        if point is not None:
            machine.cpu.mem_write(touch, struct.pack("<ii", *point))
            machine.cpu.mem_write(touch + 0x24, struct.pack("<I", 1))
        machine.call("Display_ClearSprites", 2)
        machine.cpu.mem_write(controls, b"\xCC" * 72)
        expect("draw controls", machine.call("Password_DrawDialogControls", dialog, thumb=False), 1)
        expect("unchanged dialog", machine.cpu.mem_read(dialog, len(state)) == state, True)
        buttons = [(107, 80)] if kind == 0 else [(43, 80), (171, 96)]
        if choice:
            buttons.reverse()
        if phase != 1 or kind == 2:
            buttons = []
        expected = []
        if buttons and point is None and not blink:
            x = buttons[0][0]
            y = 107 + (offset if kind == 1 else 0)
            expected.extend([(0x8000 | y, 0x8000 | (x - 1), 0x3070),
                             (0x8000 | y, 0x8000 | (x + 15), 0x3072),
                             (0x8000 | y, 0x9000 | (x + 27), 0x3070)])
        for x, tile in buttons:
            if point and x <= point[0] <= x + 42 and 108 <= point[1] <= 132:
                tile += 8
            expected.append((0x4000 | 108, 0xC000 | x, 0x2400 | tile))
        count = len(expected)
        expect("count and bucket head", struct.unpack("<Hh", machine.cpu.mem_read(buffer + 0xA00, 4)),
               (count, count - 1))
        for i, attrs in enumerate(expected):
            actual = struct.unpack("<4HhH", machine.cpu.mem_read(controls + i * 12, 12))
            expect(f"sprite {i}", actual, (*attrs, 0xCCCC, i - 1, 0xCCCC))
        expect("next sprite", machine.cpu.mem_read(controls + count * 12, 12) == b"\xCC" * 12, True)

    for kind, choice, left in ((0, 0, 107), (1, 0, 43), (1, 1, 171)):
        draw(kind, choice)
        draw(kind, choice, blink=True)
        for dx, y in ((0, 108), (42, 132), (-1, 108), (43, 108), (0, 107), (0, 133)):
            draw(kind, choice, point=(left + dx, y))
    draw(1, 0, phase=0)
    draw(1, 0, phase=2)
    draw(2, 0)
    print(f"Password cursor ARM OK: Yes/No offset {offset}, OK, blink, pressed edges and inactive phases")


def check_choice(link, default_no, rom):
    machine = PasswordMachine(link, rom.read_bytes())
    dialog = machine.addr["gPasswordDialog"]
    profile = machine.addr["gSaveProfile"]
    buttons = machine.addr["gDuelSetup"] + 0x54
    touch = machine.addr["gTouch"]
    dirty = machine.addr["gGameState"] + 0x34

    def offer():
        machine.cpu.mem_write(touch, bytes(0x3C))
        machine.store(buttons, 0)
        choice = machine.prepare(DRAGON, 1000, 1000, acquired=True, default_no=default_no)
        expect("affordable offer", choice, (1, 9))
        # Supply the layout normally filled in by the intercepted message renderer.
        machine.store(dialog + 0x1C, 64)
        machine.store(dialog + 0x20, 52)
        machine.store(dialog + 0xC, 1)
        machine.store(dialog + 0x24, 8)
        return machine.cpu.mem_read(profile + COLLECTION, COLLECTION_SIZE)

    def update(keys=0):
        machine.store(buttons, keys)
        return machine.call("Password_UpdateDialog", dialog, thumb=False)

    def check(before, bought, phase, tick):
        expect("offer result", machine.word(dialog), int(bought))
        expect("phase and tick", (machine.word(dialog + 0xC), machine.word(dialog + 0x24)), (phase, tick))
        expect("listed price", machine.word(machine.addr["gPasswordState"]), 1000)
        expect("balance", machine.word(profile + DUEL_POINTS), 0 if bought else 1000)
        expect("owned", machine.call("Card_GetOwnedCount", DRAGON), int(bought))
        expect("save request", machine.word(dirty), int(bought))
        if not bought:
            expect("untouched collection", machine.cpu.mem_read(profile + COLLECTION, COLLECTION_SIZE) == before, True)

    for direction in (0, 0x10, 0x20):
        before = offer()
        if direction:
            update(direction)
            check(before, False, 1, 8)
        no = default_no ^ bool(direction)
        expect("highlight", machine.word(dialog + 0x18), int(no))
        update(1)
        check(before, not no, 1, 40)
        # Repeated A during the blink must not debit or add a second copy.
        update(1)
        check(before, not no, 1, 39)
        for _ in range(38):
            expect("still closing", update(), 0)
        expect("return or acquisition notice", update(), int(no))
        expect("acquired message", machine.events[2:], [] if no else [(0, 12)])
    before = offer()
    update(2)
    check(before, False, 2, 8)

    # buttonY + (192 - height) / 2 - 6 gives y=110 for this layout.
    for left, no in ((43, False), (171, True)):
        for dx, dy, inside in ((0, 0, True), (41, 23, True), (-1, 0, False),
                               (42, 0, False), (0, -1, False), (0, 24, False)):
            before = offer()
            machine.cpu.mem_write(touch, struct.pack("<ii", left + dx, 110 + dy))
            update()
            check(before, False, 1, 8)
            expect("touch target", machine.word(dialog + 0x14), int(inside))
            machine.store(touch + 0x30, 1)
            update()
            check(before, inside and not no, 1, 40 if inside else 8)
    for dp, count, reason in ((999, 0, 10), (1000, 9, 13)):
        expect("unchanged refusal", machine.prepare(DRAGON, 1000, dp, count=count, acquired=True,
                                                   default_no=default_no), (0, reason))
    print(f"Password choice ARM OK: default No={default_no}, A/B, arrows, touch edges, closing and refusals")


def check_keypad(machine):
    state = machine.addr["gPasswordState"]
    touch = machine.addr["gTouch"]
    rects = machine.addr["gPasswordKeyRects"]

    def call(name, *args):
        return machine.call("Password_" + name, state, *args, thumb=False)

    machine.cpu.mem_write(state, bytes(0x8C))
    machine.cpu.mem_write(touch, bytes(0x3C))
    # Exit, arrows, Submit, Clear, 0 to 9. Action IDs differ from cursor key IDs.
    for i in range(15):
        rect = rects + 12 * i
        x, y, width, height = struct.unpack("<4H", machine.cpu.mem_read(rect, 8))
        for dx, dy, inside in ((0, 0, 1), (width - 1, height - 1, 1), (-1, 0, 0),
                               (0, -1, 0), (width, 0, 0), (0, height, 0)):
            for offset, flag, test in ((0, 0x24, "IsTouchInside"), (0x18, 0x30, "WasReleasedInside")):
                machine.cpu.mem_write(touch + offset, struct.pack("<ii", x + dx, y + dy))
                machine.store(touch + flag, 1)
                expect(f"{test} key {i} at {dx}, {dy}", call(test, rect), inside)
        machine.cpu.mem_write(touch, struct.pack("<ii", x, y))
        machine.cpu.mem_write(touch + 0x18, struct.pack("<ii", x, y))
        expect("key release", call("WasKeyReleased"), int(i != 0))
        if i:
            call("UpdateTouchCursor")
            expect(f"key {i} action", call("GetKeyAction", call("GetCursorKey")), i)
    machine.cpu.mem_write(touch, bytes(0x3C))
    call("ApplyAction", 4)
    expect("clear", (machine.word(state + 0x18), machine.word(state + 0x1C)), (0xFFFFFFFF, 7))
    call("ApplyAction", 3)
    expect("reject empty password", machine.word(state + 0x28), 0)
    for digit in "89631139":
        call("ApplyAction", 5 + int(digit))
    expect("assembled digits", machine.word(state + 0x18), PASSWORDS[DRAGON])


class MessageMachine(PasswordMachine):
    """Run the actual dialog, GAME lookup and formatter up to the drawing calls."""

    def __init__(self, link, rom):
        super().__init__(link, rom, hooks=(
            "G2S_GetBG0ScrPtr", "G2S_GetBG1ScrPtr", "G2S_GetBG0CharPtr", "Touch_Init",
            "TextPage_DrawOutlined", "File_Load", "File_Free", "Display_LoadGraphics",
        ))

    def hook(self, cpu, pc, size, name):
        if name in ("G2S_GetBG0ScrPtr", "G2S_GetBG1ScrPtr", "Touch_Init"):
            return super().hook(cpu, pc, size, name)
        if name == "TextPage_DrawOutlined":
            text = bytes(cpu.mem_read(cpu.reg_read(ARGS[1]), 256))
            self.events.append(text.split(b"\0", 1)[0])
        cpu.reg_write(ARGS[0], 0x02352000 if name == "G2S_GetBG0CharPtr" else 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def check_amounts(self, reserve):
        state = self.addr["gPasswordState"]
        dialog = self.addr["gPasswordDialog"]
        balance = self.addr["gSaveProfile"] + DUEL_POINTS
        for lang in LANGUAGES:
            index = self.cards[f"game_indx_{lang}.bin"]
            text = self.cards[f"game_text_{lang}.bin"]
            if len(index) > 0x10000 or len(text) > 0x80000:
                raise SystemExit("GAME tables exceed test workspace")
            self.cpu.mem_write(0x02360000, index)
            self.cpu.mem_write(0x02370000, text)
            self.store(SOURCE + 0x1C, 0x02360000)
            self.store(SOURCE + 0x20, 0x02370000)
            for price in (150, 1000, 65535):
                required = price + reserve
                for dp, row, amount in ((required - 1, 450, required), (required, 449, price)):
                    start, end = struct.unpack_from("<2I", index, 4 * row)
                    template = text[start:end].split(b"\0", 1)[0]
                    expect(f"GAME {row} amount", template.count(b"%d"), 1)
                    expected = template.replace(b"%d", str(amount).encode())
                    self.store(state, price)
                    self.store(balance, dp)
                    self.events.clear()
                    self.call("Password_OpenDialog", dialog, 0, thumb=False)
                    expect(f"{lang} GAME {row} at {dp} DP", self.events, [expected])
                    expect("listed price", self.word(state), price)
                    expect("no debit on display", self.word(balance), dp)


def check_reserve(link, reserve, rom):
    data = rom.read_bytes()
    MessageMachine(link, data).check_amounts(reserve)
    machine = PasswordMachine(link, data)
    dialog = machine.addr["gPasswordDialog"]
    for screen in (0x02350000, 0x02351000):
        machine.cpu.mem_write(screen, b"\xAA" * 0x401)
    for cid, price in ((DRAGON, 1000), (ELF, 150)):
        for dp in (price - 1, price, price + 1, price + 2, 9999999):
            machine.buy(cid, price, dp, acquired=True, reserve=reserve)
        machine.buy(cid, price, price + reserve, cancel=True, acquired=True, reserve=reserve)
        machine.buy(cid, price, 0, count=9, acquired=True, reserve=reserve)
        machine.buy(cid, 0, 0, lists=0, locked=True, reserve=reserve)
    for screen in (0x02350000, 0x02351000):
        expect("dialog tile map", machine.cpu.mem_read(screen, 0x401) == bytes(0x400) + b"\xAA", True)
    machine.store(0x04001000, 0xA5A51FFF)
    machine.store(0x04001010, 0x12345678)
    machine.store(0x04001014, 0x87654321)
    expect("closed", machine.call("Password_CloseDialog", dialog, thumb=False), 1)
    expect("disable only BG0 and BG1", machine.word(0x04001000), 0xA5A51CFF)
    expect("reset scroll", machine.cpu.mem_read(0x04001010, 8) == bytes(8), True)
    print(f"Password dialog ARM OK: {reserve} DP reserve, localized prices and balances, refusal priority and cleanup")


def check_limit(link, limit, rom):
    machine = PasswordMachine(link, rom.read_bytes())
    check_keypad(machine)
    for cid, price in ((DRAGON, 1000), (ELF, 150)):
        for count in sorted({0, limit - 1, limit, min(9, limit + 1), 9}):
            machine.buy(cid, price, price, count=count, acquired=True, limit=limit)
        machine.buy(cid, price, price, count=limit - 1, cancel=True, acquired=True, limit=limit)
        machine.buy(cid, price, price - 1, count=limit - 1, acquired=True, limit=limit)
        machine.buy(cid, price, price - 1, count=limit, acquired=True, limit=limit)
        machine.buy(cid, 0, 0, count=limit, lists=0, locked=True, limit=limit)
    print(f"Password machine ARM OK: 15 touch rectangles, digit entry, copy limit {limit}, cancellation and refusal")


def check(link, edited, *, zero=False):
    base = PasswordMachine(link, (link / "yugioh2011_eur.nds").read_bytes())
    changed = PasswordMachine(link, edited.read_bytes())
    costs = bytearray(base.cards[COSTS])
    expect("original price", struct.unpack_from("<H", costs, 245 * 2)[0], 1000)
    new_price = 0 if zero else 1234
    struct.pack_into("<H", costs, 245 * 2, new_price)
    expect("only the chosen price differs in bin2", changed.cards == {**base.cards, COSTS: costs}, True)
    for machine, price in ((base, 1000), (changed, new_price)):
        if price:
            for dp in sorted({price, price - 1, 1233, 1234}):
                machine.buy(DRAGON, price, dp)
            machine.buy(DRAGON, price, price, cancel=True)
        else:
            # An accessible zero-cost card reads the price. A locked one skips the lookup.
            machine.buy(DRAGON, 0, 0)
            machine.buy(DRAGON, 0, 1234)
            machine.buy(DRAGON, 0, 1234, lists=0, locked=True)
        machine.buy(DRAGON, price, price, count=9)
        machine.buy(ELF, 150, 1234)
        # List 32 unlocks the dragon alone. List 1 above covers both cards.
        machine.buy(DRAGON, price, 1234, lists=1 << 31)
        machine.buy(ELF, 0, 1234, lists=1 << 31, locked=True)
    print(f"Password machine ARM OK: 1000 -> {new_price} DP, refusal, cancellation, copy limit and 150 DP control")


def check_access(link, restricted):
    machine = PasswordMachine(link, (link / "yugioh2011_eur.nds").read_bytes())
    # Blue-Eyes appears in lists 1 and 32. Mystical Elf only appears in list 1.
    for cid, price, eligible in ((DRAGON, 1000, (1, 32)), (ELF, 150, (1,))):
        for number in (1, 2, 31, 32):
            locked = restricted or number not in eligible
            machine.buy(cid, 0 if locked else price, price, lists=1 << (number - 1), locked=locked)
        machine.buy(cid, 0, price, lists=0, locked=True)
        machine.buy(cid, price, price, lists=0, acquired=True)
        machine.buy(cid, price, price - 1, lists=0, acquired=True)
        machine.buy(cid, price, price, lists=1 << 31, acquired=True)
    print("Password access ARM OK: both list slots, adjacent lists, acquired cards and DP limits")


def cursor_visible(screen, no, offset, magenta=False):
    # Sample all three pieces at both edges. Ignore the text between them.
    cyan = (0, 251, 251)
    edges = [283 + offset, 306 + offset]
    for right in (False, True):
        for x in (49, 64, 78):
            rows = [y for y in range(283, 310) if screen.getpixel((x + 128 * right, y)) == cyan]
            if rows != (edges if right == no else []):
                return False
    # The outer edge stays cyan. Check the pulsing inner stripe at any
    # non-white phase, since both palettes reach white at the midpoint.
    stripe = {screen.getpixel((x + 128 * no, y + offset)) for x in (49, 64, 78) for y in (284, 305)}
    for phase in range(16):
        low = 31 * phase // 16
        high = 15 + phase
        channels = (31, low, high) if magenta else (low, high, high)
        if stripe == {tuple((c << 3) | (c >> 3) for c in channels)}:
            return True
    return False


def play(root, case, *, toggle=False, cursor_y=None, magenta=False):
    from check_melonds_exchange import STEPS, STORY, press
    from check_melonds_purchase import BUTTONS, HELP
    from check_melonds_shop import hold_screen
    from check_melonds_title import HEIGHT, WIDTH, run_window

    balance = (178, 199, 248, 211)
    initial = 0xAA515C42 if case == "short" else 0x1DC0C8AD
    if case in ("original", "restricted", "known", "limit", "cancel", "notice", "reserve", "accept", "decline"):
        initial = 0xB05DCBAD  # Unedited 1,000 DP price and exact balance.
    if case == "surplus":
        initial = 0x1E6B1887  # 1001 DP
    remaining = 0xBFB8C098 if case in ("buy", "original", "known", "accept") else initial
    if case == "surplus":
        remaining = 0x118E13B2  # 1 DP
    steps = [
        *STEPS[:3],
        ("Story", STORY, STEPS[4][2], "Down"),
        ("Duelist Menu", (55, 197, 196, 211), 0x738047C9, "A"),
        ("deck", HELP, 0x3B6241BA, "Down"),
        ("turbo deck", HELP, 0xB6134BEB, "Down"),
        ("Get Cards", HELP, 0x5763B792, "Down"),
        ("Card List", HELP, 0xE03CB2ED, "Down"),
        ("Password", HELP, 0xEC7466A4, "A"),
        ("starting DP", balance, initial, (93, 122)),
    ]
    # Wait for each entered digit before tapping the next button.
    digits = {"8": 0x01AF6B53, "9": 0xB8F9C2DE, "6": 0xF623D08D, "3": 0xFA24422A, "1": 0x0C5C7DD9}
    for i, (digit, point) in enumerate(zip("89631139", (
        (139, 122), (139, 89), (139, 55), (48, 55), (48, 55), (139, 55), (139, 122), (188, 138),
    ), strict=True)):
        x = 37 + i * 24
        steps.append((f"digit {i + 1}", (x, 86, x + 14, 107), digits[digit], point))
    if case in ("short", "reserve"):
        # Message 450 prints the required balance, including the reserve.
        refusal = 0x491DA81C if case == "reserve" else 0x9899383C
        steps.append(("insufficient DP", (14, 258, 233, 283), refusal, "A"))
    elif case == "notice":
        steps.append(("copy limit", (14, 258, 233, 283), 0x5CBD6962, "A"))
    elif case == "limit":
        steps.append(("copy limit", (14, 258, 233, 283), 0xBB3BFF03, "A"))
    elif case in ("cancel", "decline", "accept"):
        offer = (14, 258, 233, 283)
        if toggle:
            steps.append(("offer", offer, 0xD578E1F4, "Right"))
        steps.append(("offer", offer, 0xD578E1F4, "B" if case == "cancel" else "A"))
        if case == "accept":
            steps.append(("acquired", (15, 266, 233, 277), 0xB9A94CDB, "A"))
    elif case in ("zero", "restricted"):
        steps.append(("unavailable", (14, 258, 233, 283), 0x2520C4C6, "A"))
    else:
        offer = 0x39FCE3D3 if case == "buy" else 0xD578E1F4
        steps.extend([
            ("offer", (14, 258, 233, 283), offer, "A"),
            ("acquired", (15, 266, 233, 277), 0xB9A94CDB, "A"),
        ])
    steps.extend([
        ("remaining DP", balance, remaining, None),
        ("leave keypad", (166, 304, 210, 356), 0xE6DBE25A, (236, 173)),
        ("back in menu", HELP, 0xEC7466A4, None),
        ("save complete", (13, 264, 240, 290), 0xDF07AC16, None),
    ])
    moved = 0
    last_tap = None
    retried = False

    def inspect(user, hwnd, image):
        nonlocal moved, last_tap, retried
        name, box, expected, button = steps[0]
        elapsed = time.monotonic() - moved
        if moved and elapsed > 25:
            raise SystemExit(f"password machine stalled at {name}")
        # A second Down can be lost while the menu scrolls to the next item.
        menu = name in ("deck", "turbo deck", "Get Cards", "Card List", "Password")
        if elapsed < (2.5 if name == "save complete" else 0.92 if menu else 0.7):
            return
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")
        actual = zlib.crc32(screen.crop(box).tobytes())
        if actual != expected:
            # Retry a missed tap once, only while this digit still shows the empty dash.
            if name.startswith("digit ") and actual == 0x7B3FE6AF and elapsed > 4 and not retried:
                with hold_screen(user, hwnd, *last_tap):
                    time.sleep(0.20)
                retried = True
            return
        # The menu label can appear before the transition starts accepting input.
        if name in ("Continue", "Story", "Duelist Menu", "Password", "starting DP"):
            time.sleep(1.3)
        if name == "offer" and cursor_y is not None:
            no = (case == "decline") ^ (button == "Right")
            if not cursor_visible(screen, no, cursor_y, magenta):
                return
        if name == "unavailable":
            for x in range(37, 206, 24):
                expect("masked digit", zlib.crc32(screen.crop((x, 86, x + 14, 107)).tobytes()), 0x5E8E3B7A)
        if name in ("offer", "insufficient DP"):
            expect("dragon title", zlib.crc32(screen.crop((46, 5, 199, 18)).tobytes()), 0x613BECC3)
        if isinstance(button, tuple):
            last_tap = button
            retried = False
            with hold_screen(user, hwnd, *button):
                time.sleep(0.20)
        elif button:
            press(user, hwnd, button, 0.12, keys=BUTTONS)
        moved = time.monotonic()
        steps.pop(0)
        if not steps:
            return True

    if not run_window(root, 150, inspect):
        raise SystemExit(f"password machine timed out at {steps[0][0]}")


def check_saved(cart, output, balance, bought, *, remaining=0, acquired=True, list_unlocked=False, count=0):
    from check_melonds_menu_save import check_save

    # Continue writes profile 0. Only a completed purchase should then publish profile 1.
    menu = bytearray(output)
    if bought:
        for offset, size in ((DIRECTORIES[1], DIR_SIZE), (PROFILES[1], PROFILE_SIZE)):
            menu[offset:offset + size] = cart.backup[offset:offset + size]
        word, = struct.unpack_from("<I", output, DIRECTORIES[1] + 4)
        expect("purchase generation and slots", (word >> 20 & 15, word >> 24 & 1, word >> 27 & 1), (3, 1, 1))
    check_save(cart.backup, menu)
    before = output[PROFILES[0]:PROFILES[0] + PROFILE_SIZE]
    expect("starting DP", struct.unpack_from("<I", before, DUEL_POINTS)[0], balance)
    start = PROFILES[1] + COLLECTION
    collection = bytearray(cart.backup[start:start + COLLECTION_SIZE])
    expect("initial collection", before[COLLECTION:COLLECTION + COLLECTION_SIZE] == collection, True)
    expect("initial copies", collection[245 // 2] >> 4, count)
    expect("previously acquired", collection[FLAGS + 245], int(acquired))
    if list_unlocked:
        expect("Blue-Eyes lists", struct.unpack_from("<I", before, 0x23A8)[0] & 0x80000001, 1 << 31)
    if bought:
        collection[245 // 2] = (collection[245 // 2] & 15) | ((count + 1) << 4)
        # First acquisition also sets the acquired and new-card flags.
        collection[FLAGS + 245] |= 0x22 if acquired else 0x2B
        collection[FLAGS] |= 2  # The picture flag also changes at index zero.

    cart.backup[:] = output
    cart.load_copy(int(bought), remaining if bought else balance, False, language=1, story_index=1)
    expect("reloaded collection", cart.cpu.mem_read(cart.profile + COLLECTION, COLLECTION_SIZE) == collection, True)


def melonds(emulator, link, edited, case, count=0, *, toggle=False, cursor_y=None, magenta=False):
    from check_melonds_exchange import field_session
    from check_melonds_purchase import BUTTONS
    from check_melonds_shop import start

    deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
    access = case in ("original", "restricted", "known")
    acquired = case not in ("original", "restricted")
    bought = case in ("buy", "original", "known", "surplus", "accept")
    remaining = int(case == "surplus")
    balance = 1000 if access or count else 1233 if case == "short" else 1234
    if case in ("reserve", "surplus", "accept", "decline"):
        balance = 1000 + remaining
    save = bytearray(start(link, deck, salida=True, pack_total=50, balance=balance, structure_deck=1))
    if count:
        offset = PROFILES[1] + COLLECTION + 245 // 2
        save[offset] = (save[offset] & 15) | (count << 4)
    if acquired:
        save[PROFILES[1] + COLLECTION + FLAGS + 245] |= 1
    if access:
        save[PROFILES[1] + 0x23AB] |= 0x80  # Card List 32, independent of shop availability.
    end = PROFILES[1] + PROFILE_SIZE - 4
    struct.pack_into("<I", save, end, zlib.crc32(save[PROFILES[1]:end]))
    with field_session(emulator, link, save, trade=True, resume=True, keys=BUTTONS, rom=edited) as (cart, root, path):
        play(root, case, toggle=toggle, cursor_y=cursor_y, magenta=magenta)
        check_saved(cart, path.read_bytes(), balance, bought, remaining=remaining,
                    acquired=acquired, list_unlocked=access, count=count)
    if bought:
        print(f"Password machine melonDS OK: {balance - remaining} DP offer, {remaining} remaining and one saved copy")
    else:
        reason = {"short": "insufficient DP", "reserve": "insufficient DP", "zero": "zero price",
                  "restricted": "not acquired",
                  "limit": "copy limit", "notice": "edited limit notice", "cancel": "cancelled offer",
                  "decline": "selected No"}[case]
        print(f"Password machine melonDS OK: {reason}, {balance} DP and collection unchanged")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path, help="link providing the code and ROM")
    parser.add_argument("edited", nargs="?", type=Path, help="PAC ROM with the edited price or the copy limit notice")
    parser.add_argument("--melonds", type=Path, help="also play the scenario in Windows melonDS 1.1")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--case", choices=("buy", "short", "zero"), default="buy",
                      help="exact balance, one DP short or an unavailable zero-priced card")
    mode.add_argument("--access", choices=("original", "restricted", "known"),
                      help="test original access or acquisition-only access before or after acquiring the card")
    mode.add_argument("--limit", type=int, choices=range(1, 10), help="expected password copy limit")
    mode.add_argument("--default-choice", choices=("yes", "no"), help="initial selection on an affordable offer")
    parser.add_argument("--cursor-y", type=int, choices=(0, 3), help="check the Yes/No cursor with --default-choice")
    parser.add_argument("--magenta", action="store_true", help="expect the edited password palette with --cursor-y")
    parser.add_argument("--toggle", action="store_true", help="press Right before A with --default-choice in melonDS")
    mode.add_argument("--reserve", type=int, choices=(0, 1), help="stock balance rule or a one-DP reserve")
    parser.add_argument("--surplus", action="store_true", help="use 1001 DP with --reserve 1 in melonDS")
    args = parser.parse_args()
    if args.surplus and (args.reserve != 1 or not args.melonds):
        parser.error("--surplus requires --reserve 1 and --melonds")
    if args.toggle and not (args.default_choice and args.melonds):
        parser.error("--toggle requires --default-choice and --melonds")
    if args.magenta and args.cursor_y is None:
        parser.error("--magenta requires --cursor-y")
    if args.cursor_y is not None and not args.default_choice:
        parser.error("--cursor-y requires --default-choice")
    if args.default_choice:
        if args.edited:
            parser.error("--default-choice uses the linked ROM without a PAC edit")
        rom = args.link / "yugioh2011_eur.nds"
        if args.cursor_y is not None:
            check_cursor(args.link, args.cursor_y, args.magenta)
        check_choice(args.link, args.default_choice == "no", rom)
    elif args.reserve is not None:
        if args.edited:
            parser.error("--reserve uses the linked ROM without a PAC edit")
        rom = args.link / "yugioh2011_eur.nds"
        check_reserve(args.link, args.reserve, rom)
    elif args.limit:
        rom = args.edited or args.link / "yugioh2011_eur.nds"
        check_limit(args.link, args.limit, rom)
    elif args.access:
        if args.edited:
            parser.error("--access uses the linked ROM without a PAC edit")
        check_access(args.link, args.access != "original")
        rom = args.link / "yugioh2011_eur.nds"
    else:
        if not args.edited:
            parser.error("provide a PAC ROM for the price check or select --access")
        check(args.link, args.edited, zero=args.case == "zero")
        rom = args.edited
    if args.melonds:
        if args.default_choice:
            decline = (args.default_choice == "no") ^ args.toggle
            case = "decline" if decline else "accept"
            melonds(args.melonds, args.link, rom, case, toggle=args.toggle, cursor_y=args.cursor_y,
                    magenta=args.magenta)
        elif args.reserve is not None:
            case = "surplus" if args.surplus else "reserve" if args.reserve else "known"
            melonds(args.melonds, args.link, rom, case)
        elif args.limit:
            # Keep the same three-copy save for the stock and reduced limits.
            refusal = "notice" if args.edited else "limit"
            melonds(args.melonds, args.link, rom, refusal if args.limit <= 3 else "cancel", count=3)
        else:
            melonds(args.melonds, args.link, rom, args.access or args.case)


if __name__ == "__main__":
    main()
