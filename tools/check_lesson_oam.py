"""Check both linked tutorial OAM managers and their per-frame transfers."""

import struct

from check_shift import check
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2

INIT = ("func_0203f000", "func_0203f0d4", "func_0203f0d4")
SUBMIT = "NNS_G2dEntryOamManagerOam"
REMAINING, UPLOAD, RESET = "func_0203fa64", "func_0203f5fc", "func_0203f924"
FRAME = (REMAINING, UPLOAD, RESET)
HIDDEN = struct.pack("<H", 192)
EMPTY = HIDDEN * 512


class LessonOam:
    def __init__(self, cpu, addresses):
        self.cpu = cpu
        self.addresses = addresses
        self.handles = (addresses["data_ov003_0229444c"], addresses["data_ov003_02294468"])
        self.buffers = tuple(addresses["data_02129820"] + 0x540 * i + 0x100 for i in range(2))
        self.images = [bytearray(EMPTY), bytearray(EMPTY)]
        self.calls = []
        self.sprites = []
        for engine, (manager, buffer) in enumerate(zip(self.handles, self.buffers)):
            # Engine, first/last/next object and first/last/next affine matrix.
            fields = struct.unpack("<I6H", cpu.mem_read(manager, 16))
            if fields != (engine, 0, 127, 0, 0, 31, 0) or any(cpu.mem_read(manager + 0x14, 4)):
                raise SystemExit(f"tutorial OAM manager {engine} initialization: {fields}")
            owner = bytes(cpu.mem_read(manager + 0x10, 2))
            if owner == b"\xff\xff" or cpu.mem_read(buffer - 0x100, 0x100) != owner * 128:
                raise SystemExit(f"tutorial OAM object reservation {engine}")
            if cpu.mem_read(buffer + 0x400, 0x40) != owner * 32 or cpu.mem_read(buffer, 0x400) != EMPTY:
                raise SystemExit(f"tutorial OAM matrix reservation or initial image {engine}")

    def check_capacity(self, call):
        """Probe the last two slots on each engine, outside the dialogue replay."""
        cpu = self.cpu
        source = 0x023C0000
        data = bytes(range(24))
        saved = bytes(cpu.mem_read(source, len(data)))
        cpu.mem_write(source, data)

        def invoke(name, count=0):
            cpu.reg_write(UC_ARM_REG_R0, manager)
            cpu.reg_write(UC_ARM_REG_R1, source)
            cpu.reg_write(UC_ARM_REG_R2, count)
            call(self.addresses[name])
            return cpu.reg_read(UC_ARM_REG_R0)

        hardware = bytes(cpu.mem_read(0x07000000, 0x800))
        for engine, (manager, buffer) in enumerate(zip(self.handles, self.buffers)):
            reservations = bytes(cpu.mem_read(buffer + 0x400, 0x40))
            # Distinct affine coefficients also reveal a missing or misdirected upload.
            affine = struct.pack("<H", 0x1200 + engine)
            cpu.mem_write(buffer + 0x3FE, affine)
            before = EMPTY[:-2] + affine
            cpu.mem_write(manager + 8, struct.pack("<H", 126))
            check("two OAM slots left", invoke(REMAINING), 2)
            check("oversized OAM batch", invoke(SUBMIT, 3), 0)
            check("rejected batch capacity", invoke(REMAINING), 2)
            if cpu.mem_read(buffer, 0x400) != before:
                raise SystemExit("oversized OAM batch wrote a partial entry")
            check("exact OAM fit", invoke(SUBMIT, 2), 1)
            check("full OAM manager", invoke(REMAINING), 0)
            check("full OAM overflow", invoke(SUBMIT, 1), 0)
            check("empty OAM batch", invoke(SUBMIT, 0), 1)
            check("full OAM index", struct.unpack("<H", cpu.mem_read(manager + 8, 2))[0], 128)
            expected = EMPTY[:-16] + data[:6] + HIDDEN + data[8:14] + affine
            if cpu.mem_read(buffer, 0x400) != expected:
                raise SystemExit(f"OAM engine {engine} batch stride or affine word changed")
            if cpu.mem_read(buffer + 0x400, 0x40) != reservations:
                raise SystemExit(f"OAM engine {engine} overflow damaged matrix reservations")
            invoke(UPLOAD)
            if cpu.mem_read(0x07000000 + engine * 0x400, 0x400) != expected:
                raise SystemExit(f"OAM engine {engine} end-of-buffer upload failed")
            cpu.mem_write(manager + 14, struct.pack("<H", 32))
            invoke(RESET)
            check("reset OAM capacity", invoke(REMAINING), 128)
            if any(cpu.mem_read(manager + 14, 2)):
                raise SystemExit(f"OAM engine {engine} affine index not reset")
            cpu.mem_write(buffer, EMPTY)
        cpu.mem_write(0x07000000, hardware)
        cpu.mem_write(source, saved)

    def observe(self, name, manager):
        """Observe the linked calls before the manager uploads and hides its objects."""
        engine = self.handles.index(manager)
        count = len(self.sprites) if engine == 0 else 0
        index = struct.unpack("<H", self.cpu.mem_read(manager + 8, 2))[0]
        check(f"OAM engine {engine} next object before {name}", index, count)
        self.calls.append((name, engine))

    def check_frame(self, expected):
        if self.sprites != expected:
            raise SystemExit(f"dialogue OAM submissions {self.sprites}, expected {expected}")
        if self.calls != [(name, engine) for name in FRAME for engine in range(2)]:
            raise SystemExit(f"tutorial OAM frame order: {self.calls}")
        for i, attributes in enumerate(expected):
            struct.pack_into("<3H", self.images[0], 8 * i, *attributes)
        for engine, (manager, buffer) in enumerate(zip(self.handles, self.buffers)):
            image = self.images[engine]
            if self.cpu.mem_read(0x07000000 + engine * 0x400, 0x400) != image:
                raise SystemExit(f"tutorial OAM upload mismatch on engine {engine}")
            # Reset hides objects by replacing only attribute 0. Keep stale attributes 1 and 2.
            for i in range(len(expected) if engine == 0 else 0):
                image[8 * i:8 * i + 2] = HIDDEN
            if self.cpu.mem_read(buffer, 0x400) != image:
                raise SystemExit(f"tutorial OAM reset mismatch on engine {engine}")
            if any(self.cpu.mem_read(manager + 8, 2)) or any(self.cpu.mem_read(manager + 14, 2)):
                raise SystemExit(f"tutorial OAM indices not reset on engine {engine}")
        self.sprites.clear()
        self.calls.clear()
