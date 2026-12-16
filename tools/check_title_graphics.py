#!/usr/bin/env python3
"""Replay the BYYP copyright sprite load and cleanup in linked overlays 31 and 28.

    python tools/check_title_graphics.py build/eur build/eur/shift-ov031
    python tools/check_title_graphics.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import struct
from pathlib import Path

import nclr
import pac
from check_rpg_paths import (
    RETURN,
    STACK,
    MulticellBuffers,
    SpriteReplay,
    graphics_members,
)
from check_shift import check
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_SP


class CopyrightReplay(MulticellBuffers):
    TILES = SpriteReplay.TILES
    FLUSH = "DC_FlushRange"
    BEGIN, LOAD, END = "GXS_BeginLoadOBJExtPltt", "GXS_LoadOBJExtPltt", "GXS_EndLoadOBJExtPltt"
    HOOKS = (TILES, FLUSH, BEGIN, LOAD, END)

    def transfer(self, name, x, y, z, w):
        if name == self.TILES:
            check("title tile data", x, self.BUFFERS[4] + 0x18)
            check("title tile offset", y, 0)
            check("title tile engine", z, 2)
            check("title tile proxy", w, self.addr["data_ov031_021cae24"] + 4 * 0x24)
        elif name in (self.FLUSH, self.LOAD):
            check("title color data", x, self.BUFFERS[5] + 0x28)
            if name == self.LOAD:
                check("title palette offset", y, 0x800)
            check("title palette size", z if name == self.LOAD else y, 0x200)
            if self.cpu.mem_read(x, 0x200) != self.colors:
                raise SystemExit(f"{name}: palette differs from the selected NCLR")
        return 0

    def load(self, selector, direct, menu):
        suffix = "EN" if selector else "j"
        stem = f"/RPG2D_TI/title_copyright_{suffix}"
        requests = [stem + ".LZ" + ext for ext in ("NCER", "NANR", "NMCR", "NMAR", "NCGR", "NCLR")]
        palette = self.members[requests[-1][1:].lower()]
        offsets = nclr.color_offsets(palette)
        if len(offsets) != 256 or min(offsets.values()) != 0x28:
            raise ValueError(f"{stem}: expected a single 256-color palette")
        self.colors = palette[0x28:0x228]
        self.slots = 1
        cpu, addr = self.cpu, self.addr
        owner = addr["data_ov031_021cab4c"]
        work = addr["data_ov031_021b8440"] + 4 * 4
        context = addr["data_ov031_021caf8c"]
        proxy = addr["data_ov031_021cad5c"] + 4 * 0x14
        # The loader uses 0x258 bytes below the caller and builds paths at SP + 0x128.
        frame = 0x148 if menu else 0x30
        self.begin(requests, [STACK - frame - 0x130] * 6, direct)
        cpu.mem_write(owner, bytes(0x120))
        cpu.mem_write(context + 0x1C0, bytes(0x64))
        cpu.mem_write(proxy, bytes(0x14))
        self.store(addr["data_ov031_021cae3c"] + 4 * 0x24, 0)
        self.store(addr["gGameState"] + 0x30, selector)
        # Exercise replacement of a previous allocation in slot four.
        old = self.WORK + 0x1000
        self.store(work, old)
        cpu.reg_write(UC_ARM_REG_R0, context)
        if menu:
            # Stop after the timeline store, before slot five replaces the active slot.
            start = addr["func_ov031_0217a4e0"]
            self.run(start, start + 0x8C)
            check("menu stack", cpu.reg_read(UC_ARM_REG_SP), STACK - frame)
            cpu.reg_write(UC_ARM_REG_SP, STACK)
        else:
            self.run(addr["func_ov031_0217919c"], RETURN)

        io = self.DIRECT if direct else self.PACKED
        sync = ("Sound_Update", "func_02052f50")
        expected = [self.RELEASE, *io * 4, self.ALLOCATE, *io, *sync, self.TILES, self.RELEASE,
                    *io, self.FLUSH, *sync, self.BEGIN, self.LOAD, self.END, self.RELEASE]
        cells, animation, group, timeline, tiles, colors = self.BUFFERS
        if self.pending or self.calls != expected or self.released != [old, tiles, colors]:
            raise SystemExit(f"{stem}: calls {self.calls}, pending {self.pending}, released {self.released}")
        check("title work slot", self.word(work), self.WORK)
        check("title tile flag", self.word(addr["data_ov031_021cae3c"] + 4 * 0x24), 1)
        for offset, value in ((0, 4), (4, 1), (0x10, 0x800)):
            check("title palette proxy", self.word(proxy + offset), value)
        for offset, bank in zip((0xB0, 0xAC, 0xA8, 0xA4), self.BUFFERS[:4]):
            check("title retained bank", self.word(owner + offset), bank)
        for offset, value in ((0x1C, timeline + 0x30), (0x34, group + 0x2C),
                              (0x38, animation + 0x18), (0x40, self.WORK), (0x44, group + 0x18)):
            check("title animator", self.word(context + 0x1C0 + offset), value)
        check("title timeline", self.word(owner + 0x11C), timeline + 0x18)

        # Call cleanup independently with only the copyright banks populated.
        cleanup = "func_ov031_02179288" if menu else "func_ov031_02179250"
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.run(addr[cleanup], RETURN)
        if self.released != [old, tiles, colors, cells, animation, group, timeline]:
            raise SystemExit(f"{cleanup}: unexpected releases {self.released}")
        check("separate work allocation", self.word(work), self.WORK)
        cpu.reg_write(UC_ARM_REG_R0, 4)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.run(addr["func_ov031_021672d8"], RETURN)
        check("title release count", len(self.released), 8)
        check("title work release", self.released[-1], self.WORK)
        check("empty title slot", self.word(work), 0)
        return stem, struct.unpack_from("<H", self.colors, 2)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked builds to check")
    parser.add_argument("--rom", type=Path, help="title archive source, defaults to the first build")
    args = parser.parse_args()
    rom = args.rom or args.roots[0] / "yugioh2011_eur.nds"
    members = graphics_members(pac.nitrofs_files(rom.read_bytes()), ("RPG2D_TI",))
    for root in args.roots:
        replay = CopyrightReplay(root, members)
        for direct in (False, True):
            for selector in range(7):
                for menu in (False, True):
                    stem, color = replay.load(selector, direct, menu)
                    print(f"{root} menu={int(menu)} direct={int(direct)} selector={selector}: "
                          f"{stem}, color[1]={color:#06x} OK")


if __name__ == "__main__":
    main()
