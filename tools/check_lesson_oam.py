"""Check both linked tutorial OAM managers and their per-frame transfers."""

import struct

from check_shift import check
from duel_state import query_state
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2

INIT = ("func_0203f000", "func_0203f0d4", "func_0203f0d4")
SUBMIT = "NNS_G2dEntryOamManagerOam"
REMAINING, UPLOAD, RESET = "func_0203fa64", "func_0203f5fc", "NNS_G2dResetOamManagerBuffer"
FRAME = (REMAINING, UPLOAD, RESET)
HIDDEN = struct.pack("<H", 192)
EMPTY = HIDDEN * 512
ROTATIONS = (0, 256, -256, 0, 0, -256, 256, 0)

# Draw counters in ticks at 60 ticks per second. Vary the two shorter
# counters independently of the overall time limit and the dialogue clock.
TIMES = (
    (144000, 3600, 3599),
    (0, 0, -1),
    (59, 59, 60),
    (60, 3601, 3599),
    (3599, 3599, 3600),
    (3600, 3600, 3599),
    (35999, 36000, 36060),
    (36000, 0, 3599),
)


def timer_sprites(limit, left, right, mode, priority, highlighted, tick):
    """Predict secondary-engine attributes in submission order."""
    sprites = []
    if limit > 0 and mode != 2:
        minutes, seconds = divmod(limit // 60, 60)
        digits = (minutes // 10, minutes % 10, seconds // 10, seconds % 10)
        for i, digit in enumerate(digits):
            if i or digit:
                x = 84 + 8 * i + (3 if i >= 2 else 0)
                sprites.append((160, 0x4000 | x, 0x7000 | priority | (0x5F + digit)))
    for side, ticks in enumerate((left, right)):
        minutes, seconds = divmod(max(ticks, 0) // 60, 60)
        palette = 2
        if side == highlighted:
            mask = 32 if minutes else 8
            palette = 3 + bool(tick & mask)
        base = 11 if side == 0 else 213
        attr = palette << 12 | priority
        for dx, digit in zip((6, 15, 21), (minutes % 10, seconds // 10, seconds % 10)):
            sprites.append((184, base + dx, attr | (0x13A + digit)))
        sprites.append((184, base + 9, attr | 0x144))
    sprites.extend(((0x20B8, 38, 0x1137), (0x20B8, 209, 0x1138)))
    return sprites


class TimerDraw:
    """Isolate injected duel fields between the first and second stage 2 draws."""

    def __init__(self, addresses, word, store, controlled):
        self.addresses = addresses
        self.word = word
        self.store = store
        self.controlled = controlled
        self.saved = {}
        self.expected = []
        self.calls = []
        self.sequence = []

    def start(self, owner):
        check("timer draw owner", owner, self.addresses["data_ov003_022963f8"])
        game = self.addresses["gGameState"]
        guard = self.addresses["data_ov003_0228fa60"]
        check("tutorial draw mode", self.word(guard), 9)
        check("tutorial time display", self.word(game + 0xBB4), 0)
        check("tutorial time limit", self.word(game + 0xBB8), 0xFFFFFFFF)
        self.calls.clear()
        self.sequence = [0x021466D8, 0x0216D59C, 0x02170860]
        self.expected = []
        if not self.controlled:
            return

        def set_word(address, value):
            self.saved[address] = self.word(address)
            self.store(address, value & 0xFFFFFFFF)

        tick = self.word(game + 0x38)
        limit, left, right = TIMES[tick % len(TIMES)]
        mode = 2 if tick % 16 == 12 else 1
        set_word(game + 0xBB4, 1)
        set_word(game + 0xBB8, limit)
        set_word(game + 0xB80, mode)
        if tick % 16 == 15:
            set_word(guard, 6)
            self.sequence = [0x021466D8]
            return
        state = self.addresses["data_ov003_022943f8"]
        set_word(state + 0x12C, left)
        set_word(state + 0x130, right)
        set_word(self.addresses["data_ov003_022956c4"] + 0xCE8, 3 if tick & 2 else 0)
        # The two queries use opposite player indices. Use the linked
        # selection path, with the existing busy-slot stub returning zero.
        player = tick & 1
        set_word(self.addresses["data_ov003_02299114"] + 4, player)
        for i in range(2):
            set_word(self.addresses["data_ov003_0229911c"] + 4 * i, 0)
        selection = query_state(self.addresses)
        set_word(selection + 0x4C, int(bool(tick & 4)))
        set_word(selection + 0x74, (tick >> 1) & 1)
        override = tick % 8 == 3
        set_word(state + 0x154, int(override))
        highlighted = player ^ ((tick >> 1) & 1) if tick & 4 else None
        self.sequence.extend(((0x021BAD9C, player), (0x021BAD9C, player ^ 1)))
        self.expected = timer_sprites(limit, left, right, mode, 0x400 if tick & 2 else 0,
                                      0 if override else highlighted, tick)

    def finish(self):
        for address, value in self.saved.items():
            self.store(address, value)
        self.saved.clear()
        if self.calls != self.sequence:
            raise SystemExit(f"timer calls {self.calls}, expected {self.sequence}")


class LessonOam:
    def __init__(self, cpu, addresses):
        self.cpu = cpu
        self.addresses = addresses
        self.handles = (addresses["data_ov003_0229444c"], addresses["data_ov003_02294468"])
        self.buffers = tuple(addresses["data_02129820"] + 0x540 * i + 0x100 for i in range(2))
        self.images = [bytearray(EMPTY), bytearray(EMPTY)]
        self.calls = []
        self.sprites = [[], []]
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

    def submit(self, manager, source, count):
        engine = self.handles.index(manager)
        check("lesson sprite count", count, 1)
        index = struct.unpack("<H", self.cpu.mem_read(manager + 8, 2))[0]
        check(f"OAM engine {engine} submission index", index, len(self.sprites[engine]))
        self.sprites[engine].append(struct.unpack("<3H", self.cpu.mem_read(source, 6)))

    def capture_affine(self, count):
        """Read the renderer's direct submissions before the field uses the batch API."""
        manager = self.handles[0]
        check("objects before effect", len(self.sprites[0]), 0)
        for offset in (8, 14):
            check("effect OAM index", struct.unpack("<H", self.cpu.mem_read(manager + offset, 2))[0], count)
        for i in range(count):
            self.sprites[0].append(struct.unpack("<3H", self.cpu.mem_read(self.buffers[0] + 8 * i, 6)))

    def observe(self, name, manager, effect_count=0):
        """Observe the linked calls before the manager uploads and hides its objects."""
        engine = self.handles.index(manager)
        count = len(self.sprites[engine])
        index = struct.unpack("<H", self.cpu.mem_read(manager + 8, 2))[0]
        check(f"OAM engine {engine} next object before {name}", index, count)
        matrices = struct.unpack("<H", self.cpu.mem_read(manager + 14, 2))[0]
        check(f"OAM engine {engine} matrices before {name}", matrices, 2 + effect_count if engine == 0 else 0)
        self.calls.append((name, engine))

    def upload(self, arm, main, sub, *, effects=()):
        for name in FRAME:
            for manager in self.handles:
                self.observe(name, manager, len(effects))
                arm(name, manager)
        self.check_frame(main, sub, effects=effects)

    def check_frame(self, dialogue, timers, *, effects=()):
        if self.calls != [(name, engine) for name in FRAME for engine in range(2)]:
            raise SystemExit(f"tutorial OAM frame order: {self.calls}")
        for engine, (manager, buffer) in enumerate(zip(self.handles, self.buffers)):
            expected = timers if engine else dialogue
            if engine == 0 and effects:
                expected = [attrs for attrs, _ in effects] + dialogue
            if self.sprites[engine] != expected:
                raise SystemExit(f"OAM engine {engine} submissions {self.sprites[engine]}, expected {expected}")
            image = self.images[engine]
            if engine == 0:
                # The fourth halfword of four consecutive objects holds one matrix.
                coefficients = [value for _, matrix in effects for value in matrix]
                for i, coefficient in enumerate((*coefficients, *ROTATIONS)):
                    struct.pack_into("<h", image, 8 * i + 6, coefficient)
            for i, attributes in enumerate(expected):
                struct.pack_into("<3H", image, 8 * i, *attributes)
            if self.cpu.mem_read(0x07000000 + engine * 0x400, 0x400) != image:
                raise SystemExit(f"tutorial OAM upload mismatch on engine {engine}")
            # Reset hides objects by replacing only attribute 0. Keep stale attributes 1 and 2.
            for i in range(len(expected)):
                image[8 * i:8 * i + 2] = HIDDEN
            if self.cpu.mem_read(buffer, 0x400) != image:
                raise SystemExit(f"tutorial OAM reset mismatch on engine {engine}")
            if any(self.cpu.mem_read(manager + 8, 2)) or any(self.cpu.mem_read(manager + 14, 2)):
                raise SystemExit(f"tutorial OAM indices not reset on engine {engine}")
            self.sprites[engine].clear()
        self.calls.clear()
