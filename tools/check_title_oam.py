"""Independently assemble the two title OAM images from the decoded title banks."""

import struct
from math import lcm

import nanr
import ncer
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2

# Initialization fills halfwords, while the per-frame reset fills words.
INITIAL = struct.pack("<H", 192) * 512
RESET = struct.pack("<I", 192) * 256
HARDWARE = 0x07000000
SUB_TILES = 0x06600000


class TitleCells:
    def __init__(self, cells, animation, tile_offset):
        mapping, objects = ncer.layout(cells)
        check("title cell mapping", mapping, 2)
        self.tile = tile_offset // 128
        self.cells = [[] for _ in range(ncer.cell_count(cells))]
        for (index, _), pos in objects.items():
            self.cells[index].append(ncer.OBJECT.unpack_from(cells, pos))
        self.sequences, _ = nanr.parse(animation, len(self.cells))

    def period(self, sequence):
        anim = self.sequences[sequence]
        if anim.playback != 2 or anim.mode not in (nanr.CELL, nanr.TRANSLATE):
            raise ValueError(f"unsupported title cell animation {sequence}")
        period = sum(duration for duration, _ in anim.frames)
        if not period:
            raise ValueError(f"empty title cell animation {sequence}")
        return period

    def objects(self, sequence, tick, x, y, palette):
        anim = self.sequences[sequence]
        tick %= self.period(sequence)
        for duration, payload in anim.frames:
            if tick < duration:
                break
            tick -= duration
        cell = struct.unpack_from("<H", payload)[0]
        if anim.mode == nanr.TRANSLATE:
            dx, dy = struct.unpack_from("<hh", payload, 4)
            x += dx
            y += dy
        for a, b, c in self.cells[cell]:
            if a & ncer.AFFINE:
                raise ValueError("unexpected affine title object")
            yield (a & 0xFF00 | (a + y) & 0xFF,
                   b & 0xFE00 | (b + x) & 0x1FF,
                   (c & 0xFFF) + self.tile | palette << 12)


def bike_period(slots):
    """The child animations keep advancing across single-frame NMAR loops."""
    periods = [slot.cells.period(anim) for slot in slots
               for anim, _, _, _ in slot.frames[slot.sequence][2]]
    if len(periods) != 3:
        raise ValueError(f"expected three title bikes, got {len(periods)}")
    return lcm(*periods)


class TitleOam:
    def __init__(self, replay):
        self.replay = replay
        self.cpu = replay.cpu
        self.managers = (replay.addr["data_ov031_021b83e4"], replay.addr["data_ov031_021b8400"])
        self.buffers = tuple(replay.addr["data_02129820"] + 0x100 + i * 0x540 for i in range(2))
        self.cpu.mem_map(0x04000000, 0x2000)
        self.cpu.mem_map(SUB_TILES, 0x20000)
        self.cpu.mem_map(HARDWARE, 0x1000)
        self.uploads = []
        for engine, name in enumerate(("GX_LoadOAM", "GXS_LoadOAM")):
            pc = replay.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe, engine, begin=pc, end=pc)

    def observe(self, cpu, pc, size, engine):
        check("title OAM source", cpu.reg_read(UC_ARM_REG_R0), self.buffers[engine])
        check("title OAM offset", cpu.reg_read(UC_ARM_REG_R1), 0)
        check("title OAM length", cpu.reg_read(UC_ARM_REG_R2), 1024)
        if self.replay.dma:
            self.replay.dma.oam(self.buffers[engine], HARDWARE + engine * 1024)
        self.uploads.append(engine)

    def start(self):
        self.replay.call("func_ov031_02166b24", 0)
        for engine, (manager, buffer) in enumerate(zip(self.managers, self.buffers)):
            fields = struct.unpack("<I6H", self.cpu.mem_read(manager, 16))
            if fields != (engine, 0, 127, 0, 0, 31, 0) or self.cpu.mem_read(buffer, 1024) != INITIAL:
                raise SystemExit(f"title OAM initialization for engine {engine}: {fields}")
        self.blank = INITIAL

    def frame(self, sprites):
        expected = bytearray(self.blank)
        count = 0
        for slot, sequence, (x, y), tick in sprites:
            _, _, nodes = slot.frames[sequence]
            for anim, dx, dy, _ in nodes:
                for attrs in slot.cells.objects(anim, tick - 1, x + dx, y + dy, slot.number):
                    struct.pack_into("<3H", expected, 8 * count, *attrs)
                    count += 1
        for engine, (manager, buffer) in enumerate(zip(self.managers, self.buffers)):
            index = struct.unpack("<H", self.cpu.mem_read(manager + 8, 2))[0]
            check(f"title OAM index {engine}", index, count if engine else 0)
            image = expected if engine else self.blank
            actual = self.cpu.mem_read(buffer, 1024)
            if actual != image:
                pos = next(i for i, pair in enumerate(zip(actual, image)) if pair[0] != pair[1]) & ~7
                raise SystemExit(f"title OAM engine {engine} object {pos // 8}: "
                                 f"{actual[pos:pos+8].hex()}, expected {image[pos:pos+8].hex()}")

        # The title wrapper uploads the sub engine first, then the main engine.
        self.cpu.mem_write(HARDWARE, b"\xA5" * 2048)
        self.replay.call("func_ov031_02179428", 0)
        if self.replay.dma:
            self.replay.dma.idle()
        if self.uploads != [1, 0]:
            raise SystemExit(f"title OAM upload order: {self.uploads}")
        self.uploads.clear()
        if self.cpu.mem_read(HARDWARE, 2048) != self.blank + expected:
            raise SystemExit("title OAM upload differs from the two prepared images")
        for manager, buffer in zip(self.managers, self.buffers):
            check("title OAM index after reset", self.replay.word(manager + 8) & 0xFFFF, 0)
            if self.cpu.mem_read(buffer, 1024) != RESET:
                raise SystemExit("title OAM reset left a visible object")
        self.blank = RESET
