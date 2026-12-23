"""Run type 4 scripts against a linked BYYP ARM9 with isolated RAM and display registers."""

import argparse
import struct
from pathlib import Path

import ntbg
import pac
from check_display_cells import ARGS, BUFFER, DEST, SCRATCH, SOURCE, Machine, expect
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

IO = 0x04000000
PALETTE = 0x05000000
STRIDE = 0xE4
END = 0xF0000000
KEEP = 0x80000000
DESC = SOURCE + 0x200
PREFIX = SOURCE + 0x300
NAME = SOURCE + 0x320
HOOKS = (
    "Heap_Alloc", "Heap_Free", "DC_FlushRange", "GX_LoadBGPltt", "GXS_LoadBGPltt",
    *(engine + op + "BGExtPltt" for engine in ("GX_", "GXS_") for op in ("BeginLoad", "Load", "EndLoad")),
)


class Backgrounds(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=HOOKS)
        self.cpu.mem_map(IO + 0x1000, 0x1000)
        self.cpu.mem_map(PALETTE, 0x1000)
        self.state = self.addr["sScriptState"]
        self.request = self.state + 0x12B4
        self.pool = self.read(self.addr["ScriptBg_InitPool"] + 0x3C)
        self.call("ScriptState_Init", 1)
        self.cpu.mem_write(PREFIX, b"bg/\0")
        self.cpu.mem_write(NAME, b"test.ntbg\0")

    def hook(self, cpu, pc, size, name):
        if name in ("Heap_Alloc", "Heap_Free"):
            return super().hook(cpu, pc, size, name)
        src, dest, length = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "DC_FlushRange":
            self.events.append((name, src, dest))
        elif "Begin" in name or "End" in name:
            self.events.append((name,))
        else:
            self.events.append((name, dest, bytes(cpu.mem_read(src, length))))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def read(self, address, size=4):
        return int.from_bytes(self.cpu.mem_read(address, size), "little")

    def write(self, address, *values):
        self.cpu.mem_write(address, struct.pack(f"<{len(values)}I", *values))

    def run(self, *commands, stop=None):
        self.write(SOURCE, *commands, END)
        self.write(SCRATCH, SOURCE)
        check("run", self.call("ScriptBg_Run", SCRATCH), 1)
        check("command pointer", self.read(SCRATCH), SOURCE + 4 * (len(commands) if stop is None else stop))

    def lifecycle(self):
        count = self.read(self.addr["sScriptDefaultInitArgs"] + 16)
        check("default background count", count, 8)
        self.call("ScriptBg_InitPool", 0)
        check("empty pool", self.call("ScriptBg_Create", SOURCE), 0)
        self.call("ScriptBg_FreePool")
        self.events.clear()
        self.cpu.mem_write(SCRATCH, b"\xCC" * (count * STRIDE + 4))
        self.call("ScriptBg_InitPool", count)
        expect("allocation", self.events, [("alloc", count * STRIDE, 4, 0)])
        check("pool", self.read(self.pool), SCRATCH)
        check("capacity", self.read(self.pool + 4), count)
        expect("pool cleared on init", not any(self.cpu.mem_read(SCRATCH, count * STRIDE)), True)
        check("guard", self.read(SCRATCH + count * STRIDE), 0xCCCCCCCC)
        self.write(SOURCE, 0xF1000000, SOURCE + 12, 4, END)
        check("object list", self.call("Script_CreateObjects", DEST, SOURCE), 1)
        check("type 4 dispatch", self.read(DEST + 0x1C), SCRATCH)
        for i in range(1, count):
            check("stride", self.call("ScriptBg_Create", SOURCE), SCRATCH + i * STRIDE)
        check("full pool", self.call("ScriptBg_Create", SOURCE), 0)
        self.write(SCRATCH + 4, 123)
        check("delete", self.call("ScriptBg_Delete", SCRATCH), 1)
        check("double delete", self.call("ScriptBg_Delete", SCRATCH), 0)
        check("reuse", self.call("ScriptBg_Create", SOURCE), SCRATCH)
        expect("cleared slot", self.cpu.mem_read(SCRATCH + 4, STRIDE - 4), bytes(STRIDE - 4))
        self.allocation = BUFFER

    def layers(self):
        for layer in range(8):
            control = IO + (layer // 4) * 0x1000
            index = layer % 4
            bit = 0x100 << index
            reg = control + 8 + 2 * index
            scroll = control + 16 + 4 * index
            for bank in (0x20, 0):
                self.cpu.mem_write(self.addr["data_0213e272"], struct.pack("<H", bank))
                for base in (IO, IO + 0x1000):
                    self.write(base, 0xA5A51055)
                    self.cpu.mem_write(base + 8, b"\xFF" * 24)
                self.write(DESC, 0, 0, 0x201, 0x4040, 0x22, 32, 48, 0, 3)
                self.run(0x84000000 | layer, 0x80000000, DESC, 0x88000002,
                         0x86000000, 0x0201FFFD, 0)
                upper = index < 2 and (layer >= 4 or bank != 0x20)
                expected = 0x80CA | (index << 9) | (upper << 13)
                check("BG control", self.read(reg, 2), expected)
                check("visibility", self.read(control), 0xA5A51055 | bit)
                check("other engine", self.read(control ^ 0x1000), 0xA5A51055)
                check("target layer", self.read(SCRATCH + 0xA4, 2) & 31, 16 + layer + (layer >= 4))
                slot = index + (2 if upper else 0)
                check("map and palette slot", self.read(SCRATCH + 0xA8) & 0x1FFFF, 2 | (3 << 7) | (slot << 14))
                self.call("ScriptBg_Draw", SCRATCH)
                check("signed scroll", self.read(scroll), 0x01FF0003)
                check("other scroll", self.read(scroll ^ 0x1000), 0xFFFFFFFF)
                self.run(0x85000000)
                check("hidden", self.read(control), 0xA5A51055)
                self.run(0x85000001, 0x83000000)
                check("release", self.read(control), 0xA5A51055)
                self.write(scroll, 1234)
                self.call("ScriptBg_Draw", SCRATCH)
                check("inactive scroll", self.read(scroll), 1234)

        for layer in (8, 0xFFFF):
            before = self.cpu.mem_read(IO, 0x1020)
            self.run(0x84000000 | layer, 0x80000000, DESC, 0x88000003, 0x85000001)
            self.call("ScriptBg_Draw", SCRATCH)
            expect("out-of-range layer writes", self.cpu.mem_read(IO, 0x1020) == before, True)

    def movement(self):
        self.write(DESC, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        self.run(0x84000000, 0x80000000, DESC, 0x87010002, 0x00060004, 0)
        check("track active", self.read(SCRATCH + 0xD3, 1), 1)
        check("slot 1", self.read(SCRATCH + 0xD0, 2), 1)
        for frame in (1, 2):
            self.call("ScriptState_AdvanceFrame")
            self.call("ScriptBg_Run", SCRATCH)
            expect("interpolation", struct.unpack("<3i", self.cpu.mem_read(SCRATCH + 0xB8, 12)),
                   (32 * frame, 48 * frame, 0))
        check("finished slot", self.read(self.state + 0x58), 0xFFFFFFFF)
        self.run(0x87010003, 0x00030002, 0, 0x83000000)
        check("released slot", self.read(self.state + 0x58), 0xFFFFFFFF)
        check("track reset", self.read(SCRATCH + 0xD0, 2), 0xFFFF)
        check("track stopped", self.read(SCRATCH + 0xD3, 1), 0)

    def queue(self):
        self.write(DESC, PREFIX, NAME, 1, 0x4040, 32, 0, 0, 0, 2)
        self.run(0x84000004, 0x81000000, DESC, 32, KEEP, 0x71000000, stop=5)
        check("original descriptor", self.read(SCRATCH + 0x8C), DESC)
        check("one request", self.read(self.state + 0x3474, 2), 1)
        check("load type", self.read(self.request), 1)
        expect("path", self.cpu.mem_read(self.request + 4, 13), b"bg/test.ntbg\0")
        expect("load parameters", struct.unpack("<6I", self.cpu.mem_read(self.request + 0x24, 24)),
               (96, 32, SCRATCH + 0x90, self.addr["ScriptBg_FinishLoad"] | 1, SCRATCH, 0))
        self.call("ScriptBg_Run", SCRATCH)
        check("still waiting", self.read(SCRATCH), SOURCE + 20)
        check("waiting flags", self.read(SCRATCH + 0xE2, 2), 0x17)
        self.call("ScriptBg_FinishLoad", SCRATCH)
        self.call("ScriptBg_Run", SCRATCH)
        check("resumed", self.read(SCRATCH), SOURCE + 24)
        check("loading cleared", self.read(SCRATCH + 0xE2, 2), 7)
        self.run(0x82000000, 4, 8, 0x82000000, KEEP, 16)
        check("relative characters", self.read(SCRATCH + 0x74), 0x4044)
        check("relative palette", self.read(SCRATCH + 0x78), 48)
        # Direct, table and state-word paths must each replace the same queue entry.
        self.cpu.mem_write(NAME + 64, b"table.ntbg\0")
        self.cpu.mem_write(NAME + 96, b"state.ntbg\0")
        self.call("ScriptState_SetWord", 3, NAME + 96)
        self.write(NAME + 32, NAME, NAME + 64)
        for image, path in (
            ((0x4E000000, NAME), b"test.ntbg\0"),
            ((0x4E010001, NAME + 32), b"table.ntbg\0"),
            ((0x4E020003,), b"state.ntbg\0"),
        ):
            self.run(*image)
            check("replacement", self.read(self.state + 0x3474, 2), 1)
            expect("no prefix", self.cpu.mem_read(self.request + 4, len(path)), path)
        self.run(0x83000000)
        check("cancel callback and argument", self.read(self.request + 0x30, 8), 0)
        check("cancel target", self.read(SCRATCH + 0x9C, 6), 0xFFFFFFFFFFFF)
        check("cancel keeps loading", self.read(SCRATCH + 0xE2, 2), 0x14)
        # A null name bypasses the queue. An empty path reaches it and fails,
        # but the caller sets loading anyway. Two skipped offsets bypass it too.
        for flags, name, queued, pending in (
            (12, NAME, 0, 0), (4, NAME, 1, 16), (8, NAME, 1, 16), (0, 0, 0, 0), (0, NAME + 16, 0, 16),
        ):
            self.call("ScriptState_Init", 1)
            self.write(DESC, 0, name, 0, 0, 0, 0, 0, 0, flags)
            self.run(0x80000000, DESC)
            check("request count", self.read(self.state + 0x3474, 2), queued)
            check("pending bit", self.read(SCRATCH + 0xE2, 2), 7 | pending)

    def palettes(self):
        fill = (0x6F000000, 6, 8, 0x00020001, 3)
        for layer, engine in ((2, "GX_"), (5, "GXS_")):
            for extended in (0, 1):
                self.call("ScriptState_Init", 1)
                self.write(DESC, 0, NAME, 0, 0, 32, 0, 0, 0, extended)
                self.events.clear()
                self.run(0x84000000 | layer, 0x80000000, DESC, *fill, stop=3)
                expect("defer palette", self.events, [])
                self.call("ScriptBg_FinishLoad", SCRATCH)
                self.call("ScriptBg_Run", SCRATCH)
                check("after fill", self.read(SCRATCH), SOURCE + 32)
                colors = b"\x41\x0c" * 4
                if extended:
                    offset = 38 + (2 if layer == 2 else 3) * 0x2000
                    upload = [(engine + "BeginLoadBGExtPltt",), (engine + "LoadBGExtPltt", offset, colors),
                              (engine + "EndLoadBGExtPltt",)]
                else:
                    upload = [(engine + "LoadBGPltt", 38, colors)]
                expect("palette operations", self.events, [
                    ("alloc", 8, 4, 0), ("DC_FlushRange", BUFFER, 8), *upload, ("free", BUFFER),
                ])

        # Use a cached palette to exercise the signed brightness path without file I/O.
        self.call("ScriptState_Init", 1)
        self.write(DESC, 0, 0, 0, 0, 0, 0, 0, 0, 0)
        self.run(0x84000000, 0x80000000, DESC, 0x6E000000, 0, 0, 0)
        self.write(SCRATCH + 0xD4, DEST)
        self.cpu.mem_write(DEST, b"\x10\x42" * 16)
        for brightness, peak in ((8, 23), (-8, 8)):
            self.run(0x70000000, 0x40000 | (brightness & 0xFFFF))
            for component in (16, (16 + peak) // 2, peak, (16 + peak) // 2):
                self.events.clear()
                self.call("ScriptBg_Draw", SCRATCH)
                expect("brightness", self.events[2], ("GX_LoadBGPltt", 0, struct.pack("<H", component * 1057) * 16))
            check("pulse restart", self.read(SCRATCH + 0xE0, 2), 0)
        self.run(0x70000000, 0xFFFF0000)
        check("discarded palette", self.read(SCRATCH + 0xD4), 0)
        expect("palette free", self.events[-1], ("free", DEST))

    def image_palettes(self, root):
        """Load a 16- and a 256-color background through the brightness command."""
        archives = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        trunk = dict(pac.parse_pac(archives["Data_arc_pac/trunk.pac"]))
        file = BUFFER + 0x1000

        def load(cpu, pc, size, data):
            path, align, flags = (cpu.reg_read(reg) for reg in ARGS[:3])
            name = bytes(cpu.mem_read(path, 32)).split(b"\0", 1)[0].decode("ascii")
            self.events.append(("load", name, align, flags))
            cpu.mem_write(file, ntbg.decode(trunk[name.removeprefix("/trunk/")]))
            cpu.reg_write(ARGS[0], file)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        pc = self.addr["File_Load"]
        self.cpu.hook_add(UC_HOOK_CODE, load, begin=pc, end=pc)
        for layer, engine, name, count in (
            (2, "GX_LoadBGPltt", "detail_base01.lz5bg", 16),
            (5, "GXS_LoadBGPltt", "detail_base03.lz5bg", 256),
        ):
            image = ntbg.decode(trunk[name])
            offsets = ntbg.color_offsets(image)
            check("source color count", len(offsets), count)
            start = offsets[0,]
            colors = image[start:start + 2 * count]
            path = "/trunk/" + name
            self.call("ScriptState_Init", 1)
            self.cpu.mem_write(NAME, path.encode("ascii") + b"\0")
            self.write(DESC, 0, NAME, int(count == 256), 0, 0, 0, 0, 0, 0)
            self.run(0x84000000 | layer, 0x80000000, DESC)
            self.call("ScriptBg_FinishLoad", SCRATCH)
            self.allocation = BUFFER
            self.events.clear()
            self.run(0x70000000, 0x50008)
            expect("read initial colors", self.events, [
                ("alloc", len(colors), 4, 0), ("load", path, 4, 0), ("free", file),
            ])
            check("cache pointer", self.read(SCRATCH + 0xD4), BUFFER)
            expect("cached PALT", self.cpu.mem_read(BUFFER, len(colors)), colors)
            self.allocation = BUFFER + 512

            # For an odd duration the two middle frames share the peak.
            def blend(word, step):
                result = 0
                for shift in (0, 5, 10):
                    value = (word >> shift) & 31
                    peak = (31 + value) // 2
                    result |= (value + (peak - value) * step // 2) << shift
                return result

            for step in (0, 1, 2, 2, 1):
                self.events.clear()
                self.call("ScriptBg_Draw", SCRATCH)
                expected = struct.pack(f"<{count}H", *(blend(v, step) for v, in struct.iter_unpack("<H", colors)))
                expect("pulse", self.events, [
                    ("alloc", len(colors), 4, 0), ("DC_FlushRange", BUFFER + 512, len(colors)),
                    (engine, 0, expected), ("free", BUFFER + 512),
                ])
            expect("unmodified PALT", self.cpu.mem_read(BUFFER, len(colors)), colors)
            check("pulse restart", self.read(SCRATCH + 0xE0, 2), 0)
            self.run(0x70000000, 0xFFFF0000)
            expect("released cache", self.events[-1], ("free", BUFFER))

    def cleanup(self):
        self.events.clear()
        for address in (PALETTE, PALETTE + 0x400):
            self.write(address, 0xABCD1234)
        self.call("ScriptBg_FreePool")
        for address in (PALETTE, PALETTE + 0x400):
            check("backdrop cleared", self.read(address), 0xABCD0000)
        check("pool cleared", self.read(self.pool), 0)
        expect("pool free", self.events, [("free", SCRATCH)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path, help="linked BYYP build directories")
    for root in parser.parse_args().roots:
        bg = Backgrounds(root)
        bg.lifecycle()
        bg.layers()
        bg.movement()
        bg.queue()
        bg.palettes()
        bg.cleanup()
        Backgrounds(root).image_palettes(root)
        print(f"{root}: script backgrounds OK: 8 layers, movement, loads, cancellation and NTBG palettes")


if __name__ == "__main__":
    main()
