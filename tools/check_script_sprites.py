"""Run type 5 script lifetimes, load requests and both OBJ engines on linked BYYP code."""

import argparse
import struct
from pathlib import Path

import card_picture
import lz
import ntbg
import pac
from check_card_pictures import DATA_PATH, INDEX_PATH
from check_display_cells import (
    ARGS,
    FILES,
    ITEM_TYPES,
    SCRATCH,
    SOURCE,
    VRAM,
    Machine,
    animation,
    expect,
    item_files,
)
from check_shift import check
from unicorn import UC_HOOK_CODE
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
        for screen in (0, 1):
            self.shapes(base + screen * STRIDE, screen)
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

    def shapes(self, obj, screen):
        # Standard OBJ shape/size pairs in hardware order, independent of the ROM table.
        sizes = ((8, 8), (16, 16), (32, 32), (64, 64),
                 (16, 8), (32, 8), (32, 16), (64, 32),
                 (8, 16), (8, 32), (16, 32), (32, 64))
        self.write(obj + 0x108, 5 << 4, 7 << 4)
        self.write(obj + 0x128, screen | (2 << 16))
        self.write(obj + 0x90, 3)
        for color in (0, 1):
            # Exercise translucent mode on the sub engine.
            self.set_flags(obj, 7 | (screen << 3))
            for shape, (width, height) in enumerate(sizes):
                self.call("Display_ClearSprites", screen + 1)
                self.write(obj + 0x70, color | (shape << 8), 384, 5 * (512 if color else 32))
                check("draw frame", self.call("ScriptSprite_DrawObj", obj), 1)
                self.call("Display_FlushSprites", screen + 1)
                a = ((7 - height // 2) & 255) | screen << 10 | color << 13 | (shape // 4) << 14
                b = ((5 - width // 2) & 511) | (shape % 4) << 14
                tile = 3 + (3 * width * height * (1 + color) // 256)
                expected = struct.pack("<3H", a, b, 0x5800 | tile) + HIDDEN[6:]
                expect(f"OBJ {screen}/{color}/{shape}", self.cpu.mem_read(OAM + screen * 0x400, 0x400),
                       expected)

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

    def playback(self):
        """Use the two-frame fixture to check all 24 player slots in the script object."""
        animation(self)
        obj = SOURCE + 0x800
        self.cpu.mem_write(obj, bytes(STRIDE))
        self.write(obj + 0x70, 24 << 8)
        self.write(obj + 0x98, SCRATCH)
        self.write(obj + 0x104, 0xFFFFFFFF)
        # Duplicate the initialized player. The frame and cell pointers refer to the same banks.
        player = bytes(self.cpu.mem_read(SCRATCH, 0x58))
        self.cpu.mem_write(SCRATCH, player * 24)
        self.call("ScriptSprite_SetCellPlayback", obj, 1, 0, 0xFFFFFFFF, 1)
        for index, loop in ((21, 1), (22, 0), (23, 1)):
            self.call("ScriptSprite_SetCellPlayback", obj, 0, loop, index, 1)
        self.call("ScriptSprite_SetCellMask", obj, 21, 0)
        check("one masked cell", self.read(obj + 0x104), 0xFFDFFFFF)
        for tick in (1, 2, 3):
            self.call("ScriptSprite_TickCells", obj)
            for i in range(24):
                address = SCRATCH + i * 0x58
                # 0..20 are paused, 21 is masked, 22 holds the last frame and 23 restarts.
                frame = 0 if i == 23 and tick >= 2 else 1
                active = int(i != 22 or tick == 1)
                time = 0x1000 if (i >= 22 and tick == 1) or (i == 23 and tick == 3) else 0
                check("playback frame", self.read(address), SOURCE + 0x80 + frame * 8)
                check("playback active", self.read(address + 12), active)
                check("playback time", self.read(address + 16), time)

    def cancellation(self):
        """Cancel a live request's callback without removing its slot from the ring."""
        self.call("Script_SetOption", 0, 1)
        self.call("Script_SetOption", 1, 1)
        pc = SOURCE + 0x40
        self.write(SOURCE, 0xF1000000, pc, 5, END)
        self.write(DESC, PREFIX, NAME, 0, 256, 32, 0, 0, 0, 0)
        keep = 0x80000000
        self.write(pc, 0x91000000, DESC, 128, keep, 0x95000000, keep, 64,
                   0x9D000001, 0xF2000001, 0x96000000, 0x97000001, END)
        ctx = self.call("Script_Start", SOURCE)
        obj = self.read(self.pool)
        self.call("Script_Resume", ctx)
        self.call("Script_Update")
        request = self.state + 0x12B4
        before = bytes(self.cpu.mem_read(request, 60))
        check("request count", self.read(self.state + 0x3474, 2), 1)
        expect("queued offsets and callback", struct.unpack_from("<6I", before, 36),
               (384, 32, obj + 0x94, self.addr["ScriptSprite_FinishLoad"] | 1, obj, 0))
        expect("live offsets", struct.unpack("<2I", self.cpu.mem_read(obj + 0x74, 8)), (384, 96))
        check("deferred draw", self.read(obj + 0x136, 2), 0x67)
        check("wait command", self.read(obj), pc + 32)
        self.call("Script_Update")
        check("retained request", self.read(self.state + 0x3474, 2), 1)
        expect("cancelled callback", self.cpu.mem_read(request, 60), before[:48] + bytes(12))
        check("released OBJ", self.read(obj + 0x136, 2), 0x66)
        check("continued on sub", self.read(obj + 0x128, 2), 1)
        check("end after release", self.read(obj), pc + 44)
        check("delete released OBJ", self.call("ScriptSprite_Delete", obj), 1)
        check("vacant slot", self.read(obj), 0)
        self.call("Script_Stop", ctx)

    def palette_fill(self, screen):
        # The base and delta are byte offsets. The length counts 16-bit colors.
        pc = SOURCE + 0x40
        self.write(DESC, 0, 0, 0, 256, 32, 0, 0, 0, 0)
        self.write(pc, 0x97000000 | screen, 0x90000000, DESC, 0x6F000000,
                   4, 3, 0x00030002, 4, 0xA0000002, END)
        self.call("ScriptSprite_InitPool", 1)
        obj = self.call("ScriptSprite_Create", pc)
        target = 0x05000220 + screen * 0x400
        self.cpu.mem_write(target, b"\xCC" * 12)
        self.events.clear()
        scratch = self.allocation
        self.call("ScriptSprite_Run", obj)
        expect("palette scratch", self.events, [("alloc", 6, 4, 0), ("DC_FlushRange", scratch), ("free", scratch)])
        expect("palette fill", self.cpu.mem_read(target, 12), b"\xCC" * 4 + b"\x62\x10" * 3 + b"\xCC" * 2)
        check("frame after fill", self.read(obj + 0x90, 2), 2)
        check("end after fill", self.read(obj), pc + 36)
        self.call("ScriptSprite_FreePool")

    def item_scene(self, members, screen):
        """Load item26 through the script, then let the other engine borrow the banks."""
        cpu = self.cpu
        cpu.mem_map(0x06600000, 0x10000)
        paths = []

        def load(uc, pc, size, user):
            path = bytes(uc.mem_read(uc.reg_read(ARGS[0]), 32)).split(b"\0", 1)[0].decode("ascii")
            paths.append((path, uc.reg_read(ARGS[1]), uc.reg_read(ARGS[2])))
            file = FILES[ITEM_TYPES.index(path[-4:].upper())]
            blob = members[path.split("/")[-1].lower()]
            if len(blob) > 0x4000:
                raise SystemExit(f"{path} exceeds the item test buffer")
            uc.mem_write(file, blob)
            uc.reg_write(ARGS[0], file)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        pc = self.addr["File_Load"]
        cpu.hook_add(UC_HOOK_CODE, load, begin=pc, end=pc)
        for option in (0, 1):
            self.call("Script_SetOption", option, 1)
        cpu.mem_write(PREFIX, b"/RPG2D/\0")
        cpu.mem_write(NAME, b"item26\0")
        owner, borrower = SOURCE + 0x40, SOURCE + 0xC0
        self.write(SOURCE, 0xF1000000, owner, 5, borrower, 5, END)
        self.write(DESC, PREFIX, NAME, 0x101, 256, 0, 96 << 4, 100 << 4, 0, 0)
        # Pause all, hide all for two updates, then enable cell zero without unpausing it.
        configure = (0x93000000, DESC, 128, 0x80000000) if screen else (0x92000000, DESC)
        self.write(owner, 0x97000000 | screen, *configure, 0x9E000000, 0x10001, 0xFFFF,
                   0x9F00FFFF, 0, 0xF2000002, 0x9F000000, 1, END)
        self.write(borrower, 0x97000000 | (1 - screen), 0x94000000, DESC, 0, 0x9E000000, 0, 0,
                   0x99000000, 0x00600070, 0, 0x9B000000, 0x00070002, 0x9C000001,
                   0xF2000003, 0x96000000, 0x97000000, END)
        ctx = self.call("Script_Start", SOURCE)
        first = self.read(self.pool)
        second = first + STRIDE
        self.call("Script_Resume", ctx)
        self.events.clear()
        self.call("Script_Update")
        expect("cell paths", paths, [(f"/RPG2D/item26.LZ{suffix.lower()}", 4, 0) for suffix in ITEM_TYPES])
        offset = 256 + 128 * screen
        check("owner offset", self.read(first + 0x74), offset)
        check("owner source", self.read(first + 0x8C), DESC)
        check("borrower offset", self.read(second + 0x74), 256)
        expect("tiles", cpu.mem_read(VRAM + screen * 0x200000 + offset, 9216), members["item26.lzncgr"][48:])
        expect("palette", cpu.mem_read(0x05000200 + screen * 0x400, 512), members["item26.lznclr"][40:552])
        players = [self.read(obj + 0x98) for obj in (first, second)]
        if not all(players) or players[0] == players[1]:
            raise SystemExit("expected independent animation players")
        for obj, files in ((first, FILES[:2]), (second, (0, 0))):
            expect("bank pointers", struct.unpack("<2I", cpu.mem_read(obj + 0x90, 8)), (FILES[1] + 24, FILES[0] + 24))
            expect("owned files", struct.unpack("<2I", cpu.mem_read(obj + 0x9C, 8)), files)
        expect("pause and loop", (self.read(first + 0xA4, 2), self.read(first + 0xD4, 2)), (1, 1))
        check("borrower mask", self.read(second + 0x104), 0xFFFFFFFF)
        for tick in (1, 2, 3):
            if tick > 1:
                self.call("Script_Update")
            check("owner mask", self.read(first + 0x104), int(tick == 3))
            check("paused time", self.read(players[0] + 0x10), 0)
            check("borrower time", self.read(players[1] + 0x10), tick << 12)
            self.call("Script_Draw")
            own = item_oam(members, 96, 100, offset >> 7, 0, 0) if tick == 3 else HIDDEN
            expect("owner OAM", cpu.mem_read(OAM + screen * 1024, 1024), own)
            expect("borrower OAM", cpu.mem_read(OAM + (1 - screen) * 1024, 1024),
                   item_oam(members, 112, 96, 2, 2, 1))

        # In this synthetic sequence the second pointer is passed to Heap_Free twice.
        # Keep the heap intercepted. No actual game script is assumed to do this.
        self.events.clear()
        self.call("Script_Update")
        expect("release borrower", self.events, [("free", players[1])])
        check("retained player pointer", self.read(second + 0x98), players[1])
        check("inactive borrower", self.read(second + 0x136, 2), 0xA)
        check("live script", self.read(second), borrower + 64)
        self.events.clear()
        self.call("Script_Stop", ctx)
        expect("deletion order", self.events[:4], [("free", p) for p in (players[0], *FILES[:2], players[1])])


class Trunk(Sprites):
    """Replay the type 5 release sites in overlay 8, one entry at a time."""

    def __init__(self, root):
        super().__init__(root)
        archives = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        card = dict(pac.parse_pac(archives["Data_arc_pac/card.pac"]))
        self.members = {DATA_PATH: card[card_picture.DATA], INDEX_PATH: card[card_picture.INDEX]}
        _, _, picture = next(card_picture.records(self.members[DATA_PATH], self.members[INDEX_PATH]))
        self.card_colors = self.palette(picture)
        trunk = dict(pac.parse_pac(archives["Data_arc_pac/trunk.pac"]))
        self.sort = lz.decompress(trunk["sort.lz5bg"])
        self.write(self.addr["sCardDb"] + 16, FILES[3])
        self.call("ScriptSprite_InitPool", 1)

        base = self.addr["func_ov008_0214c840"]
        image = (root / "build/arm9_ov008.bin").read_bytes()
        self.cpu.mem_write(base, image)
        self.sites = [base + i for i in range(0, len(image) - 3, 4)
                      if image[i:i + 4] == b"\0\0\0\x96"]
        check("aligned overlay 8 releases", len(self.sites), 44)
        self.released = []
        self.uploads = []
        for name in ("File_ReadPart", "File_Load", "DC_StoreRange", "DC_StoreAll",
                     "ScriptSprite_ReleaseObj", "ScriptSprite_ReleaseCells",
                     "GX_BeginLoadOBJExtPltt", "GX_LoadOBJExtPltt", "GX_EndLoadOBJExtPltt",
                     "GXS_BeginLoadOBJExtPltt", "GXS_LoadOBJExtPltt", "GXS_EndLoadOBJExtPltt"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)

    def hook(self, cpu, pc, size, name):
        if name == "ScriptSprite_UpdatePalette":
            return  # Run the real RGB555 loop, unlike the dispatch-only check.
        a, b, c, length = (cpu.reg_read(reg) for reg in ARGS)
        if name == "ScriptSprite_ReleaseCells":
            raise SystemExit("unexpected release of cell banks in overlay 8")
        if name == "ScriptSprite_ReleaseObj":
            command = self.read(a)
            if self.read(command) == 0x96000000:
                self.released.append(command)
            return
        if name in ("File_ReadPart", "File_Load"):
            path = bytes(cpu.mem_read(a, 48)).split(b"\0", 1)[0].decode("ascii")
            if name == "File_ReadPart":
                block = self.members[path][c:c + length]
                check("card file read", len(block), length)
                cpu.mem_write(b, block)
            else:
                expect("sort path", path, "/trunk/sort.LZ5bg")
                cpu.mem_write(FILES[0], self.sort)
                cpu.reg_write(ARGS[0], FILES[0])
        elif name.endswith("OBJExtPltt"):
            if "_Load" in name:
                self.uploads.append((name, b, bytes(cpu.mem_read(a, c))))
        elif name not in ("DC_StoreRange", "DC_StoreAll"):
            return super().hook(cpu, pc, size, name)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def entry(self, header, index):
        self.call("ScriptState_Init", 1)
        self.events.clear()
        self.uploads.clear()
        check("script header", self.read(header), 0xF1000000)
        slot = header + 4 + 8 * index
        check("sprite type", self.read(slot + 4), 5)
        pc = self.read(slot)
        obj = self.call("ScriptSprite_Create", pc)
        check("sprite slot", obj, self.read(self.pool))
        self.call("ScriptSprite_Run", obj)
        return obj, pc

    def finish(self, obj, palette=0):
        check("delete OBJ", self.call("ScriptSprite_Delete", obj), 1)
        check("vacant slot", self.read(obj), 0)
        check("cleared palette", self.read(obj + 0x124), 0)
        frees = [event[1] for event in self.events if event[0] == "free"]
        check("distinct frees", len(set(frees)), len(frees))
        if palette:
            check("cached palette freed once", frees.count(palette), 1)
        else:
            expect("tile-only release", frees, [])

    @staticmethod
    def palette(file):
        offsets = ntbg.color_offsets(file)
        check("PALT color count", len(offsets), 256)
        start = offsets[0,]
        return file[start:start + 512]

    @staticmethod
    def darken(colors):
        # Brightness -8 halves the three five-bit channels independently.
        return struct.pack("<256H", *((v & 0x7BDE) >> 1 for v, in struct.iter_unpack("<H", colors)))

    def gated(self, header, index, screen, tile=None):
        obj, pc = self.entry(header, index)
        check("closed gate", self.read(obj), pc)
        check("no request before gate", self.read(self.state + 0x3474, 2), 0)
        self.write(obj + 8, 1)
        self.call("ScriptSprite_Run", obj)
        check("OBJ screen", self.read(obj + 0x128, 2), screen)
        check("one request", self.read(self.state + 0x3474, 2), 1)
        check("character offset", self.read(obj + 0x74), 0xC600 + (tile or 0) * 0x400)
        check("palette offset", self.read(obj + 0x78), 0x400)
        palette = self.read(obj + 0x124)
        if tile is None:
            check("picture wait", self.read(obj), pc + 0x40)
            expect("cached picture palette", self.cpu.mem_read(palette, 512), self.card_colors)
            load = ("GX", "GXS")[screen] + "_LoadOBJExtPltt"
            expect("picture palettes", self.uploads, [(load, 0x400, self.card_colors),
                                                      (load, 0x600, self.darken(self.card_colors))])
        else:
            check("shared wait", self.read(obj), self.addr["data_ov008_02178af0"])
            check("no palette", palette, 0)
            expect("no upload", self.uploads, [])
        self.write(obj + 8, 0)
        self.call("ScriptSprite_Run", obj)
        check("end or gate", self.read(obj), pc + 0x48 if tile is None else pc)
        check("released OBJ", self.read(obj + 0x136, 2) & 5, 4)
        check("released palette", self.read(obj + 0x124), 0)
        self.finish(obj, palette)

    def replay(self):
        sub = self.addr["data_ov008_02177d80"]
        self.gated(sub, 1, 1)
        self.gated(self.addr["data_ov008_0217aa40"], 0, 0)
        for i in range(40):
            self.gated(sub, 4 + i, 1, i)

        # Entry 85 reuses the same slot twice. Deliver only the two completion callbacks.
        obj, pc = self.entry(sub, 85)
        for wait, chars in ((0x10, 0x1E300), (0x24, 0x1DB00)):
            check("sort character offset", self.read(obj + 0x74), chars)
            self.call("ScriptSprite_Run", obj)
            check("wait for load", self.read(obj), pc + wait)
            self.call("ScriptSprite_FinishLoad", obj)
            self.call("ScriptSprite_Run", obj)
        check("third descriptor", self.read(obj + 0x74), 0x16600)
        check("sort palette offset", self.read(obj + 0x78), 0xE00)
        palette = self.read(obj + 0x124)
        colors = self.palette(self.sort)
        expect("cached sort palette", self.cpu.mem_read(palette, 512), colors)
        expect("sort palette", self.uploads, [("GXS_LoadOBJExtPltt", 0xA00, self.darken(colors))])
        self.finish(obj, palette)
        expect("all aligned release sites", sorted(self.released), self.sites)


def item_oam(members, x, y, tile, priority, mode):
    """Translate the four original, unclipped NCER entries independently of the player."""
    source = members["item26.lzncer"]
    check("object count", struct.unpack_from("<H", source, 48)[0], 4)
    output = bytearray(HIDDEN)
    for i, (a, b, c) in enumerate(struct.iter_unpack("<3H", source[56:80])):
        a = (a & 0xF300) | mode << 10 | ((a + y) & 255)
        b = (b & 0xFE00) | ((b + x) & 511)
        c = (c + tile) | priority << 10
        struct.pack_into("<3H", output, 8 * i, a, b, c)
    return bytes(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path, help="linked BYYP build directories")
    for root in parser.parse_args().roots:
        sprites = Sprites(root)
        sprites.lifecycle()
        sprites.rejected()
        sprites.scene()
        Sprites(root).playback()
        Sprites(root).cancellation()
        Trunk(root).replay()
        members = item_files(root / "yugioh2011_eur.nds")
        for screen in (0, 1):
            Sprites(root).palette_fill(screen)
            Sprites(root).item_scene(members, screen)
        print(f"{root}: script sprites OK: 128 slots, 24 players, queue cancellation, palette fills, "
              "shared item26 banks, 48 OBJ layouts and 44 overlay 8 releases")


if __name__ == "__main__":
    main()
