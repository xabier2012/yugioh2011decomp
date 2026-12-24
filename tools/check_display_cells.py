"""Exercise BYYP's linked tile copier, cell resources and sprite lists under Unicorn."""

import argparse
import re
import struct
from pathlib import Path

import lz
import pac
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

SOURCE = 0x02300000
DEST = 0x02301000
SCRATCH = 0x02302000
BUFFER = 0x02303000
CELL = 0x02305000
ATTRS = 0x02306000
STACK = 0x023F0000
RETURN = 0x023F8000
VRAM = 0x06400000
ARGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)


def expect(label, actual, expected):
    if actual != expected:
        raise SystemExit(f"{label}: got {actual!r}, expected {expected!r}")


class Machine:
    def __init__(self, root, *, duel=True, hooks=None):
        symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
        self.addr = {
            name: int(address, 16)
            for address, name in re.findall(
                r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|rodata|data|bss)\s+(\w+)\s", symbols, re.MULTILINE
            )
        }
        cpu = self.cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        cpu.mem_map(0x02000000, 0x400000)
        cpu.mem_map(VRAM, 0x10000)
        cpu.mem_map(0x04000000, 0x1000)
        cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
        if duel:
            cpu.mem_write(self.addr["func_ov003_02141700"], (root / "build/arm9_ov003.bin").read_bytes())
        self.events = []
        self.flags = 0
        self.allocation = SCRATCH
        if hooks is None:
            hooks = ["Heap_Alloc", "Heap_Free", "MI_CpuFill8", "Display_CopyTileRect"]
            if duel:
                hooks.append("func_ov003_0224bc40")
        for name in hooks:
            pc = self.addr[name]
            cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)

    def hook(self, cpu, pc, size, name):
        args = tuple(cpu.reg_read(reg) for reg in ARGS)
        if name == "Display_CopyTileRect":
            stack = cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 36)
            self.events.append(("copy", *args, *struct.unpack("<9I", stack)))
            return
        if name == "MI_CpuFill8":
            self.events.append(("clear", *args[:3]))
            return
        if name == "Heap_Alloc":
            self.events.append(("alloc", *args[:3]))
            result = self.allocation
        elif name == "Heap_Free":
            self.events.append(("free", args[0]))
            result = 0
        else:
            self.events.append(("query", *args[:3]))
            result = self.flags
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def call(self, name, *args, thumb=True, limit=200000):
        cpu = self.cpu
        for reg, value in zip(ARGS, args):
            cpu.reg_write(reg, value)
        if len(args) > 4:
            cpu.mem_write(STACK, struct.pack(f"<{len(args) - 4}I", *args[4:]))
        return self.call_entry(self.addr[name] | int(thumb), name=name, limit=limit)

    def call_entry(self, entry, *, name=None, limit=200000):
        """Call an ARM or Thumb entry with arguments already in registers."""
        cpu = self.cpu
        if name is None:
            name = f"entry {entry:#x}"
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(entry, RETURN, count=limit)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        check(f"{name} stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        return cpu.reg_read(UC_ARM_REG_R0)


def paint(dst, src, bits, columns, x, y, width, height, replace=0, color=0):
    """Model the result by absolute pixel coordinates, including BYYP's partial left edge."""
    writes = []
    per_word = 16 // bits
    mask = (1 << bits) - 1
    for row in range(height):
        pixels = int.from_bytes(src[row * bits:(row + 1) * bits], "little")
        for word in range(x // per_word, (x + width - 1) // per_word + 1):
            left = word * per_word
            if left >= columns * 8:
                break
            tile = (y + row) // 8 * columns + left // 8
            offset = (tile * 8 + (y + row) % 8) * bits + left % 8 * bits // 8
            value, = struct.unpack_from("<H", dst, offset)
            for slot in range(per_word):
                px = left + slot
                if px >= x + width:
                    continue
                if px < x:
                    # In 4bpp the mask uses the tile-relative nibble in a 16-bit read.
                    if bits == 8 or (x % 8 in (1, 3) and px == x - 1):
                        continue
                    index = 0
                else:
                    index = pixels >> ((px - x) * bits) & mask
                    if bits == 4 and replace and index == replace:
                        index = color
                shift = slot * bits
                value = (value & ~(mask << shift)) | index << shift
            struct.pack_into("<H", dst, offset, value)
            writes.append((offset, 2, value))
    return writes


def rectangles(m):
    cpu = m.cpu
    shifts = cpu.mem_read(m.addr["sPixelShifts"], 16)
    expect("pixel shifts", struct.unpack("<4I", shifts), (0, 4, 8, 12))
    src = bytes((0x03 + i * 29) & 255 for i in range(64))
    cpu.mem_write(SOURCE, src)
    initial = bytes((0xAB + i * 7) & 255 for i in range(512))
    writes = []

    def store(cpu, access, addr, size, value, user):
        writes.append((addr - DEST, size, value))

    handle = cpu.hook_add(UC_HOOK_MEM_WRITE, store, begin=DEST - 4, end=DEST + len(initial) + 3)
    cases = 0
    for mode in (0, 1):
        for x in (*range(8), *range(16, 24)):
            for width in range(1, 9):
                height = 2
                replace = 3 if x % 2 else 0
                args = (mode, SOURCE, 1, 1, DEST, 3, 2, x, 7, width, height, replace, 11)
                expected = bytearray(initial)
                stores = paint(expected, src, 8 if mode else 4, 3, x, 7, width, height, replace, 11)
                size = 2 * ((width + 2) // 2 if mode else (width + 6) // 4)
                cpu.mem_write(DEST, initial)
                cpu.mem_write(SCRATCH - 4, b"\xBD" * (size + 8))
                writes.clear()
                m.events.clear()
                m.call("Display_CopyTileRect", *args)
                label = f"{mode=} {x=} {width=}"
                expect(label, m.events, [
                    ("copy", *args), ("alloc", size, 4, 0),
                    *[("clear", SCRATCH, 0, size)] * height, ("free", SCRATCH),
                ])
                expect(label, writes, stores)
                expect(label, cpu.mem_read(DEST, len(initial)), expected)
                for guard in (SCRATCH - 4, SCRATCH + size):
                    expect(label, cpu.mem_read(guard, 4), b"\xBD" * 4)
                cases += 1
        writes.clear()
        m.events.clear()
        m.call("Display_CopyTileRect", mode, SOURCE, 1, 1, DEST, 3, 2, 0, 0, 8, 0, 0, 0)
        expect("empty height", writes, [])
        expect("empty height heap", m.events[1:], [("alloc", 10 if mode else 6, 4, 0), ("free", SCRATCH)])
        cases += 1
    cpu.hook_del(handle)
    return cases


def indicators(m):
    """Run the ARM caller through both optional copies using a single OBJD block."""
    cpu = m.cpu
    target = VRAM + 0x400
    tiles = bytes((i * 13 + i // 32) & 255 for i in range(18 * 32))
    header = struct.pack("<4sHHIHH", b"NTBG", 0xFEFF, 0x100, 0x30 + len(tiles), 16, 1)
    cpu.mem_write(SOURCE - 0x30, header)
    cpu.mem_write(SOURCE - 0x20, struct.pack("<4sI", b"OBJD", 32 + len(tiles)) + bytes(24) + tiles)
    cpu.mem_write(m.addr["data_ov003_022943f8"] + 0x1B4, struct.pack("<I", SOURCE - 0x30))
    cpu.mem_write(m.addr["data_ov003_02299114"] + 4, struct.pack("<I", 1))
    for flags in (0, 4, 8, 12, None):
        m.events.clear()
        m.flags = flags
        cpu.mem_write(CELL + 10, struct.pack("<H", int(flags is not None)))
        cpu.mem_write(DEST, struct.pack("<I", target - VRAM))
        cpu.mem_write(target - 4, b"\x99" * 136)
        m.call("func_ov003_021509d4", CELL, DEST, thumb=False)
        if flags is None:
            expect("other side", m.events, [])
            expect("reset offset", cpu.mem_read(DEST, 4), bytes(4))
            expect("unchanged VRAM", cpu.mem_read(target - 4, 136), b"\x99" * 136)
            continue
        expected = bytearray(128)
        calls = [("query", 1, 14, 0)]
        for bit, tile, x in ((8, 15, 4), (4, 17, 12)):
            if flags & bit:
                calls.append(("copy", 0, SOURCE + tile * 32, 1, 1, target, 4, 4, x, 0, 8, 8, 0, 0))
                paint(expected, tiles[tile * 32:], 4, 4, x, 0, 8, 8)
        expect("overlay arguments", [e for e in m.events if e[0] in ("query", "copy")], calls)
        expect("indicator tiles", cpu.mem_read(target - 4, 136), b"\x99" * 4 + expected + b"\x99" * 4)


def animation(m):
    cpu = m.cpu
    bank, seq, frames, indices, cells = (SOURCE + i * 0x40 for i in range(5))
    cpu.mem_write(bank, struct.pack("<HHI", 1, 2, seq))
    cpu.mem_write(seq, struct.pack("<HHIII", 2, 0, 0x10000, 1, frames))
    cpu.mem_write(frames, struct.pack("<IHHIHH", indices, 2, 0, indices + 2, 2, 0))
    cpu.mem_write(indices, struct.pack("<HH", 0, 1))
    cpu.mem_write(cells, struct.pack("<HHI", 2, 0, CELL))
    cpu.mem_write(CELL, struct.pack("<HHIHHI", 1, 0, ATTRS, 1, 0, ATTRS + 6))
    cpu.mem_write(SCRATCH, b"\xBC" * 0x5C)
    m.events.clear()
    check("sequence past end", m.call("NNS_G2dGetAnimSequenceByIdx", bank, 1, thumb=False), 0)
    m.call("Display_AllocCellAnimations", bank, cells, DEST)
    expect("animation allocation", m.events, [("alloc", 0x58, 4, 0)])
    expect("animation address", cpu.mem_read(DEST, 4), struct.pack("<I", SCRATCH))

    expect("animation guard", cpu.mem_read(SCRATCH + 0x58, 4), b"\xBC" * 4)

    def state(frame, active, time):
        check("active", m.call("Display_IsCellAnimationActive", SCRATCH), active)
        check("frame count", m.call("Display_GetCellFrameCount", SCRATCH), 2)
        words = struct.unpack("<15I", cpu.mem_read(SCRATCH, 0x3C))
        expect("frame pointers", words[:2], (frames + frame * 8,) * 2)
        check("frame time", words[4], time)
        check("sequence", words[7], seq)
        expect("cell and bank", words[12:], (CELL + frame * 8, cells, 0xFFFFFFFF))

    state(0, 1, 0)
    m.call("Display_SetCellFrameTime", SCRATCH, 0x400)
    m.call("Display_SetCellFrame", SCRATCH, 2)
    state(0, 1, 0x400)
    m.call("Display_SetCellFrame", SCRATCH, 1)
    state(1, 1, 0)
    for active in (0, 1):
        m.call("Display_SetCellAnimationActive", SCRATCH, active)
        m.call("NNS_G2dTickCellAnimation", SCRATCH, 0x1000, thumb=False)
        state(1, active, active * 0x1000)


def cell_loaders(m):
    """Use the linked G2D readers with a missing file, wrong tag and relocated payload."""
    cpu = m.cpu
    m.events.clear()
    payload = SOURCE + 32
    cpu.mem_write(DEST, b"/test.bin\0")
    loaders = (
        ("CellBank", b"KBEC", (4,)),
        ("CellAnimBank", b"KNBA", (4, 8, 12)),
        ("MultiCellBank", b"KBCM", (4, 8)),
        ("MultiCellAnimBank", b"KNBA", (4, 8, 12)),
        ("Character", b"RAHC", (20,)),
        ("CellPalette", b"TTLP", (12,)),
        ("BitmapCharacter", b"RAHC", (20,)),
    )

    def load(uc, pc, size, data):
        m.events.append(("load", *(uc.reg_read(reg) for reg in ARGS[:3])))
        uc.reg_write(UC_ARM_REG_R0, file)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    addr = m.addr["File_Load"]
    handle = cpu.hook_add(UC_HOOK_CODE, load, begin=addr, end=addr)
    for name, tag, offsets in loaders:
        for file, block in ((0, None), (SOURCE, b"NONE"), (SOURCE, tag)):
            m.events.clear()
            cpu.mem_write(CELL, b"\xBA" * 4)
            expected = bytearray(64)
            if file:
                # A nonmatching block forces the SDK to follow the block sizes.
                struct.pack_into("<HH4sI4sI", expected, 12, 16, 2, b"SKIP", 8, block, 40)
                for offset in offsets:
                    struct.pack_into("<I", expected, 32 + offset, 24)
                cpu.mem_write(SOURCE, bytes(expected))
            result = m.call("Display_Load" + name, CELL, DEST)
            check(name, result, SOURCE if block == tag else 0)
            events = [("load", DEST, 4, 0)]
            out = 0xBABABABA
            if block == tag:
                out = payload
                for offset in offsets:
                    struct.pack_into("<I", expected, 32 + offset, payload + 24)
            elif file:
                out = 0
                events.append(("free", file))
            if file:
                expect(name, cpu.mem_read(SOURCE, 64), expected)
            expect(name, m.events, events)
            expect(name, cpu.mem_read(CELL, 4), struct.pack("<I", out))
    cpu.hook_del(handle)


OWNER = 0x02320000
PATHS = OWNER + 0x100
FILES = tuple(OWNER + 0x4000 * (i + 1) for i in range(4))
ITEM_TYPES = ("NCER", "NANR", "NCGR", "NCLR")
ITEM_SLOTS = ((26, 27), (46, 47), (28, 29), (30, 30), (31, 31), (34, 34), (48, 49), (50, 50))


def item_files(rom):
    files = pac.nitrofs_files(rom.read_bytes())
    return {name.lower(): lz.decompress(blob)
            for name, blob in pac.parse_pac(files["Data_arc_pac/RPG2D.pac"])
            if re.fullmatch(r"item\d\d\.lz(ncer|nanr|ncgr|nclr)", name.lower())}


class CellResources(Machine):
    """Run the overlay 38 item selector, both bank readers and the two VRAM loaders."""

    def __init__(self, root, members):
        super().__init__(root, duel=False)
        self.members = members
        self.sources = {}
        self.cpu.mem_write(self.addr["func_ov038_0214c840"], (root / "build/arm9_ov038.bin").read_bytes())
        self.cpu.mem_map(0x04001000, 0x1000)
        hooks = ["File_Load", "G2_GetBG0ScrPtr", "func_ov038_0214f668", "func_ov038_0214f75c",
                 "DC_FlushRange", "OS_WaitVBlankIntr", "GX_LoadOBJ", "GXS_LoadOBJ",
                 "GX_LoadOBJPltt", "GXS_LoadOBJPltt"]
        for prefix, destination in (("GX", "Tex"), ("GX", "TexPltt"), ("GX", "OBJExtPltt"), ("GXS", "OBJExtPltt")):
            hooks.extend(f"{prefix}_{op}Load{destination}" for op in ("Begin", "", "End"))
        for name in hooks:
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.transfer, name, begin=pc, end=pc)

    def transfer(self, cpu, pc, size, name):
        x, y, z = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "File_Load":
            path = bytes(cpu.mem_read(x, 32)).split(b"\0", 1)[0].decode("ascii")
            self.events.append(("file", path, y, z))
            file = FILES[ITEM_TYPES.index(path[-4:])]
            blob = self.members[path.split("/")[-1].lower()]
            if len(blob) > 0x4000:
                raise SystemExit(f"{path} exceeds the item test buffer")
            cpu.mem_write(file, blob)
            if file in FILES[2:]:
                offset = 48 if file == FILES[2] else 40
                self.sources[file + offset] = blob[offset:]
            cpu.reg_write(UC_ARM_REG_R0, file)
        elif name == "G2_GetBG0ScrPtr":
            cpu.reg_write(UC_ARM_REG_R0, VRAM)
        elif name == "DC_FlushRange":
            self.events.append(("flush", x, y))
        elif "_Load" in name:
            expect("transfer source", cpu.mem_read(x, z), self.sources[x][:z])
            self.events.append((name, x, y, z))
        elif not name.startswith("func_ov038_"):
            self.events.append((name,))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def store(self, address, *values):
        self.cpu.mem_write(address, struct.pack(f"<{len(values)}I", *values))

    def words(self, address, count):
        return struct.unpack(f"<{count}I", self.cpu.mem_read(address, count * 4))

    def item(self, slot, alternate, flagged):
        self.events.clear()
        self.cpu.mem_write(OWNER, bytes(0x100))
        self.store(self.addr["data_ov038_02153a38"] + 0x6C, slot - 1, 0)
        self.store(self.addr["gSaveProfile"] + 0x54, alternate << 20)
        self.cpu.mem_write(self.addr["data_ov038_02153ad2"] + slot, bytes([flagged]))
        self.store(self.addr["gLastPaletteSize"], 0, 0, 0)
        check("item setup", self.call("func_ov038_0214f150", OWNER, thumb=False), 1)
        item = 36 if flagged else ITEM_SLOTS[slot - 10][alternate]
        files = [("file", f"/RPG2D/item{item:02}.LZ{ext}", 4, 0) for ext in ITEM_TYPES]
        self.check_sizes(512, 9216, 1)
        check("item index", self.words(OWNER + 0x3C, 1)[0], slot)
        expect("retained banks", self.words(OWNER + 0x24, 5),
               (FILES[1] + 24, FILES[0] + 24, SCRATCH, FILES[0], FILES[1]))
        expect("first frame", self.words(SCRATCH, 2), (FILES[1] + 64,) * 2)
        expect("selected cell", self.words(SCRATCH + 0x30, 2), (FILES[0] + 48, FILES[0] + 24))
        expect("item resources", self.events, [
            *files[:2], ("alloc", 0x58, 4, 0), files[2],
            ("flush", FILES[2] + 48, 9216), ("GX_LoadOBJ", FILES[2] + 48, 0, 9216),
            ("free", FILES[2]), files[3], ("flush", FILES[3] + 40, 512),
            ("OS_WaitVBlankIntr",), ("GX_BeginLoadOBJExtPltt",),
            ("GX_LoadOBJExtPltt", FILES[3] + 40, 0, 512), ("GX_EndLoadOBJExtPltt",), ("free", FILES[3]),
        ])
        self.events.clear()
        # A nonzero byte at +0x44 suppresses release. After a successful
        # release the caller clears both file handles and can run again.
        for blocked in (1, 0, 0):
            self.cpu.mem_write(OWNER + 0x44, bytes([blocked]))
            self.call("func_ov038_0214f59c", OWNER, thumb=False)
            expect("item release", self.events, [] if blocked else [
                ("free", SCRATCH), ("free", FILES[0]), ("free", FILES[1])])
            expect("item files", self.words(OWNER + 0x30, 2), FILES[:2] if blocked else (0, 0))

    def check_sizes(self, palette, tiles, wait):
        addresses = [self.addr[name] for name in ("gLastPaletteSize", "gLastTileSize", "gWaitForCellPalette")]
        expect("cell BSS", addresses, [addresses[0] + i for i in (0, 4, 8)])
        expect("transfer state", self.words(addresses[0], 3), (palette, tiles, wait))

    def transfers(self, target, extended, wait, size):
        """Load item 26 without banks. A lone bank path must have no effect."""
        self.events.clear()
        self.store(self.addr["gLastPaletteSize"], 0, 0, wait)
        paths = []
        for i, ext in enumerate(ITEM_TYPES):
            path = PATHS + 0x40 + i * 32
            self.cpu.mem_write(path, f"/RPG2D/item26.LZ{ext}\0".encode())
            paths.append(path)
        paths[wait] = 0
        self.store(PATHS, *paths)
        for engine in range(2):
            self.store(0x04000000 + engine * 0x1000, 0xA5300010)
        self.cpu.mem_write(OWNER, b"\xBA" * 20)
        self.call("Display_LoadCellResources", OWNER, OWNER + 4, OWNER + 8, 0x400, 0x200,
                  target, PATHS, extended, size & 0xFFFFFFFF, OWNER + 12)
        expect("untouched banks", self.cpu.mem_read(OWNER, 20), b"\xBA" * 20)
        self.check_sizes(512, 9216, wait)
        check("palette flag", self.words(FILES[3] + 28, 1)[0], extended)
        engine = "GXS" if target == 2 else "GX"
        tile = "OBJ" if target else "Tex"
        palette = "OBJExtPltt" if extended else "OBJPltt"
        if target == 0:
            palette = "TexPltt"
        events = [("file", "/RPG2D/item26.LZNCGR", 4, 0), ("flush", FILES[2] + 48, 9216)]
        if target == 0:
            events.append(("GX_BeginLoadTex",))
        events.append((f"{engine}_Load{tile}", FILES[2] + 48, 0x400, 9216))
        if target == 0:
            events.append(("GX_EndLoadTex",))
        events.extend([("free", FILES[2]), ("file", "/RPG2D/item26.LZNCLR", 4, 0)])
        if size > 0:
            events.append(("flush", FILES[3] + 40, size))
            if extended or not target:
                if wait:
                    events.append(("OS_WaitVBlankIntr",))
                events.append((f"{engine}_BeginLoad{palette}",))
            events.append((f"{engine}_Load{palette}", FILES[3] + 40, 0x200, size))
            if extended or not target:
                events.append((f"{engine}_EndLoad{palette}",))
        events.append(("free", FILES[3]))
        expect("tile and palette transfers", self.events, events)
        for engine in range(2):
            check("OBJ mapping", self.words(0x04000000 + engine * 0x1000, 1)[0],
                  0xA5200010 if target == engine + 1 else 0xA5300010)

    def palette_proxy(self, target):
        self.events.clear()
        self.store(self.addr["gWaitForCellPalette"], 0)
        self.sources[BUFFER] = bytes(range(32))
        self.cpu.mem_write(BUFFER, self.sources[BUFFER])
        self.store(SOURCE, 4, 0, 32, BUFFER)
        self.cpu.mem_write(DEST, b"\xBA" * 24)
        self.call("NNS_G2dInitImagePaletteProxy", DEST, thumb=False)
        self.call("Display_UploadCellPalette", SOURCE, 0x120, target, DEST, 32)
        locations = [0xFFFFFFFF] * 3
        locations[target] = 0x120
        expect("palette proxy", self.words(DEST, 6), (4, 0, *locations, 0xBABABABA))

    def release(self, mask):
        self.events.clear()
        files = [file if mask & (1 << i) else 0 for i, file in enumerate(FILES[:2])]
        self.store(OWNER, SCRATCH, *files)
        self.call("Display_FreeCellResources", 0, OWNER, OWNER + 4)
        expect("selective release", self.events, [("free", p) for p in (SCRATCH, *files) if p])
        expect("caller-owned handles", self.words(OWNER, 3), (SCRATCH, *files))


def cell_resources(root, members):
    replay = CellResources(root, members)
    replay.check_sizes(0, 0, 0)
    for slot in range(10, 18):
        for alternate in (0, 1):
            replay.item(slot, alternate, 0)
        replay.item(slot, 0, 1)
    for target in range(3):
        for extended in (0, 1):
            for wait in (0, 1):
                for size in (-1, 0, 32, 512):
                    replay.transfers(target, extended, wait, size)
        replay.palette_proxy(target)
    for mask in range(4):
        replay.release(mask)


def divide(cpu, access, addr, size, value, divisors):
    """Supply DIV_RESULT for the signed 64/32 division used by FX_Inv."""
    check("division mode", int.from_bytes(cpu.mem_read(0x04000280, 2), "little"), 1)
    numerator, = struct.unpack("<q", cpu.mem_read(0x04000290, 8))
    check("reciprocal numerator", numerator, 1 << 44)
    divisor, = struct.unpack("<i", struct.pack("<I", value & 0xFFFFFFFF))
    divisors.append(divisor)
    result = numerator // abs(divisor)
    cpu.mem_write(0x040002A0, struct.pack("<q", -result if divisor < 0 else result))


def draw_cells(m, display, mapping):
    """Compare clipped staging entries, list order and the full affine buffer."""
    cpu = m.cpu
    buffer = m.allocation
    staging = m.addr["gCellObjects"]
    seq, active, frame, position, matrix = (SOURCE + i * 0x40 for i in range(5))
    slot, bucket = 7, 13
    cpu.mem_write(matrix, struct.pack("<4i", 0, 4096, -4096, 0))
    divisors = []
    handle = cpu.hook_add(UC_HOOK_MEM_WRITE, divide, divisors, begin=0x04000298, end=0x04000298)

    def prepare(objects, px, py):
        m.call("Display_ClearSprites", display)
        divisors.clear()
        cpu.mem_write(staging, b"\xCD" * 1024)
        cpu.mem_write(buffer + 0x400, b"\xAB" * 1536)
        cpu.mem_write(position, struct.pack("<ii", px, py))
        cpu.mem_write(CELL, struct.pack("<HHI", len(objects), 0, ATTRS))
        cpu.mem_write(ATTRS, b"".join(struct.pack("<HHH", *obj) for obj in objects))

    def verify(result, staged, kept, coefficients=None, clipped_first=False):
        expected = bytearray(b"\xCD" * 1024)
        for i, obj in enumerate(staged):
            struct.pack_into("<3H", expected, i * 8, *obj)
        expect("cell staging", cpu.mem_read(staging, 1024), expected)
        oam = bytearray(struct.pack("<I", 192) * 256)
        if coefficients:
            for i, value in enumerate(coefficients):
                struct.pack_into("<h", oam, slot * 32 + 8 * i + 6, value)
        expect("affine slots", cpu.mem_read(buffer, 1024), oam)
        heads = [-1] * 32
        heads[bucket] = len(kept) - 1
        expect("clipped heads", struct.unpack("<H32h", cpu.mem_read(buffer + 0xA00, 66)), (len(kept), *heads))
        dest = buffer + 0x400
        if clipped_first or kept:
            check("draw result", result, staging if clipped_first else dest + 12 * heads[bucket])
        records = bytearray(b"\xAB" * 1536)
        for i, (a, b, c) in enumerate(reversed(kept)):
            tile = (c + (0x1E0 >> (5 + mapping))) & 1023
            attr2 = tile | 2 << 10 | (((c >> 12) + 3) & 15) << 12
            struct.pack_into("<3H", records, i * 12, (a & ~0x1C00) | 0x1400, b, attr2)
            struct.pack_into("<h", records, i * 12 + 8, i - 1)
        expect("clipped list", cpu.mem_read(dest, 1536), records)

    args = (bucket, 2, 0x1E0, 1536, 1, 1)
    # Include the exact left edge for each OAM size, then the pixel just outside.
    widths = ((8, 16, 32, 64), (16, 32, 32, 64), (8, 8, 16, 32))
    left = [(shape << 14 | 1, size << 14 | ((x - width) & 511), 0xFFFF - size)
            for shape, row in enumerate(widths) for size, width in enumerate(row) for x in (0, 1)]
    for px, objects, visible in (
        (-1, left, range(1, len(left), 2)),
        (4096, [(0, x, x) for x in (254, 255, 256, 511)], (0, 2, 3)),
        (257 * 4096, [(1, x, x) for x in (511, 510, 0)], (1,)),
        (256 * 4096, [(2, 0, 0)], ()),
        (0, [(i, i, 0xFFFF - i) for i in range(129)], range(128)),
    ):
        prepare(objects, px, -4097)
        result = m.call("Display_DrawCellClipped", display, CELL, position, slot, 0, 0, *args)
        staged = objects[:128]
        for i in visible:
            a, b, c = objects[i]
            staged[i] = ((a & ~255) | ((a - 2) & 255), (b & ~511) | ((b + (px >> 12)) & 511), c)
        verify(result, staged, [staged[i] for i in visible], clipped_first=0 not in visible)

    # Rotate about the centers first. The caller's X offset puts both back on screen.
    prepare([(0, 0, 5), (253, 1, 6)], 8 * 4096, 0)
    result = m.call("Display_DrawCellClipped", display, CELL, position, slot, 0, matrix, *args)
    rotated = [(0x100, slot << 9, 5), (0x101, slot << 9 | 3, 6)]
    verify(result, rotated, rotated)

    # A quarter turn and a negative Y scale distinguish matrix order and row scaling.
    identity = (256, 0, 0, 256)
    for kind, py, transform, double in (
        (0, 64 * 4096, 0, 0),
        (2, 64 * 4096 + 2048, 0, 0),
        (1, -2049, 0, 0),
        (2, 0, matrix, 0),
        (1, 0, matrix, 1),
    ):
        objects = [(y & 255, (x & 511), 0xF3FE + i) for i, (x, y) in
                   enumerate(((0, -128), (3, -64), (-7, -63), (0, 0), (12, 127)))]
        prepare(objects, -4096, py)
        cpu.mem_write(SCRATCH, b"\xBC" * 0x58)
        cpu.mem_write(SCRATCH + 4, struct.pack("<I", active))
        cpu.mem_write(SCRATCH + 0x1C, struct.pack("<I", seq))
        cpu.mem_write(SCRATCH + 0x30, struct.pack("<I", CELL))
        cpu.mem_write(seq, struct.pack("<HHI", 1, 0, 0x10000 | kind))
        cpu.mem_write(active, struct.pack("<IHH", frame, 2, 0))
        dx, dy = (-9, 11) if kind else (0, 0)
        data = (struct.pack("<HHiihh", 0, 0x400F, 8192, -2048, dx, dy) if kind == 1
                else struct.pack("<HHhh", 0, 0xBEEF, dx, dy))
        cpu.mem_write(frame, data)
        result = m.call("Display_DrawCellAnimation", display, SCRATCH, position, slot, double, transform, *args)
        reset = struct.pack("<7I", 1, 4096, 4096, 0, 0, 0, 0)
        expect("reset transform", cpu.mem_read(SCRATCH + 0x3C, 28), reset)
        scaled = transform and kind == 1
        expect("reciprocals", sorted(divisors), [-2048, 8192] if scaled else [])
        coefficients = (512, 0, 0, -128) if scaled else identity if transform else None
        staged, kept = [], []
        for a, b, c in objects:
            x, y = b if b < 256 else b - 512, a if a < 128 else a - 256
            screen_y = y + ((py + 2048) >> 12)
            if transform:
                # Rotate an 8x8 object around its center, with an extra half-size margin in double mode.
                x, y = -y - 8 - 4 * double, x - 4 * double
                a, b = 0x100 | double << 9, slot << 9
            else:
                a, b = 0, 0
            x, y = x - 1, y + ((py + 2048) >> 12)
            staged.append((a | (y & 255), b | (x & 511), c))
            if -64 < screen_y < 192:
                kept.append((a | ((y + dy) & 255), b | ((x + dx) & 511), c))
        verify(result, staged, kept, coefficients)
    cpu.hook_del(handle)


def sprites(m):
    cpu = m.cpu
    check("unknown display", m.call("Display_GetObjectLayer", 3), 0)
    for display, layer, mapping in ((1, 4, 0), (2, 9, 2)):
        check("OBJ layer", m.call("Display_GetObjectLayer", display), layer)
        m.call("Display_SetTargetValue", layer, mapping)
    for display, mapping in ((1, 0), (2, 2)):
        m.events.clear()
        m.allocation = BUFFER + (display - 1) * 0x1000
        buffer = m.allocation
        m.call("Display_AllocBuffers", display)
        expect("display allocation", m.events, [("alloc", 0xA4C, 4, 1)])
        for count, palette, mode, mosaic in ((3, 511, 2, 1), (128, 512, 0, 0), (129, 1536, 1, 1)):
            m.call("Display_ClearSprites", display)
            staging = m.addr["gCellObjects"]
            cpu.mem_write(staging, b"\xCD" * 1024)
            cpu.mem_write(buffer + 0x400, b"\xAB" * 1536)
            cpu.mem_write(CELL, struct.pack("<HHI", count, 0, ATTRS))
            objects = [(0x1C00 | i, 0x4000 | i, 0xFFFF - i) for i in range(count)]
            cpu.mem_write(ATTRS, b"".join(struct.pack("<HHH", *obj) for obj in objects))
            bucket, priority, offset = 13, 2, 0x1E0
            result = m.call("Display_DrawCell", display, CELL, 0, 0, 0, 0, bucket, priority,
                            offset, palette, mode, mosaic)
            used = min(count, 128)
            check("returned head", result, buffer + 0x400 + 12 * (used - 1))
            heads = struct.unpack("<H32h", cpu.mem_read(buffer + 0xA00, 66))
            expected = [-1] * 32
            expected[bucket] = used - 1
            expect("sprite count and heads", heads, (used, *expected))
            bank = palette // (32 if palette < 512 else 512)
            for i, (a, b, c) in enumerate(objects[:used]):
                expect("staged object", struct.unpack("<4H", cpu.mem_read(staging + i * 8, 8)),
                       (a, b, c, 0xCDCD))
                attr0 = (a & ~0x1C00) | mode << 10 | mosaic << 12
                tile = (c + (offset >> (5 + mapping))) & 1023
                attr2 = tile | priority << 10 | (((c >> 12) + bank) & 15) << 12
                sprite = struct.unpack("<4HhH", cpu.mem_read(result - i * 12, 12))
                expect("linked object", sprite, (attr0, b, attr2, 0xABAB, used - i - 2, 0xABAB))
        draw_cells(m, display, mapping)
        m.call("Display_FreeBuffer", display)
        expect("release buffer", m.events[-1], ("free", buffer))


def run(root):
    m = Machine(root)
    cases = rectangles(m)
    indicators(m)
    animation(m)
    cell_loaders(m)
    sprites(m)
    cell_resources(root, item_files(root / "yugioh2011_eur.nds"))
    print(f"{root}: {cases} rectangles, 5 overlay paths, 21 loader cases, 28 sprite lists, "
          "24 item selections, 48 transfers, 3 palette proxies and 4 release masks OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for link in parser.parse_args().links:
        run(link)
