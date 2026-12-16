"""Replay the six phase buttons in the linked overlay 3 tutorial draw."""

import lz
from check_phase_display import phase_display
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

    def check_input(self, module, cards, panel, files, events):
        """Replay a controlled empty field before the dialogue hooks skip the phase update."""
        cpu, addr, word, store = self.cpu, self.addresses, self.word, self.store
        state = addr["data_ov003_022943f8"]
        duel = addr["data_ov003_0229dd14"]
        query = addr["data_ov003_0229dd94"]
        lesson = addr["data_ov003_022985f4"]
        controls = addr["data_ov003_02296df8"]
        field = addr["data_ov003_022963f8"]
        output = 0x02370000
        # The availability checks use Card_GetInternalId even without monsters.
        store(addr["sCardDb"] + 0x10, 0x02374000)
        store(0x02374038, 0x02380000)
        store(0x0237403C, 0x02375000)
        cpu.mem_write(0x02380000, cards["card_prop.bin"])
        cpu.mem_write(0x02375000, cards["card_intid.bin"])
        store(addr["data_020b9900"], output)
        start = module[1] + module[2]
        initial = bytes(cpu.mem_read(start, module[3]))
        calls = []

        def observe(uc, pc, size, name):
            args = tuple(uc.reg_read(reg) for reg in (
                UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3
            ))
            if name == "mask":
                calls.append(name)
            elif name == "select":
                calls.append((name, *args[:2]))
            elif name == "action":
                calls.append((name, *args[:3]))
            elif name in ("sound", "notify"):
                calls.append((name, *args))
                if name == "notify" and args[0] in (5, 38):
                    return
                uc.reg_write(UC_ARM_REG_R0, 0)
                uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            else:
                calls.append((name, *args))

        cursor = addr["data_020b9904"]
        check("phase playback cursor", cursor, addr["gGameState"] + 0x1C78)

        def verify_request(phase, slot, player, accepted, advanced, recorded):
            check("pending phase", word(query + 0x4C), 0 if accepted else phase)
            check("phase request", word(query + 0x6C), 13 + slot if accepted else 0xFF)
            check("phase player", word(query + 0x74), player if accepted else player ^ 1)
            check("phase flag", word(query + 0x58), int(not accepted))
            check("phase record count", word(state + 0x1A0), int(advanced))
            check("phase record cursor", word(cursor), output + 2 * advanced)
            record = bytes((7 | player << 7, slot)) if recorded else b"\xCC\xCC"
            if cpu.mem_read(output - 1, 4) != b"\xCC" + record + b"\xCC":
                raise SystemExit(f"wrong phase record for slot {slot}, player {player}")

        def playback(phase, slot, player):
            # Rewind the cursor and clear the request without rewriting the captured bytes.
            store(self.player + 4, 4)
            store(query + 0x4C, phase)
            store(query + 0x58, 1)
            store(query + 0x6C, 0xFF)
            store(query + 0x74, player ^ 1)
            store(state + 0x1A0, 0)
            store(cursor, output)
            for side, mode, apply in ((player ^ 1, 1, False), (player, 0, False), (player, 1, True)):
                calls.clear()
                cpu.reg_write(UC_ARM_REG_R0, side)
                cpu.reg_write(UC_ARM_REG_R1, mode)
                self.call(addr["func_ov003_0219e684"] | 1)
                check("phase playback return", cpu.reg_read(UC_ARM_REG_R0), 0)
                expected = [("action", 7, player, slot)] if apply else []
                if calls != expected:
                    raise SystemExit(f"phase playback {side}, mode {mode}: {calls}, expected {expected}")
                verify_request(phase, slot, player, apply, apply, True)

        def gesture(phase, mask, slot, *, end=None, player=0, turn=1, mode=9, effect_kind=None,
                    stage=0, index=0, pause=0, delay=0, enabled=1, suppress=False):
            # Restore the initialized banks, animation objects and duel state for each gesture.
            cpu.mem_write(start, initial)
            cpu.mem_write(output - 1, b"\xCC" * 4)
            store(cursor, output)
            if effect_kind is not None:
                # Slot 11 points at record 1. The key maps to zero in the BYYP CID table.
                head = addr["data_ov003_0229acd2"] + (player ^ 1) * 0xB3C + 11 * 0x14
                cpu.mem_write(head, b"\x01\x00")
                store(addr["data_ov003_0229d33c"] + 10, 0x0EB7 | (effect_kind << 16))
            store(addr["gGameState"] + 0xB80, mode)
            store(self.player, player)
            if suppress:
                store(self.player + 4, 4)
            store(state + 0x120, pause)
            store(state + 0x124, delay)
            store(lesson, stage)
            store(lesson + 12, index)
            store(duel + 0x34, player)
            store(duel + 0x40, turn)
            store(duel + 0x48, phase)
            store(query + 0x4C, phase)
            store(query + 0x54, enabled)
            store(query + 0x58, 1)
            store(query + 0x6C, 0xFF)
            store(query + 0x74, player ^ 1)
            store(controls, 1)
            store(field + 0x8B0, 2)
            store(field + 0x8B4, 3)
            blocked = bool(pause or delay)
            x = 2 + 44 * slot
            last = 33 + 44 * (slot if end is None else end)
            hit = slot if mask & (1 << slot) else -1
            accepted = False
            with panel(cpu, addr, self.call, store) as sample:
                for step, (px, py, held) in enumerate((
                    (x, 88, 1), (last, 103, 1), (last, 103, 0), (0, 0, 0)
                )):
                    sample(px, py, held)
                    calls.clear()
                    self.invoke("func_ov003_0217edd0")
                    expected = [] if blocked else ["mask"]
                    selected = hit if step == 0 or (end is None and step < 3) else -1
                    visible = 0 if accepted else mask
                    check("phase availability", word(self.owner + 0x3D4), visible)
                    check("phase hidden buttons", word(self.owner + 0x3CC), 63 ^ visible)
                    check("phase touched button", word(self.owner + 8), selected & 0xFFFFFFFF)
                    if step == 2 and selected >= 0:
                        expected.append(("select", controls, selected))
                        if mode == 9:
                            expected.append(("gate", player, 13, 0, selected + 13))
                        # Stage 3 blocks input below lesson index 20 in this fixture.
                        accepted = mode != 9 or stage != 3 or index >= 20
                        if accepted:
                            expected.append(("action", 7, player, selected))
                            expected.append(("sound", 74, 0xFFFFFFFF, 0, 1))
                    if calls != expected:
                        raise SystemExit(f"phase {phase}, slot {slot}, step {step}: {calls}, expected {expected}")
                    check("phase control", word(controls), int(not accepted))
                    check("phase field", word(field + 0x8B0), 0 if accepted else 2)
                    check("phase field timer", word(field + 0x8B4), 0 if accepted else 3)
                    recorded = accepted and not suppress
                    verify_request(phase, slot, player, accepted, recorded, recorded)
            if recorded:
                playback(phase, slot, player)

        hooks = []
        try:
            for name, symbol in (
                ("mask", "func_ov003_0224c46c"), ("select", "func_ov003_0217a664"),
                ("gate", "func_ov003_02195254"), ("action", "func_ov003_0219e59c"),
                ("sound", "func_02034b80"),
                ("notify", "func_ov003_0219c99c"),
            ):
                pc = addr[symbol]
                hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))
            gesture(2, 0x28, 3)
            gesture(2, 0x28, 4)
            gesture(2, 0x20, 3, turn=0)
            gesture(2, 0x20, 3, effect_kind=5)
            gesture(2, 0x28, 3, effect_kind=6)
            gesture(2, 0x20, 5, turn=0, mode=0)
            gesture(3, 0x30, 4, player=1)
            gesture(3, 0x30, 5, player=1, mode=0)
            gesture(3, 0x30, 4, end=5)
            gesture(3, 0x30, 5, suppress=True)
            gesture(2, 0x28, 3, stage=3, index=19)
            gesture(2, 0x28, 3, stage=3, index=20)
            gesture(2, 0, 3, enabled=0)
            gesture(2, 0, 3, mode=10)
            gesture(2, 0, 3, pause=2)
            gesture(2, 0, 3, delay=1)
            gesture(4, 0, 5)
            for player in (0, 1):
                for slot, index in ((3, 19), (3, 20), (5, 20)):
                    # Repeat accepted changes with player zero already on screen.
                    for shown in ((False, True) if index == 20 else (False,)):
                        cpu.mem_write(start, initial)
                        owner = addr["data_ov003_022972d4"] + 12
                        check("initial HUD owner", word(owner), 0xFFFFFFFF)
                        if shown:
                            store(owner, 0)
                        self.check_phase_change(
                            panel, calls, output, start, len(initial), player, slot, index, files, events
                        )
        finally:
            for handle in hooks:
                cpu.hook_del(handle)
            cpu.mem_write(start, initial)

    def check_phase_change(self, panel, calls, output, start, size, player, slot, index, files, events):
        """Let the duel update open its own query and dispatch the resulting command."""
        cpu, addr, word, store = self.cpu, self.addresses, self.word, self.store
        duel = addr["data_ov003_0229dd14"]
        query = addr["data_ov003_0229dd94"]
        lesson = addr["data_ov003_022985f4"]
        control = addr["data_ov003_0229a360"]
        queue = addr["data_ov003_02299b68"]
        active = addr["data_ov003_02299b60"]
        cursor = addr["data_020b9904"]
        count = addr["data_ov003_022943f8"] + 0x1A0

        def update(stage, step, *, phase=2, queued=0, busy=0, expected=()):
            calls.clear()
            self.call(addr["func_ov003_0219d470"] | 1, limit=200000)
            label = f"phase {slot}, player {player}, index {index}, stage {stage}/{step}"
            check(f"{label} return", cpu.reg_read(UC_ARM_REG_R0), 0)
            check(f"{label} duel", word(duel + 0x70), 0)
            check(f"{label} stage", word(duel + 0x74), stage)
            check(f"{label} step", word(duel + 0x78), step)
            check(f"{label} phase", word(duel + 0x48), phase)
            check(f"{label} queue", word(control + 8), queued)
            check(f"{label} active", word(control + 12), busy)
            if tuple(calls) != expected:
                raise SystemExit(f"{label}: {calls}, expected {expected}")

        # A zero LP total takes the end-of-duel branch before the phase handler.
        for side in (0, 1):
            store(addr["data_ov003_0229ac94"] + side * 0xB3C, 8000)
        store(addr["gGameState"] + 0xB80, 9)
        store(self.player, player)
        store(lesson, 3)
        store(lesson + 12, index)
        store(duel + 0x34, player)
        store(duel + 0x40, 1)
        store(duel + 0x48, 2)
        store(duel + 0x74, 3)
        store(duel + 0x78, 2)
        store(cursor, output)
        cpu.mem_write(output - 1, b"\xCC" * 6)
        update(3, 3)
        check("opened phase query", word(query + 0x4C), 2)
        check("phase query side", word(query + 0x74), player)
        check("phase query before notification", word(query + 0x54), 0)
        update(3, 3, expected=(("notify", 4, 2, 0, 0),))
        check("phase query ready", word(query + 0x54), 1)
        ready = bytes(cpu.mem_read(start, size))
        calls.clear()
        with panel(cpu, addr, self.call, store) as sample:
            x = 2 + 44 * slot
            for px, py, held in ((x, 88, 1), (x + 31, 103, 1), (x + 31, 103, 0)):
                sample(px, py, held)
                self.invoke("func_ov003_0217edd0")
        check("phase before dispatch", word(duel + 0x48), 2)
        if ("gate", player, 13, 0, slot + 13) not in calls:
            raise SystemExit(f"phase {slot} did not reach the tutorial gate at index {index}")
        if index == 19:
            for _ in range(9):
                update(3, 3)
                check("veto leaves query open", word(query + 0x4C), 2)
                check("veto keeps buttons enabled", word(query + 0x54), 1)
                check("veto leaves request empty", word(query + 0x6C), 0)
            check("veto record count", word(count), 0)
            check("veto cursor", word(cursor), output)
            if cpu.mem_read(output - 1, 6) != b"\xCC" * 6:
                raise SystemExit("veto modified the action log")
            return

        opcode = (player << 15) | (10 + slot)
        record = bytes((0xCC, 7 | player << 7, slot, 8 | (player ^ 1) << 7, 0, 0xCC))
        for replay in (False, True):
            if replay:
                # Rewind the field and the cursor, retaining the actual touch record.
                cpu.mem_write(start, ready)
                store(cursor, output)
                for side in (0, 1):
                    store(addr["data_ov003_0229911c"] + 4 * side, 4)
            expected = (("action", 7, player, slot),) if replay else ()
            update(3, 21 if slot == 3 else 30, expected=expected)
            check("resolved phase query", word(query + 0x4C), 0)
            check("consumed phase request", word(query + 0x6C), slot + 13)
            check("phase selection count", word(count), 1)
            check("phase selection cursor", word(cursor), output + 2)
            for tick in range(5):
                # Playback takes the other side's action 8 from the same buffer.
                expected = ()
                if not replay and tick == 2:
                    expected = (("notify", 54, 3, 1, 0),)
                if not replay and tick == 3:
                    expected = (("action", 8, player ^ 1, 0),)
                update(3, 215 if slot == 3 else 31, expected=expected)
                check("phase response count", word(count), 1 + (tick >= 3))
            if slot == 5:
                update(4, 0)
            stage, step = (3, 22) if slot == 3 else (4, 1)
            update(stage, step, queued=1)
            check("queued phase command", word(queue), opcode)
            check("queued phase arguments", word(queue + 4), 0)
            expected = (("notify", 5, player, slot, 0),)
            if slot == 3:
                expected += (("sound", 95, 0xFFFFFFFF, 0, 1),)
            with phase_display(self, files, events, player, slot) as advance:
                update(stage, step, phase=slot, busy=1, expected=expected)
                check("active phase command", word(active), opcode)
                check("active phase arguments", word(active + 4), 0)
                check("phase command step", word(control + 16), 1)
                calls.clear()
                advance()
                self.call(addr["func_ov003_021c4028"] | 1, limit=100000)
            if calls != [("notify", 38, 0, 0, slot + 1)]:
                raise SystemExit(f"phase completion notifications: {calls}")
            check("phase command return", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("phase command idle", word(control + 12), 0)
            check("phase after command", word(duel + 0x48), slot)
            check("phase change record count", word(count), 2)
            check("phase change cursor", word(cursor), output + 4)
            if cpu.mem_read(output - 1, 6) != record:
                raise SystemExit(f"phase change corrupted record for player {player}, slot {slot}")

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
