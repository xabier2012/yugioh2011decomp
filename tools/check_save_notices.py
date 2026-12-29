"""Run BYYP save notices with linked ARM9 code, isolated inputs and no cartridge writes."""

import argparse
import struct
import zlib
from pathlib import Path

import pac
from card_text import LANGUAGES
from check_display_cells import ARGS, RETURN, STACK, Machine, expect
from check_shift import check
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

IO = 0x04000000
BUTTONS = 0x02FFFFA8
LCDC = 0x06800000
SIZE = 0xA4000
MAPS = (0x06000000, 0x06200000)
RESETS = (
    "BG", "SubBG", "OBJ", "SubOBJ", "BGExtPltt", "OBJExtPltt",
    "SubBGExtPltt", "SubOBJExtPltt", "Tex", "TexPltt", "ClearImage",
)
BANKS = ("GX_SetBankForLCDC", "GX_DisableBankForLCDC", "GX_SetBankForBG", "GX_SetBankForSubBG")
HOOKS = (
    *(f"GX_ResetBankFor{name}" for name in RESETS), *BANKS,
    "GX_SetGraphicsMode", "GXS_SetGraphicsMode", "OS_SetIrqMask", "GX_DispOn",
    "GX_LoadBGPltt", "GXS_LoadBGPltt", "Heap_FreeGroup", "File_Load", "File_ReadPart",
    "TextPage_Draw", "OS_Sleep", "PM_GoSleepMode", "Touch_Update", "OS_WaitVBlankIntr",
    "Save_WriteSignature", "Save_InvalidateBackup", "func_02033b5c", "Link_Cleanup", "Task_RunFrame",
)


# First and last ink rows relative to the draw origin, and the CRC of the
# cropped palette indices between them. The same text must survive vertical moves.
WIFI_INK = (
    (0, 55, 0x9FB57E62), (2, 83, 0x4895CB51), (2, 67, 0x2E5334BF),
    (2, 67, 0x429BED99), (2, 95, 0xDEBB433D), (2, 109, 0xB5D8E4C2),
    (0, 62, 0x89EBDD04),
)


def wifi_ink(tiles, width, origin):
    """Measure visible pixels independently of the text renderer's pen position."""
    pitch = width * 8
    pixels = bytearray()
    for y in range(192):
        for x in range(width):
            offset = (y // 8 * width + x) * 32 + y % 8 * 4
            for pair in tiles[offset:offset + 4]:
                pixels.extend((pair & 15, pair >> 4))
    ink = [i for i, color in enumerate(pixels) if color]
    if not ink:
        raise SystemExit("empty Wi-Fi notice")
    left = min(i % pitch for i in ink)
    right = max(i % pitch for i in ink) + 1
    top, bottom = ink[0] // pitch, ink[-1] // pitch
    crop = b"".join(pixels[i * pitch + left:i * pitch + right] for i in range(top, bottom + 1))
    return left, top - origin, bottom - origin, zlib.crc32(crop)


class Notices(Machine):
    def __init__(self, root, members, fonts):
        super().__init__(root, duel=False, hooks=HOOKS)
        self.members = members
        self.fonts = fonts
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        for address, size in (
            (0x02FFF000, 0x1000), (IO + 0x1000, 0x1000), (0x05000000, 0x1000),
            (0x07000000, 0x1000), (LCDC, SIZE), *((site, 0x10000) for site in MAPS),
        ):
            self.cpu.mem_map(address, size)

    def half(self, site, value):
        self.cpu.mem_write(site, struct.pack("<H", value))

    def inputs(self, keys, closed=False):
        self.half(IO + 0x130, 0x3FF ^ keys)
        self.half(BUTTONS, 0x2C00 | (0x8000 if closed else 0))

    def controls(self):
        for swap in (0, 1):
            self.half(IO + 0x304, 0xD5A5 ^ (swap << 15))
            self.call("Display_SetScreenSwap", swap)
            check("screen swap", self.read16(IO + 0x304), 0x55A5 | (swap << 15))
        for sub, name in enumerate(("Display_SetMainBG1", "Display_SetSubBG1")):
            site = IO + (sub << 12) + 10
            for old, args, expected in (
                (0xFFFF, (0, 0, 0, 1, 0), 0x47),
                (0, (2, 1, 13, 9, 1), 0xADA4),
                (0x40, (3, 1, 31, 15, 1), 0xFFFC),
            ):
                self.half(site, old)
                self.half(site ^ 0x1000, 0xAA55)
                self.call(name, *args)
                check(name, self.read16(site), expected)
                check("other BG1", self.read16(site ^ 0x1000), 0xAA55)

    def read16(self, site):
        return int.from_bytes(self.cpu.mem_read(site, 2), "little")

    def read_part(self, path, dest, offset, length):
        name = bytes(self.cpu.mem_read(path, 32)).split(b"\0")[0].decode("ascii")
        if name.lower() in self.fonts:
            glyph = self.fonts[name.lower()][offset:offset + length]
            check("font read length", len(glyph), length)
            self.cpu.mem_write(dest, glyph)
            return
        if name == "bin2/GAME_Indx_#.bin":
            check("index read", length, 8)
            check("index alignment", offset % 4, 0)
            self.message = offset // 4
        elif name == "bin2/GAME_Text_#.bin":
            expect("text range", (offset, offset + length), self.range)
        else:
            raise SystemExit(f"unexpected save notice path {name}")
        member = name.split("/")[1].replace("#", self.letter).lower()
        data = self.members[member][offset:offset + length]
        check("read length", len(data), length)
        self.cpu.mem_write(dest, data)
        if "Indx" in name:
            self.range = struct.unpack("<II", data)
        else:
            self.text = data

    def hook(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        result = 0
        if name == "OS_SetIrqMask":
            self.irqs.append(a)
            cpu.mem_write(IO + 0x210, struct.pack("<I", a))
        elif name == "GX_SetGraphicsMode":
            self.modes.append((a, b, c))
        elif name == "GXS_SetGraphicsMode":
            self.modes.append((a,))
        elif name in BANKS:
            self.banks.append((name, 0 if name == BANKS[1] else a))
        elif name == "File_Load":
            path = bytes(cpu.mem_read(a, 32)).split(b"\0")[0]
            expect("font request", (path, b, c), (f"/font/fw_r{self.size}{self.size}l.bin".encode(), 4, 2))
            result = 0x02300000
            cpu.mem_write(result, self.fonts[path[1:].decode().lower()])
        elif name == "File_ReadPart":
            self.read_part(a, b, c, d)
        elif name in ("GX_LoadBGPltt", "GXS_LoadBGPltt"):
            expect(name, (b, c), (480, 32))
            self.palettes.append((name, bytes(cpu.mem_read(a, c))))
        elif name == "TextPage_Draw":
            check("text page", a, self.addr["gTextPage"])
            y, font = struct.unpack("<II", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 8))
            if not self.text or cpu.mem_read(b, len(self.text)) != self.text:
                raise SystemExit("message bytes differ")
            self.events.append((self.message, c, d, y, font))
            self.check_display()
            if self.message == 1614:
                # The LCDC clear is mapped separately from BG memory in Unicorn.
                cpu.mem_write(c, bytes(0x6000))
                return
        elif name == "Touch_Update":
            keys, touch, closed = self.frames.pop(0)
            check("lid", self.read16(BUTTONS) >> 15, int(closed))
            check("held keys", self.read16(self.addr["gDuelSetup"] + 0x52), keys)
            pressed = touch and not self.contact
            cpu.mem_write(self.addr["gTouch"] + 0x24, struct.pack("<III", touch, touch, pressed))
            self.contact = touch
            self.events.append("input")
        elif name == "OS_WaitVBlankIntr":
            self.events.append("wait")
            keys, _, closed = self.frames[0]
            self.inputs(keys, closed)
        elif name == "Task_RunFrame":
            self.events.append("tasks")
            if self.fatal:
                if self.events[-2:] == ["tasks", "tasks"]:
                    cpu.emu_stop()
                    return
            else:
                self.inputs(1)
        elif name == "Save_WriteSignature":
            self.events.append("signature")
            result = self.fail
        elif name == "Save_InvalidateBackup":
            self.events.append("invalidate")
        elif name == "func_02033b5c":
            self.events.append(("cue", a, b))
        elif name == "Link_Cleanup":
            self.events.append("cleanup")
        elif name == "OS_Sleep":
            self.events.append(("sleep", a))
        elif name == "PM_GoSleepMode":
            self.events.append(("lid", a, b, c))
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def check_display(self):
        cpu = self.cpu
        expect("VRAM banks", self.banks, list(zip(BANKS, (511, 0, 8, 4))))
        check("screen routing", self.read16(IO + 0x304), 0x55A5)
        expect("callbacks", struct.unpack("<4I", cpu.mem_read(self.addr["gGameState"] + 4, 16)), (0, 2, 3, 0))
        expect("brightness", cpu.mem_read(self.addr["data_020b910c"] + 0x24, 4), bytes(4))
        for dest, data in (
            (LCDC, bytes(SIZE)), (0x07000000, struct.pack("<I", 192) * 512), (0x05000000, bytes(2048)),
        ):
            if cpu.mem_read(dest, len(data)) != data:
                raise SystemExit(f"incorrect clear at {dest:#x}")
        width = 27 if self.size == 12 else 29
        for sub, address in enumerate(MAPS):
            base = IO + (sub << 12)
            check("visible planes and windows", self.read16(base) & 0xFF00, 0x200)
            check("BG1 control", self.read16(base + 10), 0x47)
            check("blending", self.read16(base + 80), 0)
            expect("scroll", cpu.mem_read(base + 16, 16), bytes(16))
            for row in range(24):
                tiles = struct.unpack("<32H", cpu.mem_read(address + 64 * row, 64))
                expect("tilemap", tiles, tuple(0xF000 + row * width + x if x < width else 0 for x in range(32)))
        check("sub display enabled", self.read16(IO + 0x1002) & 1, 1)
        gray = bytes(cpu.mem_read(self.addr["gTextGrayPalette"], 32))
        expect("palette transfers", self.palettes, [("GX_LoadBGPltt", gray), ("GXS_LoadBGPltt", gray)])
        expect("graphics modes", self.modes, [(1, 0, 0), (0,), (1, 0, 1), (0,)])
        expect("VBlank masks", self.irqs, [0x80, 0x81] * 2)
        self.irqs.clear()
        self.modes.clear()
        self.palettes.clear()
        self.banks.clear()

    def run(self, name, language, frames, expected, *, fail=False, fatal=False, held=0):
        cpu = self.cpu
        self.fail, self.fatal = fail, fatal
        self.frames = list(frames)
        self.contact = False
        self.events, self.banks, self.palettes = [], [], []
        self.irqs, self.modes = [], []
        self.letter = LANGUAGES[language]
        self.size = 12 if language == 6 else 14
        self.text = None
        cpu.mem_write(self.addr["gSaveProfile"] + 0x2438, struct.pack("<I", language << 8))
        cpu.mem_write(self.addr["gGameState"] + 4, struct.pack("<4I", 1, 2, 3, 4))
        cpu.mem_write(self.addr["gDuelSetup"] + 0x50, bytes(16))
        self.half(self.addr["gDuelSetup"] + 0x52, held)
        cpu.mem_write(self.addr["data_020b910c"] + 0x24, b"\xAA" * 4)
        for dest, size in ((LCDC, SIZE), (0x07000000, 2048), (0x05000000, 2048)):
            cpu.mem_write(dest, b"\xAA" * size)
        for sub, address in enumerate(MAPS):
            cpu.mem_write(IO + sub * 4096, b"\xFF" * 0x70)
            cpu.mem_write(address, bytes(2048))
        self.half(IO + 0x304, 0xD5A5)
        cpu.mem_write(IO + 0x210, struct.pack("<I", 0x81))
        self.half(IO + 0x1002, 0)
        if frames:
            self.inputs(frames[0][0], frames[0][2])
        else:
            self.inputs(held, True)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.emu_start(self.addr["SaveNotice_" + name] | 1, RETURN, count=1000000)
        if fatal:
            check("fatal loop", cpu.reg_read(UC_ARM_REG_PC), self.addr["Task_RunFrame"])
        else:
            check("return PC", cpu.reg_read(UC_ARM_REG_PC), RETURN)
            check("return value", cpu.reg_read(UC_ARM_REG_R0), 1)
            check("stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        expect(name, self.events, expected)
        if name.startswith("WaitForWifi"):
            _, dest, left, y, _ = expected[0]
            width = 27 if self.size == 12 else 29
            tiles = cpu.mem_read(dest, 0x6000)
            expect("Wi-Fi pixels", wifi_ink(tiles, width, y), (left, *WIFI_INK[language]))
            expect("clear beyond page", any(tiles[width * 24 * 32:]), False)
        expect("remaining input", self.frames, [])


def message(language, index, lines=3):
    size = 12 if language == 6 else 14
    return index, 0x06004000, 37 if language == 6 else 22, (192 - lines * size) // 2, size


def run(root, members, fonts, rows):
    m = Notices(root, members, fonts)
    m.controls()
    lid = ("lid", 12, 0, 0)
    halt = [("cue", 0x08F00004, 0), "cleanup", "tasks", "tasks"]
    for language in range(7):
        for name, index in (("HaltOnReadError", 801), ("HaltOnWriteError", 804)):
            m.run(name, language, [], [message(language, index), *halt], fatal=True)
        repair = [message(language, 806), ("sleep", 3000), "signature"]
        m.run("RecoverCorruptData", language, [], [*repair, message(language, 804), *halt], fail=True, fatal=True)
        m.run("RecoverCorruptData", language, [(0, 0, True), (1, 0, False)],
              [*repair, "invalidate", message(language, 805), "input", lid, "wait", "input"])
        m.run("WaitForWifiAcknowledgement", language,
              [(0, 1, True), (0, 1, True), (2, 0, False), (0, 0, False)],
              [message(language, 1614, 8), "input", "input", lid, "wait", "input", "wait", "input"])
        # A held on entry must be released and pressed again. The release
        # loop samples the keys a second time before waiting for VBlank.
        m.run("WaitForWifiAcknowledgement", language,
              [(1, 0, False), (0, 0, False), (1, 0, False), (1, 0, False), (0, 0, False)],
              [message(language, 1614, 8), "input", "wait", "input", "wait", "input", "input", "wait", "input"],
              held=1)
        short = message(language, 1614, rows)
        m.run("WaitForWifiButton", language, [], [short, lid, "tasks"])
        m.run("WaitForWifiButton", language, [], [short], held=1)
    print(f"{root} save notices OK: 7 languages, 56 paths, 8 register cases, Wi-Fi pixels ({rows} rows)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--wifi-rows", type=int, choices=range(3, 9), default=3, help="profile notice box height")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    members = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    fonts = {f"{folder.lower()}/{name}": blob for folder in ("font", "LCFont")
             for name, blob in pac.parse_pac(files[f"Data_arc_pac/{folder}.pac"])}
    for root in args.links:
        run(root, members, fonts, args.wifi_rows)
