#!/usr/bin/env python3
"""Replay BYYP title sprite loads, draws and cleanup in overlays 31 and 28.

    python tools/check_title_graphics.py build/eur build/eur/shift-ov031
    python tools/check_title_graphics.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import struct
from pathlib import Path

import multicell
import nanr
import nclr
import pac
from check_rpg_paths import (
    GUARD,
    RETURN,
    STACK,
    BackgroundReplay,
    MulticellBuffers,
    SpriteReplay,
    graphics_members,
)
from check_shift import check
from check_title_dma import TitleDma
from check_title_oam import SUB_TILES, TitleCells, TitleOam, bike_period
from check_title_palettes import TitlePalettes
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_SP,
)

# Keep the nine sets below the work area. The bike has the largest NCGR.
BUFFER_SIZES = (0x1000, 0x1000, 0x1000, 0x1000, 0xB000, 0x1000)
LANGUAGES = ("j", "EN", "GE", "FR", "IT", "SP", "KR")
LABELS = ("newgame", "newgame_ex", "continue", "wifi")
ORDER = (4, 5, 6, 2, 1, 0, 3, 8, 9)
TILE_OFFSETS = (0x10800, 0xD400, 0xB800, 0x12C00, 0, 0x2000, 0x2000, None, 0x16000, 0x17800)
ICON_X = ((23, 31), (0, 8), (40, 48), (12, 24), (9, 27), (7, 22), (23, 31))
BANK_OFFSETS = (
    (0xA0, 0x9C, 0x98, 0x94),
    (0x90, 0x8C, 0x88, 0x84),
    (0x80, 0x2C, 0x38, 0x5C),
    (0x50, 0x4C, 0x48, 0x44),
    (0xB0, 0xAC, 0xA8, 0xA4),
    (0xB4, 0xBC, 0xC4, 0xCC),
    (0xB8, 0xC0, 0xC8, 0xD0),
    None,
    (0x20, 0x34, 0x68, 0x64),
    (0x60, 0, 0x24, 4),
)


def slot_buffers(number):
    base = 0x02300000 + number * sum(BUFFER_SIZES)
    return tuple(base + sum(BUFFER_SIZES[:i]) for i in range(len(BUFFER_SIZES)))


class TitleSlot:
    """Expected banks, animation and transfers for one title sprite."""

    def __init__(self, number, stem, members):
        self.number = number
        self.stem = stem
        self.requests = [stem + ".LZ" + ext for ext in ("NCER", "NANR", "NMCR", "NMAR", "NCGR", "NCLR")]
        files = [members[path[1:].lower()] for path in self.requests]
        cells, animation, groups, timeline, self.tiles, palette = files
        self.cells = TitleCells(cells, animation, TILE_OFFSETS[number])
        if any(len(data) > limit for data, limit in zip(files, BUFFER_SIZES, strict=True)):
            raise ValueError(f"{stem}: member exceeds replay buffer")
        offsets = nclr.color_offsets(palette)
        if len(offsets) != 256 or min(offsets.values()) != 0x28:
            raise ValueError(f"{stem}: expected a single 256-color palette")
        self.colors = palette[0x28:0x228]
        count, positions = multicell.layout(groups, multicell.sequence_count(animation))
        sequences, _ = nanr.parse(timeline, count, nanr.NMAR)
        self.sequence = 1 if number == 5 else 0
        self.frames = {}
        for index in ((0, 1) if number < 4 else (self.sequence,)):
            if index >= len(sequences):
                raise ValueError(f"{stem}: missing title sequence {index}")
            seq = sequences[index]
            if seq.mode or len(seq.frames) != 1 or seq.playback != 2:
                raise ValueError(f"{stem}: expected one looping group frame")
            duration, target = seq.frames[0]
            if not duration:
                raise ValueError(f"{stem}: zero title frame duration")
            group = int.from_bytes(target, "little")
            nodes = [multicell.NODE.unpack_from(groups, pos)
                     for (g, _), pos in positions.items() if g == group]
            self.frames[index] = duration, group, nodes
        # The allocator reserves enough space for the largest group, even
        # when the selected frame uses fewer animation slots.
        self.slots = 1 + max(multicell.NODE.unpack_from(groups, pos)[3] >> 8 for pos in positions.values())
        if self.slots * MulticellBuffers.STRIDE + len(GUARD) > 0x800:
            raise ValueError(f"{stem}: node work exceeds replay buffer")
        self.work = MulticellBuffers.WORK + number * 0x1000
        self.old = self.work + 0x800
        self.buffers = slot_buffers(number)
        self.bank_offsets = BANK_OFFSETS[number]

    def summary(self):
        color = struct.unpack_from("<H", self.colors, 2)[0]
        frames = ", ".join(f"sequence {index}, group {group}, duration {duration}, nodes {nodes}"
                           for index, (duration, group, nodes) in self.frames.items())
        return f"slot {self.number} {self.stem}, color[1]={color:#06x}, {frames}"


class TitleBackground(BackgroundReplay):
    """Check the sub BG3 load, scroll and blend setup independently of the 3D scene."""

    def check_menu(self):
        cpu, addr = self.cpu, self.addr
        context = addr["data_ov031_021caf8c"]
        owner = addr["data_ov031_021cab4c"]
        setup = addr["func_ov031_0217aa28"]
        cpu.reg_write(UC_ARM_REG_R0, context)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.run(setup, setup + 0x28)
        # Skip the two sound calls. Keep the saved zero in r10 for the first target mask.
        self.run(setup + 0x44, setup + 0x60)
        check("title blend", struct.unpack("<I", cpu.mem_read(0x04001050, 4))[0], 0x0B080840)
        cpu.reg_write(UC_ARM_REG_SP, STACK)

        # The post-update callback writes BG3HOFS before choosing the OAM path.
        scroll = addr["func_ov031_02178f88"]
        check("initial title scroll", struct.unpack("<I", cpu.mem_read(owner + 0x54, 4))[0], 0)
        for tick in range(1, 129):
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            self.run(scroll, scroll + 0x24)
            check("scroll accumulator", struct.unpack("<I", cpu.mem_read(owner + 0x54, 4))[0],
                  (-20 * tick) & 0xFFFFFFFF)
            check("BG3 scroll", struct.unpack("<I", cpu.mem_read(0x0400101C, 4))[0], (-20 * tick) % 512)
        # A step of 20 never exercises the low two bits of the nine-bit mask.
        cpu.mem_write(owner + 0x54, struct.pack("<I", 19))
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.run(scroll, scroll + 0x24)
        check("BG3 scroll underflow", struct.unpack("<I", cpu.mem_read(0x0400101C, 4))[0], 511)
        for direct in (False, True):
            self.load_panels(direct)

    def load_panels(self, direct):
        cpu, addr = self.cpu, self.addr
        stem = "/RPG2D_TI/title_bg01."
        packed = [stem + "LZ" + ext for ext in ("NCLR", "NCGR", "NSCR")]
        requests = [path.replace(".LZ", ".") for path in packed] if direct else packed
        colors, tiles, screen = (self.members[path[1:].lower()] for path in packed)
        self.payloads = {0x05000400: colors[0x28:0x228], 0x06210000: tiles[0x30:]}
        self.begin(requests, [STACK - 0x128] * 3, direct, packed=packed)
        # Enter after scene allocation and stop after the three releases.
        setup = addr["func_ov031_02168434"]
        cpu.reg_write(UC_ARM_REG_R3, self.CONTEXT)
        cpu.mem_write(self.CONTROL, bytes(2))
        cpu.mem_write(0x0620F000, b"\xA5" * 0x1000)
        self.run(setup + 0x4C, setup + 0x9C, limit=120000)
        check("title BG3 control", struct.unpack("<H", cpu.mem_read(self.CONTROL, 2))[0], 0x5E90)
        io = self.DIRECT if direct else self.PACKED
        expected = [*(io * 3), self.FLUSH, self.COPY, self.FLUSH, self.COPY, self.FLUSH, *([self.RELEASE] * 3)]
        if self.calls != expected or self.pending or self.released != list(self.BUFFERS[:3]):
            raise SystemExit(f"title background calls {self.calls}, pending {self.pending}, released {self.released}")
        palette, graphics, cells = self.BUFFERS[:3]
        if self.transfers != [
            (palette + 0x28, 0x200), (3, palette + 0x28, 0x05000400, 0x200),
            (graphics + 0x30, 0xE000), (3, graphics + 0x30, 0x06210000, 0xE000),
            (cells + 0x24, 0xC00),
        ]:
            raise SystemExit(f"title background transfers {self.transfers}")
        # Each panel occupies 24 rows of a separate 32-row screen block.
        gap = b"\xA5" * 0x200
        if cpu.mem_read(0x0620F000, 0x1000) != screen[0x24:0x624] + gap + screen[0x624:] + gap:
            raise SystemExit("title BG3 panels or padding")


class TitleReplay(MulticellBuffers):
    TILES = SpriteReplay.TILES
    FLUSH = "DC_FlushRange"
    OPEN, LOAD, CLOSE = "GXS_BeginLoadOBJExtPltt", "GXS_LoadOBJExtPltt", "GXS_EndLoadOBJExtPltt"
    HOOKS = (TILES, FLUSH, OPEN, LOAD, CLOSE, *MulticellBuffers.DRAW_HOOKS)
    BUFFERS = tuple(a for number in ORDER for a in slot_buffers(number))

    def __init__(self, root, members, *, dma=False):
        super().__init__(root, members)
        check("initial GX DMA channel", self.word(self.addr["gGxDmaChannel"]), 3)
        self.store(self.addr["gGxDmaChannel"], 0xFFFFFFFF)
        self.oam = TitleOam(self)
        self.palettes = TitlePalettes(self)
        self.dma = TitleDma(self, root) if dma else None
        loader = self.addr["func_ov031_02167644"]
        self.cpu.hook_add(UC_HOOK_CODE, self.enter_loader, begin=loader, end=loader)

    def intercept(self, cpu, pc, size, name):
        # Observe draws and graphics loads without replacing the linked renderer or copies.
        caller = cpu.reg_read(UC_ARM_REG_LR)
        if name == self.RELEASE and self.current:
            slot = self.current
            buffer = cpu.reg_read(UC_ARM_REG_R0)
            if buffer == slot.buffers[5]:
                self.palettes.release(slot)
            elif buffer == slot.buffers[4]:
                if self.dma:
                    self.dma.idle()
                start = SUB_TILES + TILE_OFFSETS[slot.number]
                if cpu.mem_read(start, len(slot.tiles) - 0x30) != slot.tiles[0x30:]:
                    raise SystemExit(f"{slot.stem}: sub OBJ tile upload mismatch")
        if name == self.FLUSH and (
            caller == self.addr[self.TILES] + 0x68
            or self.addr["func_0203f5fc"] <= caller < self.addr["NNS_G2dResetOamManagerBuffer"]
        ):
            return
        if name in self.DRAW_HOOKS or name in (self.TILES, self.OPEN, self.LOAD, self.CLOSE):
            # The cell renderer applies a separate translation for bike animation frames.
            if self.addr[self.DRAW] <= caller < self.addr[self.DRAW] + 0x14C:
                return
            regs = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
            self.transfer(name, *(cpu.reg_read(reg) for reg in regs))
            self.calls.append(name)
            return
        super().intercept(cpu, pc, size, name)

    def enter_loader(self, cpu, pc, size, data):
        if not self.loaders:
            raise SystemExit("extra title sprite load")
        self.current, caller = self.loaders.pop(0)
        check("title loader return", cpu.reg_read(UC_ARM_REG_LR), caller)
        i = self.current.number if self.current else 3
        check("title active slot", self.word(self.addr["data_ov031_021b83c4"] + 8), i)
        if i < 4:
            path = f"/data/title_{LABELS[i]}_{self.language}"
            self.expect(UC_ARM_REG_R1, STACK - 0x148 + 0x20, path)
        elif i in (8, 9):
            stem = "select_wing" if i == 8 else "wlink_icon"
            self.expect(UC_ARM_REG_R1, STACK - 0x148 + 0x20, "/data/title_" + stem)
        if not self.current:
            # The European archive has no Korean Wi-Fi banks. Stop at the first request.
            self.first_only = True
            return
        self.slots, self.WORK = self.current.slots, self.current.work

    def transfer(self, name, x, y, z, w):
        slot = self.current
        if name == self.OPEN:
            self.palettes.check_bank(False)
        elif name == self.CLOSE:
            self.palettes.end_copy(slot)
        elif name == self.TILES:
            check("title tile data", x, slot.buffers[4] + 0x18)
            check("title tile offset", y, TILE_OFFSETS[slot.number])
            check("title tile engine", z, 2)
            check("title tile proxy", w, self.addr["data_ov031_021cae24"] + slot.number * 0x24)
            check("title tile size", self.word(x + 0x10), len(slot.tiles) - 0x30)
            if self.dma:
                self.dma.expect(slot.buffers[4] + 0x30, SUB_TILES + y, len(slot.tiles) - 0x30)
            if self.cpu.mem_read(self.word(x + 0x14), len(slot.tiles) - 0x30) != slot.tiles[0x30:]:
                raise SystemExit(f"{slot.stem}: tile payload differs from the selected NCGR")
        elif name in (self.FLUSH, self.LOAD):
            check("title color data", x, slot.buffers[5] + 0x28)
            if name == self.LOAD:
                check("title palette offset", y, slot.number * 0x200)
                self.palettes.begin_copy(slot)
            check("title palette size", z if name == self.LOAD else y, 0x200)
            if self.cpu.mem_read(x, 0x200) != slot.colors:
                raise SystemExit(f"{name}: palette differs from the selected NCLR")
        else:
            if name == self.BEGIN:
                # The linked proxy setter has already populated the renderer.
                check("title renderer", x, self.addr["data_ov031_021b8534"])
                check("title renderer flag", self.word(x + 0x84) & 2, 2)
                self.transfers.append((name, self.word(x + 8), self.word(x + 12), self.word(x + 0x88) >> 16))
                return 0
            return super().transfer(name, x, y, z, w)
        return 0

    def verify_slot(self, slot):
        i = slot.number
        cells, animation, group, timeline = slot.buffers[:4]
        owner = self.addr["data_ov031_021cab4c"]
        animator = self.addr["data_ov031_021caf8c"] + 0x30 + i * 0x64
        proxy = self.addr["data_ov031_021cad5c"] + i * 0x14
        check("title work slot", self.word(self.addr["data_ov031_021b8440"] + i * 4), slot.work)
        check("title tile flag", self.word(self.addr["data_ov031_021cae3c"] + i * 0x24), 1)
        for offset, value in ((0, 4), (4, 1), (0x10, i * 0x200)):
            check("title palette proxy", self.word(proxy + offset), value)
        for offset, bank in zip(slot.bank_offsets, (cells, animation, group, timeline), strict=True):
            check("title retained bank", self.word(owner + offset), bank)
        check("title timeline", self.word(owner + 0x10C + i * 4), timeline + 0x18)
        for offset, value in ((0x14, 0x1000), (0x1C, timeline + 0x30 + slot.sequence * nanr.SEQUENCE.size),
                              (0x34, group + 0x2C + slot.frames[slot.sequence][1] * multicell.GROUP.size),
                              (0x38, animation + 0x18), (0x40, slot.work), (0x44, group + 0x18)):
            check(f"title slot {i} animator +{offset:#x}", self.word(animator + offset), value)
        for edge in (slot.work - len(GUARD), slot.work + slot.slots * self.STRIDE):
            if self.cpu.mem_read(edge, len(GUARD)) != GUARD:
                raise SystemExit(f"title slot {i}: allocation overrun")

    def call(self, name, arg, *, limit=20000):
        self.cpu.reg_write(UC_ARM_REG_R0, arg)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.run(self.addr[name], RETURN, limit=limit)
        check("title stack", self.cpu.reg_read(UC_ARM_REG_SP), STACK)

    def verify_draw(self, sprites):
        context = self.addr["data_ov031_021caf8c"]
        expected, submissions = [], []
        for slot, sequence, origin, tick in sprites:
            i = slot.number
            duration, group, nodes = slot.frames[sequence]
            cells, animation, groups, timeline = slot.buffers[:4]
            calls, draws = self.expected_draw(nodes, animation, cells, slot.work, origin)
            expected.extend(calls)
            submissions.append((self.BEGIN, self.addr["data_ov031_021cae24"] + i * 0x24,
                                self.addr["data_ov031_021cad5c"] + i * 0x14, i))
            submissions.extend(draws)
            animator = context + 0x30 + i * 0x64
            check(f"slot {i} sequence", self.word(animator + 0x1C), timeline + 0x30 + sequence * nanr.SEQUENCE.size)
            check(f"slot {i} group", self.word(animator + 0x34), groups + 0x2C + group * multicell.GROUP.size)
            check(f"slot {i} clock", self.word(animator + 0x10), (tick % duration) << 12)
        if self.calls != expected or self.transfers != submissions:
            raise SystemExit(f"title draw calls {self.calls}, submissions {self.transfers}, expected {submissions}")
        if sprites:
            self.oam.frame(sprites)

    def menu_pass(self, context, offset):
        # The three branches in the title update keep the context in r4.
        # Run from MOV r0,r4 before the labels through the last BL (slot 4).
        start = self.addr["func_ov031_0217cb64"] + offset
        self.cpu.reg_write(UC_ARM_REG_R4, context)
        self.run(start, start + 0x28, limit=100000)
        check("menu draw stack", self.cpu.reg_read(UC_ARM_REG_SP), STACK)

    def draw_confirmation(self, slots, language, draw_tick):
        """Start just after A sets the confirmation flag in the no-profile menu."""
        context = self.addr["data_ov031_021caf8c"]
        owner = self.addr["data_ov031_021cab4c"]
        phase = STACK - 0x2000
        self.store(owner + 0x1C, phase)
        self.store(phase + 8, 5)
        self.store(owner + 0x10, 0)
        self.store(context + 8, 0)
        self.store(context + 12, 1)
        self.store(context + 16, 0)
        self.store(context + 20, 0)
        self.store(context + 24, 0)
        for tick in range(35):
            self.calls.clear()
            self.transfers.clear()
            self.menu_pass(context, 0x1A8)
            draw_tick += 1
            sprites = []
            if tick % 21 % 4 == 0:
                sprites.append((slots[0], 0, (0, 48), 1))
            sprites.extend((
                (slots[3], 1, (0, 120), 1),
                (slots[9], 0, (ICON_X[language][1], 128), draw_tick),
                (slots[8], 0, (0, 48), draw_tick),
                (slots[5], 1, (128, 80), draw_tick),
                (slots[6], 0, (128, 80), draw_tick),
                (slots[4], 0, (3, 156), draw_tick),
            ))
            self.verify_draw(sprites)
            self.call("func_ov031_0217ca10", context)
            check("New Game stage", self.word(phase + 8), 8 if tick == 34 else 5)
        return draw_tick

    def draw_menu(self, slots, language, *, confirm):
        context = self.addr["data_ov031_021caf8c"]
        owner = self.addr["data_ov031_021cab4c"]
        cursor = self.addr["data_ov031_021878a4"] + 0x98
        icon_x = ICON_X[language]
        self.store(self.addr["data_ov031_021b8534"] + 0x84, 0)
        self.calls.clear()
        self.transfers.clear()
        self.store(context, 1)
        self.menu_pass(context, 0xF0)
        self.verify_draw(())
        self.store(context, 0)

        # Hide each type of sprite by clearing its retained cell bank.
        for numbers, name in (((9,), "func_ov031_0217b840"), ((8,), "func_ov031_0217b7f0"),
                              ((5, 6), "func_ov031_0217b570"), ((4,), "func_ov031_0217b5f0")):
            for i in numbers:
                self.store(owner + slots[i].bank_offsets[0], 0)
            self.call(name, context)
            self.verify_draw(())
            for i in numbers:
                self.store(owner + slots[i].bank_offsets[0], slots[i].buffers[0])
                check(f"hidden slot {i} clock", self.word(context + 0x40 + i * 0x64), 0)

        draw_tick = 0
        # A profile enables Continue. The extra item requires that profile.
        layouts = ({0: 48, 3: 120}, {0: 32, 2: 64, 3: 120}, {0: 16, 1: 48, 2: 80, 3: 120})
        for rows in layouts:
            self.store(context + 0x14, int(2 in rows))
            self.store(context + 0x18, int(1 in rows))
            for chosen, y in rows.items():
                self.store(owner + 0x10, chosen)
                for tick, offset in ((0, 0xF0), (1, 0x1A8), (4, 0x2E8)):
                    self.calls.clear()
                    self.transfers.clear()
                    self.store(context + 12, int(tick != 0))
                    self.store(context + 16, tick)
                    self.store(cursor, 0xFFFFFFFF)
                    # Label selection resets each visible label's clock.
                    sprites = [(slots[i], int(i != chosen), (0, row), 1) for i, row in rows.items()
                               if tick != 1 or i != chosen]
                    if tick == 1:
                        # Probe writes with a sentinel, then restore the last visible row for the wing.
                        self.call("func_ov031_02179768", context)
                        self.verify_draw(sprites)
                        check("blink cursor", self.word(cursor), y << 12 if chosen == 3 else 0xFFFFFFFF)
                        self.store(cursor, y << 12)
                        self.calls.clear()
                        self.transfers.clear()
                    self.menu_pass(context, offset)
                    draw_tick += 1
                    x = icon_x[0] if chosen == 3 else icon_x[1]
                    sprites.extend((
                        (slots[9], 0, (x, 128), draw_tick),
                        (slots[8], 0, (0, y), draw_tick),
                        (slots[5], 1, (128, 80), draw_tick),
                        (slots[6], 0, (128, 80), draw_tick),
                        (slots[4], 0, (3, 156), draw_tick),
                    ))
                    self.verify_draw(sprites)
                    check("title cursor", self.word(cursor), y << 12)

        if confirm:
            draw_tick = self.draw_confirmation(slots, language, draw_tick)
        if confirm and self.language == "EN":
            # Continue from the confirmation through the first repeated NANR tick.
            bikes = (slots[5], slots[6])
            for tick in range(draw_tick + 1, bike_period(bikes) + 2):
                self.calls.clear()
                self.transfers.clear()
                self.call("func_ov031_0217b570", context, limit=100000)
                self.verify_draw([(slot, slot.sequence, (128, 80), tick) for slot in bikes])

    def load(self, selector, direct, menu, language=0):
        self.current = None
        suffix = "EN" if selector else "j"
        slots = [TitleSlot(4, f"/RPG2D_TI/title_copyright_{suffix}", self.members)]
        self.language = LANGUAGES[language]
        missing = menu and self.language == "KR"
        if menu:
            slots.extend(TitleSlot(i, "/RPG2D_TI/title_bike", self.members) for i in (5, 6))
            for i in ORDER[3:7]:
                stem = f"/RPG2D_TI/title_{LABELS[i]}_{self.language}"
                if missing and i == 3:
                    if any(name.startswith(stem[1:].lower() + ".") for name in self.members):
                        raise SystemExit("unexpected Korean Wi-Fi graphics in BYYP")
                    break
                slots.append(TitleSlot(i, stem, self.members))
            if not missing:
                slots.append(TitleSlot(8, "/RPG2D_TI/title_select_wing", self.members))
                slots.append(TitleSlot(9, "/RPG2D_TI/title_wlink_icon", self.members))
        cpu, addr = self.cpu, self.addr
        owner = addr["data_ov031_021cab4c"]
        work = addr["data_ov031_021b8440"]
        context = addr["data_ov031_021caf8c"]
        # The loader uses 0x258 bytes below the caller and builds paths at SP + 0x128.
        frame = 0x148 if menu else 0x30
        requests = [path for slot in slots for path in slot.requests]
        if missing:
            requests.append("/RPG2D_TI/title_wifi_KR.LZNCER")
        self.begin(requests, [STACK - frame - 0x130] * len(requests), direct)
        self.palettes.reset()
        tile_image = bytearray(b"\xA5" * 0x20000)
        cpu.mem_write(SUB_TILES, bytes(tile_image))
        cpu.mem_write(owner, bytes(0x134))
        cpu.mem_write(context + 0x30, bytes(0x64 * len(BANK_OFFSETS)))
        self.store(addr["gGameState"] + 0x30, selector)
        self.store(addr["gSaveProfile"] + 0x2438, language << 8)
        if menu:
            # The earlier title setup copies two pairs, even for the KR fallback.
            self.call("func_ov031_02179858", context)
            selected, normal = ICON_X[language]
            if cpu.mem_read(owner + 0xD4, 16) != struct.pack("<4I", selected, 128, normal, 128):
                raise SystemExit(f"wireless icon positions for {self.language}")
            self.store(work + 7 * 4, 0xA5A5A5A5)
        for slot in slots:
            cpu.mem_write(addr["data_ov031_021cad5c"] + slot.number * 0x14, bytes(0x14))
            self.store(addr["data_ov031_021cae3c"] + slot.number * 0x24, 0)
            self.store(work + slot.number * 4, slot.old)

        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        cpu.reg_write(UC_ARM_REG_R0, context)
        if menu:
            base = addr["func_ov031_0217a4e0"]
            offsets = (0x84, 0xE8, 0x15C, 0x1E4, 0x258, 0x2CC, 0x344, 0x3DC, 0x470)
            loads = [*slots, None] if missing else slots
            self.loaders = [(slot, base + offset) for slot, offset in zip(loads, offsets[:len(loads)], strict=True)]
            if missing:
                self.store(work + 3 * 4, 0)
                cpu.emu_start(base, base + 0x354, count=300000)
                check("missing title request", cpu.reg_read(UC_ARM_REG_PC),
                      addr["FS_OpenFile" if direct else "File_Load"])
                check("unavailable title files", len(self.pending), 1)
                self.pending.clear()
                cpu.reg_write(UC_ARM_REG_SP, STACK)
            else:
                self.run(base, RETURN, limit=400000)
                check("menu stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        else:
            base = addr["func_ov031_0217919c"]
            self.loaders = [(slots[0], base + 0x80)]
            self.run(base, RETURN, limit=40000)
            check("copyright stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        io = self.DIRECT if direct else self.PACKED
        sync = ("Sound_Update", "OS_WaitVBlankIntr")
        expected = [self.RELEASE, *io * 4, self.ALLOCATE, *io, *sync, self.TILES, self.RELEASE,
                    *io, self.FLUSH, *sync, self.OPEN, self.LOAD, self.CLOSE, self.RELEASE]
        releases = [p for slot in slots for p in (slot.old, *slot.buffers[4:])]
        calls = expected * len(slots)
        if missing and not direct:
            calls.append("File_GetStoredSize")
        if self.loaders or self.pending or self.calls != calls or self.released != releases:
            raise SystemExit(f"title calls {self.calls}, pending {self.pending}, released {self.released}")
        for slot in slots:
            self.verify_slot(slot)
            # Later transfers overwrite the shared bike range and parts of the KR labels.
            start = TILE_OFFSETS[slot.number]
            tile_image[start:start + len(slot.tiles) - 0x30] = slot.tiles[0x30:]
        if cpu.mem_read(SUB_TILES, len(tile_image)) != tile_image:
            raise SystemExit("title sub OBJ memory differs from the ordered tile transfers")
        if not missing:
            self.oam.start()
        if not menu:
            # Exercise the draw routine separately with the standalone loader's banks.
            self.calls.clear()
            self.transfers.clear()
            self.store(context, 0)
            self.store(addr["data_ov031_021b8534"] + 0x84, 0)
            self.call("func_ov031_0217b5f0", context)
            self.verify_draw(((slots[0], 0, (3, 156), 1),))
        elif not missing:
            # Both slots use the same banks across languages and file modes.
            self.draw_menu({slot.number: slot for slot in slots}, language, confirm=selector == 1 and not direct)

        cleanup = "func_ov031_02179288" if menu else "func_ov031_02179250"
        self.call(cleanup, context)
        releases.extend(p for slot in slots for p in slot.buffers[:4])
        if self.released != releases:
            raise SystemExit(f"{cleanup}: unexpected releases {self.released}")
        for slot in slots:
            entry = work + slot.number * 4
            check("separate work allocation", self.word(entry), slot.work)
            self.call("func_ov031_021672d8", slot.number)
            releases.append(slot.work)
            check("empty title slot", self.word(entry), 0)
            if self.released != releases:
                raise SystemExit(f"title work releases {self.released}")
        if menu:
            check("unused title slot 7", self.word(work + 7 * 4), 0xA5A5A5A5)
        return "; ".join(slot.summary() for slot in slots) + ("; slot 3 missing KR" if missing else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked builds to check")
    parser.add_argument("--rom", type=Path, help="title archive source, defaults to the first build")
    parser.add_argument("--dma", action="store_true", help="run linked DMA1 code with simulated completion")
    args = parser.parse_args()
    rom = args.rom or args.roots[0] / "yugioh2011_eur.nds"
    members = graphics_members(pac.nitrofs_files(rom.read_bytes()), ("RPG2D_TI",))
    for root in args.roots:
        TitleBackground(root, members).check_menu()
        replay = TitleReplay(root, members, dma=args.dma)
        for direct in (False, True):
            for selector in range(7):
                summary = replay.load(selector, direct, False)
                print(f"{root} menu=0 direct={int(direct)} selector={selector}: {summary} OK")
                for language, suffix in enumerate(LANGUAGES):
                    summary = replay.load(selector, direct, True, language)
                    print(f"{root} menu=1 direct={int(direct)} selector={selector} language={suffix}: "
                          f"{summary} OK")


if __name__ == "__main__":
    main()
