"""Check Effect017 loading, affine objects and cleanup during check_card_preview.py."""

import struct
from functools import lru_cache

import check_lesson_oam as oam
import multicell
import nanr
import ncer
import ntbg
from check_display_cells import ARGS, VRAM, divide, expect
from check_draw_icon import LANGUAGES
from check_effect_display import animation
from check_phase_display import MAIN_OBJ, MAIN_PALETTE, MAIN_TILES, MAP, phase_transfers
from check_shift import check
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE

BASE = 0x023B0000
TILE_OFFSET = 0x15D80
DRAW = "func_ov003_021688dc"
DESTINATIONS = {MAIN_OBJ: VRAM, MAIN_PALETTE: 0x05000200, "GX_LoadBGPltt": 0x05000000,
                MAIN_TILES: 0x06000000, MAP: 0x06001800}


@lru_cache(maxsize=32)
def opaque_pixels(tiles, objects):
    """Count the union of visible pixels for the isolated double-size affine objects."""
    pixels = set()
    for (a, b, c), (xx, xy, yx, yy) in objects:
        # All four source images are 64x64, 4bpp, with 1D mapping in 128-byte units.
        left = (b & 511) - (512 if b & 256 else 0)
        top = a & 255
        first = (c & 1023) * 128 - TILE_OFFSET
        for y in range(-64, min(64, 192 - top - 64)):
            for x in range(max(-64, -left - 64), min(64, 256 - left - 64)):
                u = 32 + ((xx * x + xy * y) >> 8)
                v = 32 + ((yx * x + yy * y) >> 8)
                if 0 <= u < 64 and 0 <= v < 64:
                    tile = (v // 8) * 8 + u // 8
                    pair = tiles[first + tile * 32 + v % 8 * 4 + u % 8 // 2]
                    if (pair >> (4 * (u & 1))) & 15:
                        pixels.add((left + 64 + x, top + 64 + y))
    return len(pixels)


class SummonAnimation:
    """Supply private file buffers while the linked game draws and uploads the sprites."""

    def __init__(self, m, language):
        self.m = m
        self.owner = m.addr["data_ov003_022956c4"]
        self.view = m.addr["data_ov003_0229777c"]
        self.pending = []
        self.copies = []
        self.divisors = []
        self.submissions = []
        m.arm(oam.INIT[0])
        for engine, name in enumerate(("data_ov003_0229444c", "data_ov003_02294468")):
            check("OAM reservation", m.arm(oam.INIT[1], m.addr[name], 0, 128, 0, 32, engine), 1)
        m.managers = oam.LessonOam(m.cpu, m.addr)
        self.manager = m.managers.handles[0]
        # Reuse the hidden objects left by manual field selection.
        self.image = m.managers.images[0]
        m.cpu.hook_add(UC_HOOK_MEM_WRITE, divide, self.divisors, begin=0x04000298, end=0x04000298)
        pc = m.addr["func_ov003_0215f9b8"]
        m.cpu.hook_add(UC_HOOK_CODE, self.observe, begin=pc, end=pc)
        # Bank E holds two extended background palettes in each of slots 2 and 3.
        m.cpu.mem_map(0x06880000, 0x10000)
        m.cpu.mem_write(m.addr["data_0213e264"] + 14, struct.pack("<H", 16))
        self.begin()
        for i, path in enumerate(("/duel2d/duel_start_#1_2011.LZ5bg", "/duel2d/resultwin_#_a_2011.LZ5bg")):
            raw = ntbg.decode(m.files[path.lower().replace("#", LANGUAGES[language])])
            self.pending.extend([("File_Load", path, BASE, raw), ("release", BASE)])
            for bank in (0x06884000, 0x06886000):
                self.copies.append((bank + i * 512, raw[0x1C:0x21C]))
        m.arm("func_ov003_0215f9f0", self.owner)
        self.finish()
        load = list(animation(m.files, "Effect017", BASE, TILE_OFFSET, 8192))
        banks = [event[3] for event in load if event[0] == "File_Load"]
        self.decode(*banks[:4])
        # Release the four retained banks and the seven-instance work area after the final draw.
        retained = [event[2] for event in load if event[0] == "File_Load"][:4]
        retained.extend(event[1] for event in load if event[0] == "Heap_Alloc")
        self.transfers = {
            3: load,
            46: [("release", address) for address in retained],
            48: list(phase_transfers(0, m.files, False, restore_only=True)),
        }

    def update(self, tick, *, summon):
        if summon and tick >= 3:
            self.begin(self.transfers.get(tick, ()))
        if tick:
            self.m.arm("func_ov003_02168820", self.owner)
            self.m.arm("func_ov003_0216d624", self.m.field)
            self.m.arm("func_ov003_0218d324", self.view)

    def observe(self, cpu, pc, size, data):
        renderer, xy, instance = (cpu.reg_read(reg) for reg in ARGS[:3])
        check("summon renderer", renderer, self.owner + 0xBC4)
        check("summon animation", instance, self.owner + 0xCC)
        self.submissions.append(struct.unpack("<ii", cpu.mem_read(xy, 8)))

    def begin(self, transfers=()):
        self.m.animation = self
        self.writes = len(self.m.writes)
        for op, *args in transfers:
            if op in DESTINATIONS:
                _, offset, data = args
                self.copies.append((DESTINATIONS[op] + offset, data))
            else:
                self.pending.append((op, *args))

    def transfer(self, name, a, b, c):
        if not self.pending:
            raise SystemExit(f"unexpected summon transfer {name}")
        op, *args = self.pending.pop(0)
        expect("summon transfer", name, "Heap_Free" if op == "release" else op)
        if op == "release":
            check("summon release", a, args[0])
            return 0
        expect("summon alignment and group", (b, c), (4, 0))
        if op == "Heap_Alloc":
            address, length = args
            check("summon work size", a, length)
            self.m.cpu.mem_write(address, bytes(length))
            return address
        path, address, raw = args
        expect("summon file", self.m.cpu.mem_read(a, len(path) + 1), path.encode() + b"\0")
        self.m.cpu.mem_write(address, raw)
        return address

    def finish(self):
        self.m.animation = None
        if self.pending:
            raise SystemExit(f"missing summon transfer {self.pending[0][0]}")
        writes = []
        for address, data in self.copies:
            if self.m.cpu.mem_read(address, len(data)) != data:
                raise SystemExit(f"wrong summon transfer at {address:#x}")
            writes.extend(range(address, address + len(data)))
        if sorted(self.m.writes[self.writes:]) != sorted(writes):
            raise SystemExit("unexpected summon graphics writes")
        self.copies.clear()

    def decode(self, cells, frames, nodes, timeline):
        mapping, offsets = ncer.layout(cells)
        check("effect cell mapping", mapping, 2)
        self.cells = {cell: ncer.OBJECT.unpack_from(cells, pos) for (cell, _), pos in offsets.items()}
        sequences, _ = nanr.parse(frames, ncer.cell_count(cells))
        groups, offsets = multicell.layout(nodes, len(sequences))
        (parent,), _ = nanr.parse(timeline, groups, nanr.NMAR)
        expect("summon timeline", parent.frames, [(43, b"\0\0")])
        self.tracks = []
        for pos in offsets.values():
            seq, dx, dy, flags = multicell.NODE.unpack_from(nodes, pos)
            track = sequences[seq]
            expect("summon node", (dx, dy, flags, track.mode, track.playback),
                   (0, 0, len(self.tracks) << 8 | 0x21, 1, 2))
            poses = [struct.unpack("<HHiihh", obj) for duration, obj in track.frames for _ in range(duration)]
            check("summon track length", len(poses), 43)
            self.tracks.append(poses)
        check("summon tracks", len(self.tracks), 7)

    def objects(self, frame, x):
        """Apply each node's forward transform to its center and inverse to its texels."""
        objects = []
        divisors = []
        for track in self.tracks:
            cell, angle, scale, sy, dx, dy = track[frame]
            expect("uniform summon scale", (sy, dx, dy), (scale, 0, 0))
            divisors.extend((scale, scale))
            if not cell:
                continue
            table = self.m.addr["data_0209d568"] + (angle >> 4) * 4
            sine, cosine = struct.unpack("<hh", self.m.cpu.mem_read(table, 4))
            a, b, c = self.cells[cell]
            # Double-size affine boxes are 128 pixels wide. Cell 3 is off-center.
            cx = ((b & 511) ^ 256) - 256 + 64
            cy = ((a & 255) ^ 128) - 128 + 64
            cos, sin = cosine * scale >> 12, sine * scale >> 12
            left = x - 64 + ((cx * cos - cy * sin) >> 12)
            top = 123 - 64 + ((cx * sin + cy * cos) >> 12)
            index = len(objects)
            attrs = (0x300 | top, 0xC000 | index << 9 | (left & 511), 0xC400 | (TILE_OFFSET // 128 + c))
            inverse = ((1 << 24) + scale // 2) // scale
            matrix = tuple(v * inverse >> 16 for v in (cosine, sine, -sine, cosine))
            objects.append((attrs, matrix))
        expect("summon scales", self.divisors, divisors)
        return objects

    def draw(self, tick, slot):
        m = self.m
        x = 62 + 33 * slot
        m.arm(DRAW, self.owner)
        frame = tick - 4
        visible = 0 <= frame < 43
        expect("summon draws", self.submissions, [(x << 12, 123 << 12)] if visible else [])
        self.submissions.clear()
        objects = self.objects(frame, x) if visible else []
        self.divisors.clear()
        check("summon sprite count", m.read32(self.manager + 8) & 0xFFFF, len(objects))
        # The draw at 0x02146120 precedes the field pass at 0x02146138.
        # Its two quarter turns must follow all the effect matrices.
        m.arm("func_ov003_0214f0c4")
        indices = m.addr["data_ov003_02295140"]
        expect("field rotations after summon", struct.unpack("<2I", m.cpu.mem_read(indices, 8)),
               (len(objects), len(objects) + 1))
        check("summon matrix count", m.read32(self.manager + 12) >> 16, 2 + len(objects))
        for i, value in enumerate(oam.ROTATIONS):
            struct.pack_into("<h", self.image, len(objects) * 32 + i * 8 + 6, value)
        for index, (attrs, matrix) in enumerate(objects):
            struct.pack_into("<3H", self.image, index * 8, *attrs)
            for i, value in enumerate(matrix):
                struct.pack_into("<h", self.image, index * 32 + i * 8 + 6, value)
        for op in oam.FRAME:
            m.arm(op, self.manager)
        if m.cpu.mem_read(0x07000000, 1024) != self.image:
            raise SystemExit(f"summon OAM upload at tick {tick}, slot {slot}")
        for i in range(len(objects)):
            self.image[i * 8:i * 8 + 2] = oam.HIDDEN
        if m.cpu.mem_read(m.managers.buffers[0], 1024) != self.image:
            raise SystemExit(f"summon OAM reset at tick {tick}")
        if tick >= 3:
            self.finish()
        counts = {0: (1063, 1066, 1066, 1066, 1061)[slot], 8: 112, 17: 292, 24: 277, 42: 1183}
        if frame in counts:
            tiles = bytes(m.cpu.mem_read(VRAM + TILE_OFFSET, 8192))
            check("summon opaque pixels", opaque_pixels(tiles, tuple(objects)), counts[frame])
