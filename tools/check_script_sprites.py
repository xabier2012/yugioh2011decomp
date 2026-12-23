"""Run type 5 script lifetimes, load requests and both OBJ engines on linked BYYP code."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, SOURCE, Machine, expect
from check_shift import check
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

IO = 0x04000000
OAM = 0x07000000
STRIDE = 0x138
END = 0xF0000000
HIDDEN = struct.pack("<I", 192) * 256
DESC = SOURCE + 0x200
PREFIX = SOURCE + 0x300
NAME = SOURCE + 0x320
HOOKS = ("G3X_Reset", "Heap_Alloc", "Heap_Free", "DC_FlushRange", "Display_ClearSprites",
         "Display_FlushSprites", "ScriptSprite_DrawCells", "ScriptSprite_UpdatePalette")


class Sprites(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=HOOKS)
        self.cpu.mem_map(IO + 0x1000, 0x1000)
        self.cpu.mem_map(OAM, 0x1000)
        self.cpu.mem_map(0x05000000, 0x1000)
        self.write(self.addr["gGxDmaChannel"], 0xFFFFFFFF)
        self.call("Script_Init")
        self.pool = self.read(self.addr["ScriptSprite_InitPool"] + 0x84)
        self.state = self.addr["sScriptState"]
        self.cpu.mem_write(PREFIX, b"obj/\0")
        self.cpu.mem_write(NAME, b"test.ntbg\0")
        self.cpu.mem_write(NAME + 32, b"\0")

    def hook(self, cpu, pc, size, name):
        if name == "G3X_Reset":
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
            return
        if name == "Heap_Alloc":
            length = cpu.reg_read(ARGS[0])
            super().hook(cpu, pc, size, name)
            self.allocation += (length + 0x1F) & ~0xF
            return
        if name == "Heap_Free":
            return super().hook(cpu, pc, size, name)
        self.events.append((name, cpu.reg_read(ARGS[0])))
        if name in ("DC_FlushRange", "ScriptSprite_UpdatePalette"):
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def read(self, address, size=4):
        return int.from_bytes(self.cpu.mem_read(address, size), "little")

    def write(self, address, *values):
        self.cpu.mem_write(address, struct.pack(f"<{len(values)}I", *values))

    def set_flags(self, obj, value):
        self.cpu.mem_write(obj + 0x136, struct.pack("<H", value))

    def lifecycle(self):
        count = self.read(self.addr["sScriptDefaultInitArgs"] + 5 * 4)
        check("default sprite count", count, 128)
        check("default buffer management", self.call("Script_GetOption", 0), 0)
        self.write(IO, 0xA0100001)
        self.write(IO + 0x1000, 0xC0300012)
        for capacity in (0, count):
            start = self.allocation
            size = capacity * STRIDE
            self.cpu.mem_write(start, b"\xCC" * (size + 4))
            self.events.clear()
            check("init", self.call("ScriptSprite_InitPool", capacity), 1)
            expect("allocation", self.events, [("alloc", size, 4, 0)])
            check("array", self.read(self.pool), start)
            check("count", self.read(self.pool + 4), capacity)
            if size:
                expect("init clear", any(self.cpu.mem_read(start, size)), False)
            for i in range(capacity):
                check("first free", self.call("ScriptSprite_Create", SOURCE), start + i * STRIDE)
            before = self.cpu.mem_read(start, size + 4)
            check("full pool", self.call("ScriptSprite_Create", SOURCE), 0)
            expect("rejection", self.cpu.mem_read(start, size + 4), before)
            if capacity:
                self.release(start + size - STRIDE)
            self.events.clear()
            check("flush", self.call("ScriptSprite_Flush"), 1)
            expect("no display calls", self.events, [])
            check("free", self.call("ScriptSprite_FreePool"), 1)
            expect("release live entries", self.events, [("free", 0)] * capacity + [("free", start)])
            check("released pool", self.read(self.pool), 0)
            check("guard", self.read(start + size), 0xCCCCCCCC)
        check("main unchanged", self.read(IO), 0xA0100001)
        check("sub unchanged", self.read(IO + 0x1000), 0xC0300012)

    def release(self, obj):
        slot = self.state + 0x48 + 3 * 16
        for single, files in ((False, (0x1234, 0x5678)), (False, (0, 0x5678)), (True, (0, 0))):
            self.write(slot, 3)
            self.write(obj + 0x98, 0x4321, *files)
            self.write(obj + 0x120, 0x01000003, 0x9876)
            self.set_flags(obj, 7 if single else 3)
            self.events.clear()
            if not single:
                self.call("ScriptSprite_Draw", obj)
                expect("cell dispatch", self.events, [("ScriptSprite_DrawCells", obj)])
                self.events.clear()
            check("delete", self.call("ScriptSprite_Delete", obj), 1)
            check("already vacant", self.call("ScriptSprite_Delete", obj), 0)
            owned = [] if single else [0x4321, *filter(None, files)]
            expect("unique frees", self.events, [("free", ptr) for ptr in (*owned, 0x9876)])
            check("released slot", self.read(slot), 0xFFFFFFFF)
            check("track reset", self.read(obj + 0x120), 0xFFFF)
            check("palette", self.read(obj + 0x124), 0)
            check("inactive", self.read(obj + 0x136, 2), 6 if single else 2)
            check("reuse last slot", self.call("ScriptSprite_Create", SOURCE), obj)
            expect("cleared slot", self.cpu.mem_read(obj + 4, STRIDE - 4), bytes(STRIDE - 4))

    def scene(self):
        # Enable OBJ buffer management. First skip all 2D and 3D pools, then enable 2D.
        self.call("Script_SetOption", 0, 1)
        self.call("Script_SetOption", 1, 1)
        self.call("Script_SetOption", 2, 1)
        self.write(SOURCE, 0xF1000000, END)
        ctx = self.call("Script_Start", SOURCE)
        check("skipped 2D pool", self.read(self.pool), 0)
        self.call("Script_Resume", ctx)
        self.call("Script_Stop", ctx)
        self.call("Script_SetOption", 2, 0)
        self.write(IO, 0xA0100001)
        self.write(IO + 0x1000, 0xC0300012)
        self.write(SOURCE, 0xF1000000, SOURCE + 0x40, 5, SOURCE + 0x60, 5, END)
        for i in range(2):
            # Select screen, configure an 8x8 sprite, wait for the queue, end.
            self.write(SOURCE + 0x40 + i * 32, 0x97000000 + i, 0x90000000, DESC + i * 36, 0x71000000, END)
            self.write(DESC + i * 36, 0 if i else PREFIX, NAME, i, 128 * (i + 3),
                       1024 if i else 32, (8 + i) << 4, (9 + i) << 4, 0, 0)
        ctx = self.call("Script_Start", SOURCE)
        base = self.read(self.pool)
        buffers = [self.call("Display_GetBuffer", display) for display in (1, 2)]
        check("managed main", self.read(IO), 0xA0200011)
        check("managed sub", self.read(IO + 0x1000), 0xC0200012)
        for target in (4, 9):
            check("OBJ boundary", self.call("Display_GetTargetValue", target), 2)
        check("resume", self.call("Script_Resume", ctx), 1)
        self.call("Script_Update")
        self.call("Script_Update")
        check("two requests", self.read(self.state + 0x3474, 2), 2)
        for i, path in enumerate((b"obj/test.ntbg", b"test.ntbg")):
            obj = base + i * STRIDE
            check("type 5 dispatch", self.read(ctx + 0x1C + 12 * i), obj)
            check("original descriptor", self.read(obj + 0x8C), DESC + i * 36)
            check("waiting", self.read(obj), SOURCE + 0x4C + i * 32)
            check("loading", self.read(obj + 0x136, 2), 0x47)
            request = self.state + 0x12B4 + 0x3C * i
            check("type", self.read(request), 2)
            expect("path", self.cpu.mem_read(request + 4, 32), path.ljust(32, b"\0"))
            expect("request fields", struct.unpack("<6I", self.cpu.mem_read(request + 0x24, 24)),
                   (128 * (i + 3), 1024 if i else 32, obj + 0x94, self.addr["ScriptSprite_FinishLoad"] | 1, obj, 0))
            # Complete only the callback, without reading a file.
            self.call("ScriptSprite_FinishLoad", obj)
            check("callback", self.read(obj + 0x136, 2), 7)
        self.call("Script_Update")
        for i in range(2):
            check("resumed", self.read(base + i * STRIDE), SOURCE + 0x50 + i * 32)

        clear = [("Display_ClearSprites", 1), ("Display_ClearSprites", 2)]
        flush = [("Display_FlushSprites", 1), ("DC_FlushRange", buffers[0]),
                 ("Display_FlushSprites", 2), ("DC_FlushRange", buffers[1])]
        self.events.clear()
        self.call("Script_Draw")
        expect("frame order", self.events, flush + clear)
        for i, attrs in enumerate(((5, 4, 0x1003), (0x2006, 5, 0x2004))):
            expected = struct.pack("<3H", *attrs) + HIDDEN[6:]
            expect("OAM", self.cpu.mem_read(OAM + i * 0x400, 0x400), expected)
            expect("work buffer", self.cpu.mem_read(buffers[i], 0x400), HIDDEN)
        self.draw_flags(base, buffers[0])
        self.events.clear()
        check("stop", self.call("Script_Stop", ctx), 1)
        expect("shutdown order", [e for e in self.events if e[0] != "free"], clear + flush)
        expect("released OBJ buffers", [ptr for name, ptr in self.events if name == "free" and ptr in buffers], buffers)
        expect("hidden on shutdown", self.cpu.mem_read(OAM, 0x800), HIDDEN * 2)
        check("released pool", self.read(self.pool), 0)

    def draw_flags(self, obj, buffer):
        # With both wait and loading set, drawing is blocked but palette updates still run.
        for flags, palette, draws, updates in (
            (6, 0, 0, False), (5, 0, 0, False), (0x67, 0, 0, False), (0x77, NAME, 0, True),
            (0x17, 0, 1, False), (0x27, 0, 1, False), (0x47, 0, 1, False),
        ):
            self.call("Display_ClearSprites", 1)
            self.set_flags(obj, flags)
            self.write(obj + 0x124, palette)
            self.events.clear()
            check("draw", self.call("ScriptSprite_Draw", obj), 1)
            check("queued sprites", self.read(buffer + 0xA00, 2), draws)
            expect("palette dispatch", self.events, [("ScriptSprite_UpdatePalette", obj)] if updates else [])
        self.set_flags(obj, 7)

    def rejected(self):
        # A null name and disabled destinations bypass the queue. An empty path reaches it.
        self.call("ScriptSprite_InitPool", 1)
        obj = self.call("ScriptSprite_Create", SOURCE)
        for name, flags, expected in ((0, 0, 7), (NAME, 12, 7), (NAME + 32, 0, 0x47)):
            self.write(DESC, 0, name, 0, 0x180, 32, 0, 0, 0, flags)
            self.call("ScriptSprite_ConfigureObj", obj, DESC)
            check("no request", self.read(self.state + 0x3474, 2), 0)
            check("loading after skip or rejection", self.read(obj + 0x136, 2), expected)
        self.call("ScriptSprite_FreePool")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path, help="linked BYYP build directories")
    for root in parser.parse_args().roots:
        sprites = Sprites(root)
        sprites.lifecycle()
        sprites.rejected()
        sprites.scene()
        print(f"{root}: script sprites OK: 128 slots, cell and OBJ release, queue, main and sub OAM")


if __name__ == "__main__":
    main()
