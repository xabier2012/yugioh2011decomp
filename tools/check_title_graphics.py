#!/usr/bin/env python3
"""Replay the BYYP title sprite loads, bike draw and cleanup in linked overlays 31 and 28.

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
    MulticellBuffers,
    SpriteReplay,
    graphics_members,
)
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_SP

# Reserve separate regions for all three sets, including the two copies
# of the bike. Each NCGR can use up to 128 KiB.
BUFFER_SIZES = (0x4000, 0x4000, 0x4000, 0x4000, 0x20000, 0x10000)


def slot_buffers(number):
    base = 0x02300000 + (number - 4) * sum(BUFFER_SIZES)
    return tuple(base + sum(BUFFER_SIZES[:i]) for i in range(len(BUFFER_SIZES)))


class TitleSlot:
    """Expected banks, animation and transfers for one title sprite."""

    def __init__(self, number, stem, members):
        self.number = number
        self.stem = stem
        self.requests = [stem + ".LZ" + ext for ext in ("NCER", "NANR", "NMCR", "NMAR", "NCGR", "NCLR")]
        files = [members[path[1:].lower()] for path in self.requests]
        _, animation, groups, timeline, self.tiles, palette = files
        if any(len(data) > limit for data, limit in zip(files, BUFFER_SIZES, strict=True)):
            raise ValueError(f"{stem}: member exceeds replay buffer")
        offsets = nclr.color_offsets(palette)
        if len(offsets) != 256 or min(offsets.values()) != 0x28:
            raise ValueError(f"{stem}: expected a single 256-color palette")
        self.colors = palette[0x28:0x228]
        count, positions = multicell.layout(groups, multicell.sequence_count(animation))
        sequences, _ = nanr.parse(timeline, count, nanr.NMAR)
        self.sequence = 1 if number == 5 else 0
        if self.sequence >= len(sequences):
            raise ValueError(f"{stem}: missing title sequence {self.sequence}")
        seq = sequences[self.sequence]
        if seq.mode or len(seq.frames) != 1 or seq.playback != 2:
            raise ValueError(f"{stem}: expected one looping group frame")
        self.duration, target = seq.frames[0]
        self.group = int.from_bytes(target, "little")
        self.nodes = [multicell.NODE.unpack_from(groups, pos)
                      for (group, _), pos in positions.items() if group == self.group]
        # The allocator reserves enough space for the largest group, even
        # when the selected frame uses fewer animation slots.
        self.slots = 1 + max(multicell.NODE.unpack_from(groups, pos)[3] >> 8 for pos in positions.values())
        if self.slots * MulticellBuffers.STRIDE + len(GUARD) > 0x800:
            raise ValueError(f"{stem}: node work exceeds replay buffer")
        self.work = MulticellBuffers.WORK + (number - 4) * 0x1000
        self.old = self.work + 0x800
        self.buffers = slot_buffers(number)
        self.bank_offsets = {4: (0xB0, 0xAC, 0xA8, 0xA4), 5: (0xB4, 0xBC, 0xC4, 0xCC),
                             6: (0xB8, 0xC0, 0xC8, 0xD0)}[number]

    def summary(self):
        color = struct.unpack_from("<H", self.colors, 2)[0]
        return (f"slot {self.number} {self.stem}, color[1]={color:#06x}, "
                f"sequence {self.sequence}, group {self.group}, duration {self.duration}, nodes {self.nodes}")


class TitleReplay(MulticellBuffers):
    TILES = SpriteReplay.TILES
    FLUSH = "DC_FlushRange"
    OPEN, LOAD, CLOSE = "GXS_BeginLoadOBJExtPltt", "GXS_LoadOBJExtPltt", "GXS_EndLoadOBJExtPltt"
    HOOKS = (TILES, FLUSH, OPEN, LOAD, CLOSE, *MulticellBuffers.DRAW_HOOKS)
    BUFFERS = tuple(a for number in (4, 5, 6) for a in slot_buffers(number))

    def __init__(self, root, members):
        super().__init__(root, members)
        loader = self.addr["func_ov031_02167644"]
        self.cpu.hook_add(UC_HOOK_CODE, self.enter_loader, begin=loader, end=loader)

    def enter_loader(self, cpu, pc, size, data):
        if not self.loaders:
            raise SystemExit("extra title sprite load")
        self.current, caller = self.loaders.pop(0)
        check("title loader return", cpu.reg_read(UC_ARM_REG_LR), caller)
        check("title active slot", self.word(self.addr["data_ov031_021b83c4"] + 8), self.current.number)
        self.slots, self.WORK = self.current.slots, self.current.work

    def transfer(self, name, x, y, z, w):
        slot = self.current
        if name == self.TILES:
            check("title tile data", x, slot.buffers[4] + 0x18)
            check("title tile offset", y, 0 if slot.number == 4 else 0x2000)
            check("title tile engine", z, 2)
            check("title tile proxy", w, self.addr["data_ov031_021cae24"] + slot.number * 0x24)
            check("title tile size", self.word(x + 0x10), len(slot.tiles) - 0x30)
            if self.cpu.mem_read(self.word(x + 0x14), len(slot.tiles) - 0x30) != slot.tiles[0x30:]:
                raise SystemExit(f"{slot.stem}: tile payload differs from the selected NCGR")
        elif name in (self.FLUSH, self.LOAD):
            check("title color data", x, slot.buffers[5] + 0x28)
            if name == self.LOAD:
                check("title palette offset", y, slot.number * 0x200)
            check("title palette size", z if name == self.LOAD else y, 0x200)
            if self.cpu.mem_read(x, 0x200) != slot.colors:
                raise SystemExit(f"{name}: palette differs from the selected NCLR")
        elif name not in (self.OPEN, self.CLOSE):
            if name == self.BEGIN:
                # The linked proxy setter has already populated the renderer.
                check("title renderer", x, self.addr["data_ov031_021b8534"])
                check("title renderer flag", self.word(x + 0x84) & 2, 2)
                self.transfers.append((name, self.word(x + 8), self.word(x + 12), self.word(x + 0x88) >> 16))
            return super().transfer(name, x, y, z, w)
        return 0

    def verify_slot(self, slot):
        i = slot.number
        cells, animation, group, timeline = slot.buffers[:4]
        owner = self.addr["data_ov031_021cab4c"]
        animator = self.addr["data_ov031_021caf8c"] + 0x1C0 + (i - 4) * 0x64
        proxy = self.addr["data_ov031_021cad5c"] + i * 0x14
        check("title work slot", self.word(self.addr["data_ov031_021b8440"] + i * 4), slot.work)
        check("title tile flag", self.word(self.addr["data_ov031_021cae3c"] + i * 0x24), 1)
        for offset, value in ((0, 4), (4, 1), (0x10, i * 0x200)):
            check("title palette proxy", self.word(proxy + offset), value)
        for offset, bank in zip(slot.bank_offsets, (cells, animation, group, timeline), strict=True):
            check("title retained bank", self.word(owner + offset), bank)
        check("title timeline", self.word(owner + 0x11C + (i - 4) * 4), timeline + 0x18)
        for offset, value in ((0x14, 0x1000), (0x1C, timeline + 0x30 + slot.sequence * nanr.SEQUENCE.size),
                              (0x34, group + 0x2C + slot.group * multicell.GROUP.size),
                              (0x38, animation + 0x18), (0x40, slot.work), (0x44, group + 0x18)):
            check(f"title slot {i} animator +{offset:#x}", self.word(animator + offset), value)
        for edge in (slot.work - len(GUARD), slot.work + slot.slots * self.STRIDE):
            if self.cpu.mem_read(edge, len(GUARD)) != GUARD:
                raise SystemExit(f"title slot {i}: allocation overrun")

    def call(self, name, arg):
        self.cpu.reg_write(UC_ARM_REG_R0, arg)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.run(self.addr[name], RETURN)
        check("title stack", self.cpu.reg_read(UC_ARM_REG_SP), STACK)

    def draw(self, bikes):
        context = self.addr["data_ov031_021caf8c"]
        self.calls.clear()
        self.transfers.clear()
        self.store(self.addr["data_ov031_021b8534"] + 0x84, 0)
        self.store(context, 1)
        self.call("func_ov031_0217b570", context)
        if self.calls:
            raise SystemExit("title bike drew while disabled")
        for slot in bikes:
            animator = context + 0x1C0 + (slot.number - 4) * 0x64
            check("disabled bike time", self.word(animator + 0x10), 0)
        self.store(context, 0)
        self.call("func_ov031_0217b570", context)
        expected, submissions = [], []
        for slot in bikes:
            i = slot.number
            cells, animation = slot.buffers[:2]
            calls, draws = self.expected_draw(slot.nodes, animation, cells, slot.work, (128, 80))
            expected.extend(calls)
            submissions.append((self.BEGIN, self.addr["data_ov031_021cae24"] + i * 0x24,
                                self.addr["data_ov031_021cad5c"] + i * 0x14, i))
            submissions.extend(draws)
            animator = context + 0x1C0 + (i - 4) * 0x64
            check("bike first tick", self.word(animator + 0x10), 0x1000 if slot.duration > 1 else 0)
        if self.calls != expected or self.transfers != submissions:
            raise SystemExit(f"title bike calls {self.calls}, submissions {self.transfers}")

    def load(self, selector, direct, menu):
        suffix = "EN" if selector else "j"
        slots = [TitleSlot(4, f"/RPG2D_TI/title_copyright_{suffix}", self.members)]
        if menu:
            slots.extend(TitleSlot(i, "/RPG2D_TI/title_bike", self.members) for i in (5, 6))
        cpu, addr = self.cpu, self.addr
        owner = addr["data_ov031_021cab4c"]
        work = addr["data_ov031_021b8440"]
        context = addr["data_ov031_021caf8c"]
        # The loader uses 0x258 bytes below the caller and builds paths at SP + 0x128.
        frame = 0x148 if menu else 0x30
        requests = [path for slot in slots for path in slot.requests]
        self.begin(requests, [STACK - frame - 0x130] * len(requests), direct)
        cpu.mem_write(owner, bytes(0x128))
        cpu.mem_write(context + 0x1C0, bytes(0x64 * len(slots)))
        self.store(addr["gGameState"] + 0x30, selector)
        for slot in slots:
            cpu.mem_write(addr["data_ov031_021cad5c"] + slot.number * 0x14, bytes(0x14))
            self.store(addr["data_ov031_021cae3c"] + slot.number * 0x24, 0)
            self.store(work + slot.number * 4, slot.old)

        cpu.reg_write(UC_ARM_REG_R0, context)
        if menu:
            base = addr["func_ov031_0217a4e0"]
            self.loaders = [(slot, base + offset) for slot, offset in zip(slots, (0x84, 0xE8, 0x15C), strict=True)]
            self.run(base, base + 0x17C, limit=60000)
            check("menu stack", cpu.reg_read(UC_ARM_REG_SP), STACK - frame)
            cpu.reg_write(UC_ARM_REG_SP, STACK)
        else:
            base = addr["func_ov031_0217919c"]
            self.loaders = [(slots[0], base + 0x80)]
            self.run(base, RETURN)
            check("copyright stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        io = self.DIRECT if direct else self.PACKED
        sync = ("Sound_Update", "func_02052f50")
        expected = [self.RELEASE, *io * 4, self.ALLOCATE, *io, *sync, self.TILES, self.RELEASE,
                    *io, self.FLUSH, *sync, self.OPEN, self.LOAD, self.CLOSE, self.RELEASE]
        releases = [p for slot in slots for p in (slot.old, *slot.buffers[4:])]
        if self.loaders or self.pending or self.calls != expected * len(slots) or self.released != releases:
            raise SystemExit(f"title calls {self.calls}, pending {self.pending}, released {self.released}")
        if menu:
            self.draw(slots[1:])
        for slot in slots:
            self.verify_slot(slot)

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
        return "; ".join(slot.summary() for slot in slots)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked builds to check")
    parser.add_argument("--rom", type=Path, help="title archive source, defaults to the first build")
    args = parser.parse_args()
    rom = args.rom or args.roots[0] / "yugioh2011_eur.nds"
    members = graphics_members(pac.nitrofs_files(rom.read_bytes()), ("RPG2D_TI",))
    for root in args.roots:
        replay = TitleReplay(root, members)
        for direct in (False, True):
            for selector in range(7):
                for menu in (False, True):
                    summary = replay.load(selector, direct, menu)
                    print(f"{root} menu={int(menu)} direct={int(direct)} selector={selector}: "
                          f"{summary} OK")


if __name__ == "__main__":
    main()
