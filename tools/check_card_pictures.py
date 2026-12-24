"""Replay duel card backs, thumbnail replacement and a face-up field draw."""

import struct

import card_picture
import check_lesson_oam as oam
import lz
from check_display_cells import ARGS, VRAM, Machine, expect, paint
from check_shift import check
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

FILES = 0x02300000
IDS = 0x02301000
PROPS = 0x02304000
INDEX = 0x02310000
PACKED = 0x02315000
PICTURE = 0x02316000
PALETTE = 0x02318000
ICONS = 0x02319000
DIGITS = 0x0231A000
# Leave room for info_icons_31, whose decoded NTBG exceeds one page.
ASSET = 0x0231C000
BANK_F = 0x06890000
COUNT = 50
CACHE = struct.Struct(f"<{2 * COUNT}I")
TILES = 1024
SHORT_SIZE = card_picture.FULL_SIZE - card_picture.PALETTE_SIZE
WORLD = 0x1DA5
LOOKUP = "func_ov003_0214ef30"
DATA_PATH = "card/CARD_5bg24x32.bin"
INDEX_PATH = "card/CARD_5bg24x32_idx.bin"


class CardPictures(Machine):
    def __init__(self, root, bin2, files, pictures, *, extra_hooks=()):
        super().__init__(root, hooks=(
            "File_Load", "File_ReadPart", "Heap_Alloc", "Heap_Free", "DC_StoreRange", "DC_StoreAll",
            "DC_FlushRange", "GX_LoadOBJ", "GX_LoadOBJExtPltt", oam.SUBMIT, *extra_hooks,
        ))
        self.files = files
        self.members = {DATA_PATH: pictures[card_picture.DATA], INDEX_PATH: pictures[card_picture.INDEX]}
        self.offsets = card_picture.offsets(self.members[INDEX_PATH], len(self.members[DATA_PATH]))
        self.cache = self.addr["data_ov003_02295148"]
        self.flags = self.addr["gSaveProfile"] + 0x116F
        cpu = self.cpu
        cpu.mem_map(BANK_F, 0x4000)
        cpu.mem_map(0x07000000, 0x1000)
        cpu.mem_write(self.addr["gGxDmaChannel"], b"\xff" * 4)
        cpu.mem_write(self.addr["data_0213e264"] + 16, struct.pack("<H", 32))
        cpu.mem_write(self.addr["sCardDb"] + 16, struct.pack("<I", FILES))
        cpu.mem_write(FILES + 0x30, struct.pack("<I4xII", INDEX, PROPS, IDS))
        cpu.mem_write(IDS, bin2["card_intid.bin"])
        cpu.mem_write(PROPS, bin2["card_prop.bin"])
        cpu.mem_write(INDEX, self.members[INDEX_PATH])
        cpu.mem_write(self.addr["data_ov003_022943e8"], struct.pack("<I", PALETTE))
        self.writes = []
        self.guard_reads = []

        def observe(uc, access, address, size, value, data):
            self.writes.extend(range(address, address + size))

        cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=0x05000000, end=0x06FFFFFF)

        def guard(uc, access, address, size, value, data):
            self.guard_reads.append((address - PICTURE, size))

        edge = PICTURE + SHORT_SIZE
        cpu.hook_add(UC_HOOK_MEM_READ, guard, begin=edge, end=edge + 7)

    def hook(self, cpu, pc, size, name):
        x, y, z, count = (cpu.reg_read(reg) for reg in ARGS)
        result = 0
        if name == oam.SUBMIT:
            self.managers.submit(x, y, z)
            return
        if name in ("GX_LoadOBJ", "GX_LoadOBJExtPltt"):
            self.events.append((name, x, y, z))
            return  # Run the linked GX CPU transfer.
        if name in ("File_Load", "File_ReadPart"):
            path = bytes(cpu.mem_read(x, 48)).split(b"\0", 1)[0].decode("ascii")
            if name == "File_ReadPart":
                self.events.append(("read", path, y, z, count))
                cpu.mem_write(y, self.members[path][z:z + count])
            else:
                self.events.append(("file", path, y, z))
                member = self.files[path.lower()]
                cpu.mem_write(ASSET, lz.decompress(member) if path.endswith(".LZ5bg") else member)
                result = ASSET
        elif name == "Heap_Alloc":
            self.events.append(("alloc", x, y, z))
            result = PACKED if y == 0xFFFFFFFC else PICTURE
            # Short records still declare two blocks. Supply a zero guard
            # after OBJD for the dispatcher's second tag and size reads.
            if x > 0x1000 - 8:
                raise SystemExit(f"card test allocation exceeds buffer: {x}")
            cpu.mem_write(result, b"\xDA" * x + bytes(8))
        elif name == "Heap_Free":
            self.events.append(("free", x))
        elif name != "DC_StoreAll":
            self.events.append((name, x, y))
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def arm(self, name, *args):
        return self.call(name, *args, thumb=False)

    def read_picture(self, index, *, resident=True):
        start, end = self.offsets[index:index + 2]
        raw = lz.decompress(self.members[DATA_PATH][start:end])
        events = []
        if not resident:
            events.append(("read", INDEX_PATH, self.addr["sCardNameBuffer"], index * 4, 8))
        events.extend([
            ("alloc", end - start, 0xFFFFFFFC, 0),
            ("read", DATA_PATH, PACKED, start, end - start),
            ("DC_StoreRange", PACKED, end - start),
            ("alloc", len(raw), 4, 0), ("free", PACKED),
        ])
        return raw, events

    def verify(self, events, copies, extra=()):
        expect("card picture calls", self.events, events)
        self.events.clear()
        expected = list(extra)
        for dest, data in copies:
            if self.cpu.mem_read(dest, len(data)) != data:
                raise SystemExit(f"card picture mismatch at {dest:#x}")
            expected.extend(range(dest, dest + len(data)))
        if sorted(self.writes) != sorted(expected):
            raise SystemExit(f"unexpected card picture writes ({len(self.writes)} bytes, expected {len(expected)})")
        self.writes.clear()

    def backs(self):
        # The setup call passes -1, distinct from a request for CID zero.
        self.cpu.mem_write(self.addr["gGameState"] + 0xF2C, bytes((0, 1, 7, 20)))
        self.cpu.mem_write(self.flags, b"\xA1")
        check("back setup", self.arm("func_ov003_0214ecf4", self.cache, 0, 0xFFFFFFFF), 0xFFFFFFFF)
        raw, reads = self.read_picture(0)
        events, copies = [], []
        for i, back in enumerate((0, 1, 7, 20)):
            offset = (COUNT + i) * TILES
            if back:
                path = f"/Duel2D/prot_{back:02}.LZ5bg"
                events.append(("file", path, 4, 0))
                buf, data = ASSET, lz.decompress(self.files[path.lower()])
            else:
                events.extend(reads)
                buf, data = PICTURE, raw
            events.extend(transfer(buf + len(data) - TILES, offset, TILES))
            events.append(("free", buf))
            copies.append((VRAM + offset, data[-TILES:]))
        events.append(("file", "/Duel2D/common.5pl", 4, 0))
        events.extend(transfer(ASSET + 28, 0x1A00, 512))
        events.append(("free", ASSET))
        copies.append((BANK_F + 0x1A00, self.files["/duel2d/common.5pl"][28:]))
        events.extend(reads)
        for offset in (0x600, 0x1E00):
            events.extend(transfer(PICTURE + 28, offset, 512))
            copies.append((BANK_F + offset, raw[28:540]))
        events.append(("free", PICTURE))
        self.verify(events, copies)
        self.guard_reads.clear()  # In the full record these bytes are inside OBJD.
        expect("shared palette copy", self.cpu.mem_read(PALETTE, 512), raw[28:540])
        expect("bank F restored", self.cpu.mem_read(self.addr["data_0213e264"] + 16, 2), b"\x20\0")
        check("back picture flag", self.cpu.mem_read(self.flags, 1)[0], 0xA3)

    def seed(self, ids, ages):
        self.cpu.mem_write(self.cache, CACHE.pack(*ids, *ages))

    def verify_cache(self, ids, ages):
        if self.cpu.mem_read(self.cache, CACHE.size) != CACHE.pack(*ids, *ages):
            raise SystemExit("unexpected thumbnail IDs or ages")

    def lookup(self, ids, ages, slot, cid, index, *, resident=True, draw=False):
        cpu = self.cpu
        cpu.mem_write(FILES + 0x30, struct.pack("<I", INDEX if resident else 0))
        cpu.mem_write(self.flags + index, b"\xA1")
        offset = slot * TILES
        hit = ids[slot] == cid
        copies, events, extra = [], [], []
        if draw:
            events, extra = self.draw_field(slot, refresh=not hit)
        else:
            check("thumbnail offset", self.arm(LOOKUP, self.cache, cid), offset)
        if not hit:
            raw, reads = self.read_picture(index, resident=resident)
            events.extend(reads)
            events.extend(transfer(PICTURE + len(raw) - TILES, offset, TILES))
            events.append(("free", PICTURE))
            copies.append((VRAM + offset, raw[-TILES:]))
        self.verify(events, copies, extra)
        expect("short record guard reads", self.guard_reads, [] if hit else [(SHORT_SIZE, 4), (SHORT_SIZE + 4, 4)])
        self.guard_reads.clear()
        check("picture flag", cpu.mem_read(self.flags + index, 1)[0], 0xA1 if hit else 0xA3)
        ids[slot], ages[slot] = cid, 0
        self.verify_cache(ids, ages)

    def field(self, cid, index, *, defense=False, populated=True):
        cpu = self.cpu
        self.icons = lz.decompress(self.files["/duel2d/icon_pal16.lz5bg"])
        self.digits = lz.decompress(self.files["/duel2d/mini_num_obj.lz5bg"])
        # Last two entries of the five-file loop at 0x021450DC.
        cpu.mem_write(ICONS, self.icons)
        cpu.mem_write(DIGITS, self.digits)
        cpu.mem_write(self.addr["data_ov003_022943f8"] + 0x1B0, struct.pack("<II", DIGITS, ICONS))
        self.arm(oam.INIT[0])
        for engine, name in enumerate(("data_ov003_0229444c", "data_ov003_02294468")):
            check("OAM reservation", self.arm(oam.INIT[1], self.addr[name], 0, 128, 0, 32, engine), 1)
        self.managers = oam.LessonOam(cpu, self.addr)
        # Notification 29 places a face-up card on side 1, slot 4.
        # Keep a display-only control with an empty underlying field record.
        self.defense = defense
        props, = struct.unpack("<Q", cpu.mem_read(PROPS + 8 * index, 8))
        check("field picture CID", props & 0x3FFF, cid)
        self.base_stat = ((props >> (23 if defense else 14)) & 511) * 10
        self.stat = self.base_stat if populated else 0
        self.level = (props >> 42) & 15 if populated else 0
        if populated:
            row = self.addr["data_ov003_0229ac94"] + 0xB3C + 0x34 + 20 * 4
            cpu.mem_write(row, struct.pack("<I", cid | 1 << 14 | defense << 15 | 6 << 23))
        cpu.mem_write(self.addr["data_ov003_0229c33c"] + 8 * 13, struct.pack("<I", cid))
        self.call("func_ov003_0219c99c", 29, 0x4009 | defense << 15, 0, 13)
        self.arm("func_ov003_0216d624", self.addr["data_ov003_022963f8"])
        ids = list(range(0xD48, 0xD48 + COUNT))
        ids[7] = ids[30] = 0
        ages = list(range(COUNT))
        self.seed(ids, ages)
        self.lookup(ids, ages, 7, cid, index, draw=True)
        self.arm("func_ov003_0214efc4", self.cache)
        ages = [age + int(bool(cid)) for age, cid in zip(ages, ids, strict=True)]
        self.verify_cache(ids, ages)
        self.lookup(ids, ages, 7, cid, index, draw=True)

    def draw_field(self, slot, refresh):
        entry = self.addr["data_ov003_022963f8"] + 0x1B8 + 4 * 40
        self.arm("func_ov003_0214f0c4")
        self.arm("func_ov003_0214f450", entry)
        for name in oam.FRAME:
            for manager in self.managers.handles:
                self.managers.observe(name, manager)
                self.arm(name, manager)
        shape = (0x2135, 0x802D) if self.defense else (0x2035, 0xB02E)
        self.managers.check_frame([(0x35, 0x802E, 0xB5EC), (*shape, 0x3800 | slot * 8)], [])
        expect("displayed stat and level", struct.unpack("<II", self.cpu.mem_read(entry + 32, 8)),
               (self.stat, self.level))
        # Two icons and the numeric values occupy an independent 4bpp
        # object at tile 0x1EC. The reduced stat uses color 15 for index 13.
        dest = VRAM + 0xF600
        image = bytearray(512)
        writes = list(range(dest, dest + len(image)))
        events = []

        def tile(source, x, y, width, height, replace=0, color=0):
            events.extend([("alloc", 6 if width == 8 else 4, 4, 0), ("free", PICTURE)])
            for off, size, _ in paint(image, source, 4, 4, x, y, width, height, replace, color):
                writes.extend(range(dest + off, dest + off + size))

        tile(self.icons[0x220 if self.defense else 0x240:], 1, 0, 8, 8)
        replace = 13 if self.stat < self.base_stat else 0
        for i, digit in enumerate(reversed(str(self.stat))):
            tile(self.digits[0x84 + 32 * int(digit):], 26 - 4 * i, 1, 5, 7, replace, 15)
        tile(self.digits[0x84 + 32 * self.level:], 7, 25, 5, 7)
        tile(self.icons[0x280:], 0, 24, 8, 8)
        if self.cpu.mem_read(dest, len(image)) != image:
            raise SystemExit("field indicator tiles differ")
        return (events, writes) if refresh else ([], [])


def transfer(source, offset, size):
    name = "GX_LoadOBJ" if size == TILES else "GX_LoadOBJExtPltt"
    return [("DC_FlushRange", source, size), (name, source, offset, size)]


def check_card_pictures(root, bin2, files, pictures):
    m = CardPictures(root, bin2, files, pictures)
    m.backs()
    check("CID zero uses first back", m.arm(LOOKUP, m.cache, 0), 0xC800)
    m.verify([], [])
    m.verify_cache([0] * COUNT, [0] * COUNT)
    m.lookup([0] * COUNT, [0] * COUNT, 0, WORLD, 0xAB0)
    # A full cache compares signed ages strictly. Keep the first maximum.
    ids = list(range(0xD49, 0xD49 + COUNT))
    ages = list(range(COUNT))
    ages[2], ages[17], ages[45] = 0x80000000, 99, 99
    m.seed(ids, ages)
    m.lookup(ids, ages, 17, WORLD, 0xAB0)
    m.lookup(ids, ages, 45, 0xD48, 1)
    m.lookup(ids, ages, 49, 0x24E8, 4305, resident=False)
    # A hit beyond an earlier hole wins even without a resident index.
    ids[3] = 0
    ages[49] = 5
    m.seed(ids, ages)
    m.lookup(ids, ages, 49, 0x24E8, 4305, resident=False)
    m.field(WORLD, 0xAB0, populated=False)
    # Use different ATK and DEF values so that swapping them cannot pass.
    for defense in (False, True):
        CardPictures(root, bin2, files, pictures).field(0xFA7, 0xF5, defense=defense)
