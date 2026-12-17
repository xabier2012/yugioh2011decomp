"""Exercise the existing-profile New Game EX path in overlay 31."""

import struct
from types import SimpleNamespace

import bgtiles
import ntbg
from card_text import LANGUAGES
from check_shift import check
from check_title import TitleWarning, check_pulse, check_title
from check_turn_display import INPUT, localized_files
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

RESET = "func_ov031_0217cfb4"


class ExWarning(TitleWarning):
    """Run the localized file loader and both choices with a synthetic profile."""

    STUBS = tuple(name for name in TitleWarning.STUBS if name not in (
        "File_Load", "func_ov031_0217b734", "func_ov031_0217b640",
    )) + (
        "func_0208340c", "Display_AllocSprite",
        "func_ov031_021672c8", "func_ov031_021672d8", "func_ov031_02167644",
    )
    SPRITES = 0x023C0000

    def __init__(self, language, graphics, messages, releases):
        super().__init__(language, graphics, messages)
        self.releases = releases
        self.maps = []
        self.sprites = 0
        paths = ("/common/MojiWaku.LZ5bg", "/Common/YesNoButton_OBJ_#.LZ5bg", "/Common/Dialog_Cursor.LZ5bg")
        for i, path in enumerate(paths):
            letter = LANGUAGES[language]
            key = path.lower().replace("#", letter)
            if letter == "k" and "#" in path:
                if key in graphics:
                    raise SystemExit("unexpected Korean Yes/No buttons")
                key = path.lower().replace("#", "e")
            packed = graphics[key]
            raw = ntbg.decode(packed)
            if max(len(packed), len(raw)) > 0x4000:
                raise SystemExit(f"oversized title graphic {path}")
            self.maps.append((path, packed, raw, self.PANEL + i * 0x4000))

    def run(self, cpu, addresses, call, word, store, stylus):
        """Watch the complete story and profile through cancellation, confirmation and exit."""
        story, profile = addresses["gStorySave"], addresses["gSaveProfile"]
        request = addresses["gOverlayState"]
        original = bytearray([0xFF if stylus else 0x5A]) * 0x4AC
        original[0x163] = 0x80  # The title fixture enables EX with flag 11279.
        cpu.mem_write(story, bytes(original))
        saves, probes, writes, menu_writes = [], [], [], []
        before = None

        def trace(uc, pc, size, name):
            nonlocal before
            if name == RESET:
                check("EX reset caller", uc.reg_read(UC_ARM_REG_LR), addresses["Overlay31_RunThreeStages"] + 0xC8)
                check("EX exit stage", word(addresses["gDuelSetup"] + 0x64), 3)
                check("request before EX reset", word(request + 32), 0)
                if before is not None or uc.mem_read(story, len(original)) != original:
                    raise SystemExit("premature or repeated EX story reset")
                before = uc.mem_read(profile, 0x3338)
            elif name == "Save_SetVariable":
                saves.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)))
            else:
                probes.append(uc.reg_read(UC_ARM_REG_R0))

        def write(uc, access, addr, size, value, data):
            if before is None:
                menu_writes.append((addr - profile, size, value))
                return
            writes.append((addr, size, value))

        hooks = []
        try:
            for name in (RESET, "Save_SetVariable", "func_ov031_0217cfac"):
                pc = addresses[name]
                hooks.append(cpu.hook_add(UC_HOOK_CODE, trace, name, begin=pc, end=pc))
            for base, length in ((story, len(original)), (profile, 0x3338)):
                hooks.append(cpu.hook_add(UC_HOOK_MEM_WRITE, write, begin=base, end=base + length - 1))
            check_title(cpu, addresses, call, word, store, 1, 1, stylus, 1, warning=self)
        finally:
            for handle in hooks:
                cpu.hook_del(handle)

        if menu_writes != [(0x32E5, 1, 0xA5)] * 3:
            raise SystemExit(f"unexpected save writes before EX reset {menu_writes[:4]}")
        if before is None or probes != [*range(80), *range(10000, 11280)]:
            raise SystemExit("wrong EX variable filter sequence")
        cleared = [*range(80), *range(10000, 10800), *range(20200, 20250)]
        if saves != [(key, 0) for key in cleared] + [(10200, 1)]:
            raise SystemExit("wrong EX variable reset sequence")

        # The path is copied in seven pairs, high byte first. Its old suffix survives.
        path = b"data/crs01.ws\0"
        original[4:4 + len(path)] = path
        expected = [(story + 4 + (i ^ 1), 1, path[i ^ 1]) for i in range(len(path))]
        expected.extend((story + 0x24 + 2 * i, 2, 0) for i in range(80))
        original[0x24:0xC4] = bytes(160)
        for data, base, offset, count in ((original, story, 0xC4, 800), (before, profile, 0x28A5, 50)):
            for bit in range(count):
                pos = offset + bit // 8
                data[pos] &= ~(1 << (bit % 8))
                expected.append((base + pos, 1, data[pos]))
        original[0xDD] = 1
        expected.append((story + 0xDD, 1, 1))
        check("EX save write count", len(writes), len(expected))
        for i, (actual, wanted) in enumerate(zip(writes, expected)):
            if actual != wanted:
                raise SystemExit(f"EX save write {i} was {actual}, expected {wanted}")
        if cpu.mem_read(story, len(original)) != original or cpu.mem_read(profile, len(before)) != before:
            raise SystemExit("EX reset changed unrelated story or profile bytes")
        check("EX request pending", word(request + 32), 1)
        check("EX first module", word(request), 7)
        check("EX second module", word(request + 4), 18)
        check("EX callback", word(request + 36), addresses["func_ov018_0214e104"])

    def hook(self, cpu, name, arg, addr, word, store):
        r1, r2 = cpu.reg_read(UC_ARM_REG_R1), cpu.reg_read(UC_ARM_REG_R2)
        if name == "Display_AllocSprite":
            check("EX sprite display", arg, 2)
            check("EX sprite bucket", r1, 0)
            self.sprites += 1
            return self.SPRITES + 8 * (self.sprites - 1)
        elif name in ("func_ov031_021672c8", "func_ov031_021672d8"):
            check("EX copyright slot", arg, 4)
            self.events.append(name)
            return 0
        elif name == "func_ov031_02167644":
            check("EX copyright load", word(cpu.reg_read(UC_ARM_REG_SP) + 0x1C), 4)
            check("EX copyright handle", r2, addr["data_ov031_021caf8c"] + 0x1C0)
            self.events.append(name)
            return 0
        elif name in ("File_Free", "Display_LoadPalette", "func_0208340c"):
            for i, (_, _, raw, member) in enumerate(self.maps[1:]):
                if name == "File_Free" and arg == member:
                    self.events.append(("free", i))
                    return 0
                blocks = ntbg.blocks(raw)
                if name == "Display_LoadPalette" and word(arg) == member:
                    check("EX palette", r1, member + blocks[b"PALT"][0] - ntbg.BLOCK.size)
                    check("EX palette offset", word(arg + 16) & 0xFFFF, i * 32)
                    self.events.append(("palette", i))
                    return 0
                if name == "func_0208340c" and r1 == i * 0x1000:
                    sheet, start = bgtiles.object_layout(raw, *blocks[b"OBJD"])
                    check("EX object tiles", arg, member + start)
                    check("EX object size", r2, sheet.byte_count)
                    if cpu.mem_read(arg, r2) != raw[start:start + r2]:
                        raise SystemExit("wrong EX sprite data")
                    self.events.append(("tiles", i))
                    return 0
            if name == "func_0208340c":
                raise SystemExit(f"unexpected EX transfer {r1:#x}")
        return super().hook(cpu, name, arg, addr, word, store)

    def exercise(self, cpu, frame, word, store, context, route, touch, phase, extra, stylus, probes, cues,
                 addresses, call):
        memory = SimpleNamespace(cpu=cpu, addresses=addresses, word=word, store=store)

        def state(opened, choice, layers, confirmed=0):
            check("EX phase", word(phase), 5)
            check("EX route", word(route), 1)
            check("EX open", word(context), opened)
            check("EX kind", word(context + 4), 2 * opened)
            check("EX choice", word(context + 0x20) & 255, choice)
            check("EX confirmation", word(context + 12), confirmed)
            check("EX timer", word(context + 0x2C), 0)
            check("EX layers", word(0x04001000) & 0x1F00, layers)

        def open_ex(keys):
            self.allocations = [pair for _, packed, raw, member in self.maps
                                for pair in ((len(raw), member), (len(packed), INPUT))]
            with localized_files(memory, self.maps, self.language, fallback=self.language == 6):
                frame(keys)
            state(1, 1, 0x800)
            check("EX no contact", word(context + 0x24), 0xFFFFFFFF)
            self.check_rows(8)
            expected = ["free", *((op, i) for i in range(2) for op in ("palette", "tiles", "free")),
                        self.text_event(cpu, 7511)]
            self.expected_writes.append((0x32E5, 1, 0xA5, len(self.expected_writes) + 2))
            if self.events != expected or self.writes != self.expected_writes:
                raise SystemExit(f"EX warning {self.events}, writes {self.writes}")
            if self.allocations or self.releases != [("buffer", INPUT)] * 3:
                raise SystemExit(f"EX graphics buffers {self.allocations}, {self.releases}")
            check("EX opening sound", cues[-1], 0x55)
            self.releases.clear()
            self.events.clear()

        def respond(choice, keys=0, *, contact=None, release=False, close=False, yes=False):
            previous = word(context + 0x20) & 255
            sounds = len(cues)
            if contact:
                store(touch, contact[0])
                store(touch + 4, contact[1])
            store(touch + 0x24, int(bool(contact)))
            store(touch + 0x30, int(release))
            self.sprites = 0
            cpu.mem_write(self.SPRITES, b"\xCC" * 40)
            counter = addresses["gGameState"] + 0x38
            tick = word(counter) + 1
            store(counter, tick)
            frame(keys)
            check_pulse(cpu, 0x05000620, [(1, 0x3DE0), (15, 0x7FE0)], tick, 32, 1)
            store(touch + 0x30, 0)
            state(int(not close), choice, 0x800 if close else 0x1B00, int(yes))
            expected_cues = [0x49] if previous != choice else []
            if close:
                expected_cues.append(0x4A if yes else 0x4B)
            if cues[sounds:] != expected_cues:
                raise SystemExit(f"EX answer cues {cues[sounds:]}, expected {expected_cues}")
            hit = word(context + 0x24)
            expected = [(0xC0384062 + (i * 88 << 16), i * 16 + 8 * (i == hit)) for i in range(2)]
            if not contact:
                x = 55 + choice * 88
                expected += [(0x80008061 | (x << 16), 0x1020),
                             (0x80008061 | ((x + 16) << 16), 0x1022),
                             (0x90008061 | ((x + 28) << 16), 0x1020)]
            actual = [struct.unpack("<IH", cpu.mem_read(self.SPRITES + i * 8, 6)) for i in range(self.sprites)]
            if actual != expected:
                raise SystemExit(f"EX sprites {actual}, expected {expected}")
            if close:
                if self.events != ["func_ov031_021672c8", "func_ov031_021672d8", "func_ov031_02167644"]:
                    raise SystemExit(f"EX close events {self.events}")
                self.events.clear()
            if probes != [2] + [1] * (len(self.expected_writes) + int(yes)):
                raise SystemExit(f"EX backup probes {probes}")

        if stylus:
            store(touch, 128)
            store(touch + 4, 64)
            store(touch + 0x24, 1)
            frame()
            check("pressed EX", word(route), 1)
            check("EX waits for release", word(context), 0)
            check("EX probes before release", len(probes), 1)
            store(touch + 0x24, 0)
            store(touch + 0x30, 1)
            open_ex(0)
            store(touch + 0x30, 0)
        else:
            frame(0x40)
            check("up to EX", word(route), 1)
            frame(3)
            if word(context) or self.events or self.writes or probes != [2]:
                raise SystemExit("B did not veto opening EX")
            open_ex(1)
        respond(1, 8)
        if not stylus:
            for _ in range(31):
                respond(1)
        if stylus:
            for i, x in enumerate((56, 144)):
                for dx, y, hit in ((0, 98, i), (-1, 98, -1), (41, 121, i), (42, 121, -1),
                                   (0, 97, -1), (41, 122, -1)):
                    respond(i, contact=(x + dx, y))
                    check("EX contact", word(context + 0x24), hit & 0xFFFFFFFF)
                respond(i, release=True)
            respond(1, contact=(144, 98))
            respond(1, release=True, close=True)
        else:
            respond(1, 1, close=True)
        open_ex(1)
        respond(0, 0x20)
        respond(0, 2, close=True)
        open_ex(1)
        if stylus:
            respond(0, contact=(97, 121))
            respond(0, release=True, close=True, yes=True)
        else:
            respond(0, 0x10)
            respond(0, 3, close=True, yes=True)
        check("EX confirmation tick", word(context + 16), 1)
