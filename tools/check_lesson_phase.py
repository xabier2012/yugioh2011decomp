"""Replay the six phase buttons in the linked overlay 3 tutorial draw."""

import lz
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
)

INIT = "func_ov003_0217eb80"
LOAD = "func_ov003_0217e920"
SELECT = "func_ov003_0217e814"
HIT = "func_ov003_0217ed44"
DRAW = "func_ov003_0217f068"
ADVANCE = "func_020403a4"
TILES = (0x11780, 0x11B80, 0x12180, 0x12780, 0x12F80, 0x13980)
# Each row gives the cell indices at ticks 0, 8, 16 and 24 in sequence 3.
CELLS = ((0, 1), (0, 1, 0, 2), (0, 1, 2, 1), (2, 3), (2, 3, 4, 3), (3, 4, 5, 6))


def phase_sprites(sequences, tick, palette):
    """Predict the main OAM attributes independently of the linked cell decoder."""
    sprites = []
    for slot, sequence in enumerate(sequences):
        if not sequence:
            continue
        if sequence == 3:
            frames = CELLS[slot]
            cell = frames[(tick // 8) % len(frames)]
        elif sequence == 2:
            cell = (0, 0, 0, 1, 1, 2)[slot]
        else:
            cell = int(slot == 5)
        # Cells 0 and 1 of the sixth NCER share tile 0. Active sequences start at cell 1.
        tile = TILES[slot] // 128 + 4 * (cell - int(slot == 5))
        sprites.append((0x6058, 0x8002 + 44 * slot, (palette << 12) | 0x800 | tile))
    return sprites


class PhaseButtons:
    def __init__(self, cpu, addresses, word, store, call):
        self.cpu = cpu
        self.addresses = addresses
        self.word = word
        self.store = store
        self.call = call
        self.owner = addresses["data_ov003_02296ed8"]
        self.player = addresses["data_ov003_02299114"] + 4
        self.start_state = addresses["data_ov003_022956c4"] + 0xCE8
        self.advances = []

    def invoke(self, name, *args):
        for register, value in zip(
            (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3),
            (self.owner, *args),
        ):
            self.cpu.reg_write(register, value)
        self.call(self.addresses[name], limit=100000)
        return self.cpu.reg_read(UC_ARM_REG_R0)

    def load(self, files, events):
        """Keep NCER and NANR resident. The game releases each temporary upload."""
        paths = []
        expected = [LOAD]
        released = []
        for slot, offset in enumerate(TILES):
            stem = f"/Duel2D/phase_btn{slot + 1:02}"
            base = 0x023E0000 + slot * 0x1000
            for suffix, delta in (("ncer", 0), ("nanr", 0x200), ("ncgr", 0x7000)):
                paths.append((stem + ".LZ" + suffix, base + delta))
                expected.append("File_Load")
            expected.append(
                ("func_020833d0", base + 0x7030, offset, (2, 3, 3, 4, 5, 6)[slot] * 512)
            )
            released.append(("buffer", base + 0x7000))
            if slot == 0:
                paths.extend(
                    (
                        (stem + ".LZnclr", 0x023E6000),
                        ("/Duel2D/ph_color_change.LZ5bg", 0x023E6400),
                    )
                )
                expected.extend(
                    (
                        "File_Load",
                        "GX_BeginLoadOBJExtPltt",
                        ("GX_LoadOBJExtPltt", 0x023E6028, 0x200, 0x200),
                        "GX_EndLoadOBJExtPltt",
                        ("File_Free", 0x023E6000),
                        "File_Load",
                        "Display_LoadGraphics",
                        ("File_Free", 0x023E6400),
                    )
                )
        expected.extend((SELECT, slot, 0) for slot in range(6))
        expected.append("Overlay_RestoreDuelSecond")
        calls = []

        def intercept(uc, pc, size, name):
            a, b, c = (
                uc.reg_read(reg)
                for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
            )
            result = 0
            if name in (LOAD, SELECT):
                check("phase setup owner", a, self.owner)
                calls.append(name if name == LOAD else (name, b, c))
                return
            if name == "File_Load":
                path, result = paths.pop(0)
                if uc.mem_read(a, len(path) + 1) != path.encode() + b"\0" or (b, c) != (
                    4,
                    0,
                ):
                    raise SystemExit(f"expected phase asset {path}")
                raw = lz.decompress(files[path.lower()])
                if len(raw) > (
                    0x1000
                    if path.endswith("ncgr")
                    else 0x400
                    if result >= 0x023E6000
                    else 0x200
                ):
                    raise SystemExit(f"phase test buffer overflow for {path}")
                uc.mem_write(result, raw)
                calls.append(name)
            elif name == "File_Free":
                calls.append((name, a))
            elif name in ("func_020833d0", "GX_LoadOBJExtPltt"):
                calls.append((name, a, b, c))
            else:
                if name == "Display_LoadGraphics":
                    check("phase color source", self.word(a), 0x023E6400)
                    check("phase color layer", self.word(a + 20) & 0x1F, 0x14)
                calls.append(name)
            uc.reg_write(UC_ARM_REG_R0, result)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        hooks = []
        for name in {item if isinstance(item, str) else item[0] for item in expected}:
            address = self.addresses[name]
            hooks.append(
                self.cpu.hook_add(
                    UC_HOOK_CODE, intercept, name, begin=address, end=address
                )
            )
        try:
            self.invoke(INIT)
        finally:
            for hook in hooks:
                self.cpu.hook_del(hook)
        if paths or calls != expected or events != [*released, ("unload", 47)]:
            raise SystemExit(
                f"phase setup calls {calls}, heap and overlay events {events}"
            )
        events.clear()
        check("phase initial selection", self.word(self.owner + 4), 7)
        check("phase hidden mask", self.word(self.owner + 0x3CC), 63)
        check("phase initialized", self.word(self.owner + 0x3D0), 1)
        for slot in range(6):
            bank = 0x023E0000 + slot * 0x1000
            check("phase cells", self.word(self.owner + 12 + slot * 4), bank)
            check(
                "phase animation", self.word(self.owner + 36 + slot * 4), bank + 0x200
            )

    def hit_test(self):
        for slot in range(6):
            x = 2 + slot * 44
            bit = 1 << slot
            for dx, y, mask, result in (
                (0, 88, bit, slot),
                (31, 103, 63, slot),
                (0, 88, 63 ^ bit, -1),
                (-1, 88, 63, -1),
                (32, 88, 63, -1),
                (0, 87, 63, -1),
                (0, 104, 63, -1),
            ):
                check(
                    "phase hit", self.invoke(HIT, x + dx, y, mask), result & 0xFFFFFFFF
                )

    def prepare(self, language):
        # The normal tutorial starts hidden. Replays feed controlled sequences to the real setter.
        self.tick = 0
        self.frame = 0
        self.check_block = language == 5
        self.sequences = (0,) * 6
        if language is not None:
            self.sequences = (
                (3,) * 6,
                (1,) * 6,
                (2,) * 6,
                (1, 0, 2, 0, 3, 0),
                (0, 3, 0, 2, 0, 1),
                (0, 0, 0, 0, 0, 3),
                (3, 2, 1, 1, 2, 3),
            )[language]
            for slot, sequence in enumerate(self.sequences):
                self.invoke(SELECT, slot, sequence, 0)
        hidden = sum(
            1 << slot for slot, sequence in enumerate(self.sequences) if not sequence
        )
        check("phase selection mask", self.word(self.owner + 0x3CC), hidden)

    def start(self, owner):
        check("phase draw owner", owner, self.owner)
        self.advances.clear()
        self.side = self.word(owner)
        self.blocked = self.check_block and self.frame == 1
        check("phase idle", self.word(self.start_state), 0)
        if self.blocked:
            self.store(self.start_state, 8)
        palette = 1
        if any(self.sequences):
            palette += self.tick & 1
            self.store(owner, (self.word(self.player) & 1) ^ (palette - 1))
        self.expected = (
            [] if self.blocked else phase_sprites(self.sequences, self.tick, palette)
        )

    def finish(self):
        self.store(self.owner, self.side)
        if self.blocked:
            self.store(self.start_state, 0)
        expected = [
            (self.owner + 0x6C + slot * 0x58, 0x1000)
            for slot, sequence in enumerate(self.sequences)
            if sequence and not self.blocked
        ]
        if self.advances != expected:
            raise SystemExit(f"phase advances {self.advances}, expected {expected}")
        self.frame += 1
        if not self.blocked:
            self.tick += 1
