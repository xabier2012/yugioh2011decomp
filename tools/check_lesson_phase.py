"""Replay the six phase buttons in the linked overlay 3 tutorial draw."""

from functools import partial

import lz
from check_draw_effect import check_nested_effects, resolve_draw_effect
from check_draw_icon import draw_prompt, phase_prompt
from check_phase_display import display_transfers, phase_display
from check_response_window import ResponseWindow, response_record
from check_shift import check
from check_turn_display import turn_display
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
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
ADVANCE = "NNS_G2dTickCellAnimation"
# Initial hand, deck and optional opposing field slot (index, +0x40 value, +0x44 flags).
DRAW_CASES = (
    ((), (), None),
    ((), (0x1567,), None),
    ((0x1144,), (0x1567, 0x1234), None),
    ((), (0x1567,), (0, 1, 0)),
    ((), (0x1567,), (4, 1, 0)),
    ((), (0x1567,), (0, 0, 0)),
    ((), (0x1567,), (0, 2, 0)),
    ((), (0x1567,), (0, 1, 1 << 27)),
    ((), (0x1567,), (4, 1, 1 << 26)),
)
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
                ("GX_LoadOBJ", base + 0x7030, offset, (2, 3, 3, 4, 5, 6)[slot] * 512)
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
            elif name in ("GX_LoadOBJ", "GX_LoadOBJExtPltt"):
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
        battle = field + 0x954
        response = ResponseWindow(self, cards, files, events)
        writes = []

        def field_write(uc, access, site, size, value, data):
            writes.append((site - battle, size, value))

        def dispatched(uc, pc, size, data):
            # At the Thumb return from the ARM dispatcher, before the next notification.
            if response.active or (calls and calls[-1][:2] in (
                ("artwork", 0), ("notify", 34), ("notify", 51), ("notify", 52),
            )):
                check("response or effect dispatch", uc.reg_read(UC_ARM_REG_R0), 1)
            if calls and calls[-1][0] == "notify" and calls[-1][1] in (10, 14, 76):
                state = tuple(word(battle + i) for i in range(0, 16, 4))
                calls.append(("field", uc.reg_read(UC_ARM_REG_R0), tuple(writes), state))

        def observe(uc, pc, size, name):
            args = tuple(uc.reg_read(reg) for reg in (
                UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3
            ))
            if name == "mask":
                calls.append(name)
            elif name == "draw":
                calls.append((name, *args, uc.reg_read(UC_ARM_REG_LR)))
            elif name == "select":
                calls.append((name, *args[:2]))
            elif name in ("action", "scan"):
                calls.append((name, *args[:3]))
            elif name == "speed":
                calls.append((name, args[0]))
            elif name == "artwork":
                if calls and calls[-1][:2] == ("notify", 71):
                    calls.append((name, args[0]))
            elif name == "partial":
                path, dest, offset, length = args
                expected = b"bin2/CARD_Genre.bin\0"
                genre = uc.mem_read(path, len(expected)) == expected
                if response.active and not genre:
                    response.read(*args)
                    return
                if not genre:
                    raise SystemExit("unexpected partial file read during draw")
                check("The World genre offset", offset, 0x5580)
                check("genre size", length, 8)
                data = cards["card_genre.bin"][offset:offset + length]
                check("genre payload", len(data), length)
                uc.mem_write(dest, data)
                calls.append(("genre", offset))
                uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            elif name in ("sound", "notify"):
                calls.append((name, *args))
                if name == "notify" and (
                    args[0] in (4, 5, 6, 10, 14, 34, 38, 51, 52, 71, 76) or (args[0] == 54 and response.active)
                ):
                    writes.clear()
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
            # The first gesture restores the original overlay BSS.
            check_nested_effects(self, calls, files, events)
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
            table = addr["data_ov003_0228ddf8"]
            for i in range(60):
                key = 13 if i < 6 or i in (9, 10) else 14
                check(f"response row {i} key", word(table + 16 * i + 4), key)
            for name, symbol in (
                ("dispatch", "func_ov003_02243f38"),
                ("draw", "func_ov003_0224c28c"),
                ("scan", "func_ov003_0224c820"),
                ("speed", "Card_GetSpellSpeed"),
                ("partial", "File_ReadPart"),
                ("effect", "func_ov003_021d3230"),
                ("artwork", "Card_GetOv3EntryArtworkCid"),
                ("flag", "func_ov003_021d2a40"),
            ):
                pc = addr[symbol]
                hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))
            pc = addr["func_ov003_0219c99c"] + 0x84
            hooks.append(cpu.hook_add(UC_HOOK_CODE, dispatched, begin=pc, end=pc))
            hooks.append(cpu.hook_add(UC_HOOK_MEM_WRITE, field_write, begin=battle, end=battle + 15))
            for player in (0, 1):
                for slot, index in ((3, 19), (3, 20), (5, 20)):
                    # Repeat with player zero already on screen and populated lists at End.
                    cases = ((False, False), (True, False), (False, True), (True, True))
                    for shown, inspect in (cases if index == 20 else cases[:1]):
                        cpu.mem_write(start, initial)
                        owner = addr["data_ov003_022972d4"] + 12
                        check("initial HUD owner", word(owner), 0xFFFFFFFF)
                        if shown:
                            store(owner, 0)
                        self.check_phase_change(
                            panel, calls, output, start, len(initial), player, slot, index, files, events,
                            seed_lists=shown, response=response, inspect=inspect,
                        )
        finally:
            for handle in hooks:
                cpu.hook_del(handle)
            cpu.mem_write(start, initial)

    def touch_phase(self, panel, calls, player, slot, accepted=True):
        cpu, addr, word = self.cpu, self.addresses, self.word
        controls = addr["data_ov003_02296df8"]
        query = addr["data_ov003_0229dd94"]
        calls.clear()
        with panel(cpu, addr, self.call, self.store) as sample:
            x = 2 + 44 * slot
            for px, py, held in ((x, 88, 1), (x + 31, 103, 1), (x + 31, 103, 0)):
                sample(px, py, held)
                self.invoke("func_ov003_0217edd0")
        # The gate checks the local player even when the new turn belongs to the other side.
        expected = ["mask"] * 3 + [("select", controls, slot), ("gate", word(self.player), 13, 0, slot + 13)]
        if accepted:
            expected += [("action", 7, player, slot), ("sound", 74, 0xFFFFFFFF, 0, 1)]
        if calls != expected:
            raise SystemExit(f"phase touch {slot} for player {player}: {calls}")
        check("phase controls after touch", word(controls), int(not accepted))
        check("query after touch", word(query + 0x4C), 0 if accepted else 2)
        check("request after touch", word(query + 0x6C), 13 + slot if accepted else 0)

    def check_phase_change(self, panel, calls, output, start, size, player, slot, index, files, events,
                           *, seed_lists, response, inspect):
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
        table = addr["data_ov003_0228ddf8"]
        # Of 60 rows, eight use key 13 and four key-14 rows bypass the speed test.
        speeds = tuple(("speed", word(table + 16 * i)) for i in (*range(6, 9), *range(15, 60)))

        def scan(side, replay, *, full=False, effect=False, returning=False, prefix=()):
            checks = speeds
            if full or effect:
                # After a draw or command 29 all key-14 rows run, with ten second speed checks.
                repeated = (15, 18, 20, 25, 27, 31, 34, 45, 48, 56)
                checks = tuple(("speed", word(table + 16 * i))
                               for i in (*range(6, 9), *range(11, 60))
                               for _ in range(1 + (i in repeated)))
            mask = 0x2000E if effect else 14
            expected = (("dispatch", side, 0xFFFE, mask, 0x56B), ("scan", side, 0, mask), *checks)
            if not replay:
                expected += (("notify", 54, 3, 1, 4 if returning else 0),)
            return prefix + expected

        def update(stage, step, *, phase=2, queued=0, busy=0, expected=(), limit=200000, result=0):
            calls.clear()
            self.call(addr["func_ov003_0219d470"] | 1, limit=limit)
            label = f"phase {slot}, player {player}, index {index}, stage {stage}/{step}"
            check(f"{label} return", cpu.reg_read(UC_ARM_REG_R0), 0)
            check(f"{label} duel", word(duel + 0x70), result)
            check(f"{label} stage", word(duel + 0x74), stage)
            check(f"{label} step", word(duel + 0x78), step)
            check(f"{label} phase", word(duel + 0x48), phase)
            check(f"{label} queue", word(control + 8), queued)
            check(f"{label} active", word(control + 12), busy)
            for i, (actual, wanted) in enumerate(zip(calls, expected)):
                if actual != wanted:
                    raise SystemExit(f"{label} call {i}: {actual}, expected {wanted}")
            check(f"{label} calls", len(calls), len(expected))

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
        cpu.mem_write(output - 1, b"\xCC" * 28)
        update(3, 3)
        # Rewind before notification 4 enables manual input, or playback waits for a touch.
        pending = bytes(cpu.mem_read(start, size))
        phase_prompt(self, update, player, 2, files, events)
        self.touch_phase(panel, calls, player, slot, accepted=index == 20)
        check("phase before dispatch", word(duel + 0x48), 2)
        if index == 19:
            for _ in range(9):
                update(3, 3)
                check("veto leaves query open", word(query + 0x4C), 2)
                check("veto keeps buttons enabled", word(query + 0x54), 1)
                check("veto leaves request empty", word(query + 0x6C), 0)
            check("veto record count", word(count), 0)
            check("veto cursor", word(cursor), output)
            if cpu.mem_read(output - 1, 16) != b"\xCC" * 16:
                raise SystemExit("veto modified the action log")
            return

        def complete_phase(advance, side, phase):
            check("active phase command", word(active), (side << 15) | (10 + phase))
            check("active phase arguments", word(active + 4), 0)
            check("phase command step", word(control + 16), 1)
            calls.clear()
            advance()
            self.call(addr["func_ov003_021c4028"] | 1, limit=100000)
            if calls != [("notify", 38, 0, 0, phase + 1)]:
                raise SystemExit(f"phase completion notifications: {calls}")
            check("phase command return", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("phase command idle", word(control + 12), 0)
            check("phase after command", word(duel + 0x48), phase)

        language = (4 * player + 2 * (slot == 5) + seed_lists) % 7

        def respond_to_phase(playback, stage, step, phase, side, selector, order, *,
                             full=False, effect=False, prefix=(), lang=language):
            response.check_response(
                calls, partial(update, stage, step, phase=phase),
                partial(scan, full=full, effect=effect, prefix=prefix),
                side, lang, playback, output, selector=selector, order=order, inspect=inspect, effect=effect,
            )

        opcode = (player << 15) | (10 + slot)
        opponent = response_record(player ^ 1, inspect)
        record = bytes((0xCC, 7 | player << 7, slot)) + opponent
        responses = response_record(player, inspect) + opponent
        draw_records = {}
        for replay in (False, True):
            if replay:
                # Rewind the field and the cursor, retaining the actual touch record.
                cpu.mem_write(start, pending)
                store(cursor, output)
                for side in (0, 1):
                    store(addr["data_ov003_0229911c"] + 4 * side, 4)
            expected = (("action", 7, player, slot),) if replay else ()
            update(3, 21 if slot == 3 else 30, expected=expected)
            check("resolved phase query", word(query + 0x4C), 0)
            check("consumed phase request", word(query + 0x6C), slot + 13)
            check("phase selection count", word(count), 1)
            check("phase selection cursor", word(cursor), output + 2)
            waiting = 215 if slot == 3 else 31
            respond = partial(respond_to_phase, replay)
            for _ in range(2):
                update(3, waiting)
                check("before response", word(count), 1)

            respond(3, waiting, 2, player ^ 1, slot, 3)
            update(3, waiting)
            check("phase response count", word(count), 4 if inspect else 2)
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
                complete_phase(advance, player, slot)
            check("phase change record count", word(count), 4 if inspect else 2)
            check("phase change cursor", word(cursor), output - 1 + len(record))
            tail = responses if replay else b"\xCC" * len(responses)
            guard = bytes((7 | player << 7,)) if replay and slot == 3 and not inspect else b"\xCC"
            length = len(record) + len(responses) + 1
            if cpu.mem_read(output - 1, length) != record + tail + guard:
                raise SystemExit(f"phase change corrupted record for player {player}, slot {slot}")
            self.check_phase_responses(update, respond, player, slot)
            if cpu.mem_read(output - 1, length) != record + responses + guard:
                raise SystemExit("phase response order or record bounds")
            with display_transfers(self, files, events, player):
                self.check_after_responses(update, player, slot, seed_lists)
            check("final response count", word(count), 10 if inspect else 4)
            check("final response cursor", word(cursor), output + length - 2)
            if inspect:
                # Direct passes continue from the same Battle query or queued turn change.
                continue
            if slot == 5:
                other = player ^ 1
                turn_language = (4 * player + 2 * seed_lists + replay) % 7
                turn_display(self, update, files, events, player, turn_language)
                check("turn response count", word(count), 4)
                check("turn response cursor", word(cursor), output + 8)
                check("local player after End", word(self.player), player)
                with phase_display(self, files, events, other, 0) as advance:
                    update(1, 1, phase=0, busy=1, expected=(("notify", 5, other, 0, 0),))
                    complete_phase(advance, other, 0)
                self.check_draw_query(update, other, replay, files, events)
                if not replay:
                    self.touch_draw(panel, calls, other)
                    response.check_draw_countdown()
                accepted = bytes(cpu.mem_read(start, size))
                # Each branch starts from the same accepted input. Replay its own recorded actions.
                for case_index, case in enumerate(DRAW_CASES):
                    hand, deck, field = case
                    cpu.mem_write(start, accepted)
                    store(cursor, output + 8)
                    tail = draw_records[case] if replay else b""
                    # The longest case adds four pairs of passes, End and a guard byte.
                    cpu.mem_write(output + 8, tail.ljust(19, b"\xCC"))
                    verify_cards = self.check_draw_transfer(update, other, hand, deck, field)
                    check("draw response count", word(count), 4)
                    check("draw response cursor", word(cursor), output + 8)
                    pairs = 0
                    if deck:
                        draw_response = partial(respond, lang=(case_index + 4 * player + 2 * seed_lists) % 7)
                        pairs = self.check_draw_responses(
                            update, draw_response, other, field, output, count, cursor, files, events, verify_cards
                        )
                        self.choose_end(update, panel, calls, other, 2, replay, files, events)
                    actions = bytes((8 | other << 7, 0, 8 | player << 7, 0)) * pairs
                    if deck:
                        actions += bytes((7 | other << 7, 5))
                    check("final draw count", word(count), 4 + len(actions) // 2)
                    check("final draw cursor", word(cursor), output + 8 + len(actions))
                    if cpu.mem_read(output - 1, 28) != record + responses + actions.ljust(19, b"\xCC"):
                        raise SystemExit(f"draw corrupted the action log for {case}")
                    if not replay:
                        draw_records[case] = bytes(cpu.mem_read(output + 8, len(actions)))
                cpu.mem_write(output + 8, b"\xCC")
            else:
                if not replay:
                    phase_prompt(self, update, player, 3, files, events)
                    self.touch_phase(panel, calls, player, 4)
                update(3, 22, phase=3, expected=(("action", 7, player, 4),) if replay else ())
                check("Main 2 request", word(query + 0x6C), 17)
                check("Main 2 action count", word(count), 5)
                check("Main 2 action cursor", word(cursor), output + 10)
                self.check_main_two(update, respond, player, files, events)
                self.choose_end(update, panel, calls, player, 4, replay, files, events)
                tail = bytes((7 | player << 7, 4, 8 | (player ^ 1) << 7, 0, 7 | player << 7, 5))
                check("battle action count", word(count), 7)
                check("battle cursor", word(cursor), output + 14)
                if cpu.mem_read(output - 1, 16) != record + responses + tail + b"\xCC":
                    raise SystemExit(f"wrong battle actions for player {player}")

    def choose_end(self, update, panel, calls, player, phase, replay, files, events):
        if not replay:
            phase_prompt(self, update, player, phase, files, events)
            self.touch_phase(panel, calls, player, 5)
        update(3, 30, phase=phase, expected=(("action", 7, player, 5),) if replay else ())
        check("End request", self.word(self.addresses["data_ov003_0229dd94"] + 0x6C), 18)

    def check_main_two(self, update, respond, player, files, events):
        """Close Battle, wait for the opposing response and display Main Phase 2."""
        queue = self.addresses["data_ov003_02299b68"]
        update(3, 22, phase=3, queued=1)
        check("close Battle command", self.word(queue), 29 | player << 15)
        check("close Battle arguments", self.word(queue + 4), 0)
        with display_transfers(self, files, events, player):
            self.check_battle_field(player, 14)
            update(3, 22, phase=3, expected=(
                ("notify", 14, 0, 0, 0),
                ("field", 1, ((0, 4, 0),), (0, 0, player, 0xFFFFFFFF)),
                ("notify", 38, 0, 0, 0),
            ))
        check("close Battle query type", self.word(self.addresses["data_ov003_0229dd94"] + 4), 10)
        respond(3, 22, 3, player ^ 1, 24, 3, full=True)
        for _ in range(3):
            update(3, 22, phase=3)
        update(3, 2, phase=3, queued=1)
        check("Main 2 command", self.word(queue), 14 | player << 15)
        check("Main 2 arguments", self.word(queue + 4), 0)
        with phase_display(self, files, events, player, 4) as advance:
            update(3, 2, phase=4, busy=1, expected=(("notify", 5, player, 4, 0),))
            active = self.addresses["data_ov003_02299b60"]
            check("active Main 2 command", self.word(active), 14 | player << 15)
            check("active Main 2 arguments", self.word(active + 4), 0)
            advance()
            update(3, 3, phase=4, expected=(("notify", 38, 0, 0, 5),))

    def check_draw_query(self, update, player, replay, files, events):
        """Follow stage 1 from the end of the banner to the first draw request."""
        query = self.addresses["data_ov003_0229dd94"]
        for step in (2, 4, 7):
            expected = ()
            if step == 7 and replay:
                caller = self.addresses["func_ov003_0224b970"] + 0x4B
                expected = (("draw", player, 13, 0, 12, caller),)
            update(1, step, phase=0, expected=expected)
            check("draw query", self.word(query + 0x4C), int(step == 7 and not replay))
            check("draw input pending", self.word(query + 0x54), 0)
        check("draw player", self.word(query + 0x74), player)
        check("draw selection", self.word(query + 0x50), 0xFFFFFFFF)
        check("automatic draw", self.word(query + 0x58), int(replay))
        if replay:
            # Controller 4 answers immediately without consuming a fifth action.
            check("draw request", self.word(query + 0x6C), 12)
        else:
            draw_prompt(self, update, player, files, events)
            check("draw input ready", self.word(query + 0x54), 1)
            self.call(self.addresses["func_ov003_0224c3b8"] | 1)
            check("draw selection still pending", self.cpu.reg_read(UC_ARM_REG_R0), 0)
            check("draw query remains open", self.word(query + 0x4C), 1)
        self.call(self.addresses["func_ov003_0224c448"] | 1)
        check("phase buttons unavailable", self.cpu.reg_read(UC_ARM_REG_R0), 0)

    def touch_draw(self, panel, calls, player):
        """Give the player who just took the turn local control of the field."""
        cpu, addr, word, store = self.cpu, self.addresses, self.word, self.store
        field = addr["data_ov003_022963f8"]
        controls = addr["data_ov003_02296df8"]
        query = addr["data_ov003_0229dd94"]
        lesson = addr["gGameState"] + 0xB88
        local, index = word(self.player), word(lesson)
        store(self.player, player)
        # Notification 4 already enabled input and selected the deck.
        check("draw controls enabled", word(controls), 1)
        with panel(cpu, addr, self.call, store) as sample:
            def tap(x, y):
                calls.clear()
                for dx, held in ((0, 1), (1, 1), (1, 0)):
                    sample(x + dx, y, held)
                    cpu.reg_write(UC_ARM_REG_R0, field)
                    self.call(addr["func_ov003_0216d624"], limit=100000)
                    if held:
                        check("draw before release", word(query + 0x4C), 1)

            # At lesson stage 3 the field ignores taps below setup index 20.
            store(lesson, 19)
            tap(224, 160)
            check("blocked draw", word(query + 0x4C), 1)
            check("blocked draw calls", len(calls), 0)
            store(lesson, 20)
            tap(32, 32)
            check("opposite deck", word(field + 0x8B8) & 0xFFFF, 0x401A | (player ^ 1))
            check("opposite deck ignored", word(query + 0x4C), 1)
            sound = ("sound", 73, 0xFFFFFFFF, 0, 3)
            if calls != [sound]:
                raise SystemExit(f"opposite deck calls: {calls}")
            tap(224, 160)
            check("local deck", word(field + 0x8B8) & 0xFFFF, 0x401A | player)
            caller = addr["func_ov003_0217a2dc"] + 0xF4
            if calls != [sound, ("gate", player, 13, 0, 12), ("draw", player, 13, 0, 12, caller)]:
                raise SystemExit(f"draw input calls: {calls}")
        store(self.player, local)
        store(lesson, index)
        check("draw controls closed", word(controls), 0)
        check("draw query closed", word(query + 0x4C), 0)
        check("draw accepted", word(query + 0x58), 1)
        check("manual draw request", word(query + 0x6C), 12)

    def check_draw_transfer(self, update, player, hand, deck, field):
        """Run command 0x56 with an empty deck, the last card or two distinct cards."""
        addr, word, store = self.addresses, self.word, self.store
        queue = addr["data_ov003_02299b68"]
        active = addr["data_ov003_02299b60"]
        players = addr["data_ov003_0229ac94"]
        side = players + player * 0xB3C
        other = players + (player ^ 1) * 0xB3C
        opcode = 0x56 | player << 15

        def cards(label, held, remaining):
            for base, expected in ((side, (held, remaining)), (other, ((), ()))):
                for offset, start, entries in zip((0xC, 0x10), (0x124, 0x304), expected):
                    check(f"{label} count {base + offset:#x}", word(base + offset), len(entries))
                    for i in range(3):
                        site = base + start + 4 * i
                        check(f"{label} card {site:#x}", word(site), entries[i] if i < len(entries) else 0)

        cards("initial", (), ())
        if field:
            # Arcana Force XXI - The World in a controlled opposing monster slot.
            slot, value, flags = field
            base = other + slot * 0x14
            store(base + 0x34, 0x1DA5 | (player ^ 1) << 14)
            store(base + 0x3C, 1)
            store(base + 0x40, value)
            store(base + 0x44, flags)
        for offset, start, entries in ((0xC, 0x124, hand), (0x10, 0x304, deck)):
            store(side + offset, len(entries))
            for i, card in enumerate(entries):
                store(side + start + 4 * i, card)
        update(1, 8, phase=0, queued=1)
        check("queued draw", word(queue), opcode)
        check("draw quantity", word(queue + 4), 1)
        cards("queued", hand, deck)
        if not deck:
            update(1, 0, phase=0, result=1)
            check("empty deck command", word(active), opcode)
            check("empty side", word(side + 0x24), 1)
            check("other side", word(other + 0x24), 0)
            update(1, 1, phase=0, result=1, queued=1)
            check("result command", word(queue), 0x10005 | (player ^ 1) << 15)
            check("result arguments", word(queue + 4), 2 << (16 * (player ^ 1)))
            cards("empty", hand, deck)
            return

        update(1, 8, phase=0, busy=1, expected=(("notify", 67, player, 1, 0),))
        check("active draw", word(active), opcode)
        cards("before transfer", hand, deck)
        target = 22 | player | len(hand) << 6
        update(1, 8, phase=0, busy=1, expected=(("notify", 26, 0, 26 | player, target),))
        cards("after transfer", hand + deck[:1], deck[1:])
        return partial(cards, "after response scan", hand + deck[:1], deck[1:])

    def check_draw_responses(self, update, respond, player, field, output, count, cursor, files, events, verify_cards):
        """Follow both paths from the draw to the next Main Phase 1 request."""
        addr, word = self.addresses, self.word
        query = addr["data_ov003_0229dd94"]
        queue = addr["data_ov003_02299b68"]
        other = player ^ 1
        pending = addr["data_ov003_0229a9fc"] + 0x54
        window = addr["data_ov003_0229ab7c"] + 0x18
        check("initial draw effect", word(pending), 0)

        def passes(stage, step, first, *, effect=False):
            phase = stage - 1
            if effect:
                check("initial effect response step", word(addr["data_ov003_0229aafc"] + 0x60), 11)
            for i, side in enumerate((player, other)):
                check("before draw pass", word(count), first + i)
                prefix = ()
                if not i and step == 8:
                    if effect:
                        prefix = (("speed", 0x1DA5),)
                    elif field:
                        prefix = (("genre", 0x5580),)
                respond(stage, step, phase, side, 27 if step == 8 else stage, (12 if effect else 1) + 2 * i,
                        full=step == 8, effect=effect, prefix=prefix)
                check("after draw pass", word(count), first + i + 1)
                check("draw pass cursor", word(cursor), output + 2 * (first + i + 1))
            update(stage, step, phase=phase)
            check("draw response disabled", word(addr["data_ov003_0229abfc"] + 0x60), 0)
            check("draw response pair closed", word(addr["data_ov003_0229ab7c"] + 0x30), 0)

        passes(1, 8, 4)
        verify_cards()
        expected = ()
        triggered = False
        if field:
            slot, value, flags = field
            flag_word = addr["data_ov003_0229ac94"] + other * 0xB3C + slot * 0x14 + 0x44
            check("before field effect", word(flag_word), flags)
            if not flags:
                expected = (("effect", other, slot, 1, 0),)
                triggered = value == 1
        if triggered:
            update(1, 8, phase=0, queued=1, expected=expected + (("flag", other, slot, 27, 1),))
            check("after field effect", word(flag_word), 1 << 27)
            check("draw effect active", word(pending), 1)
            check("draw window held", word(window), 1)
            check("field flag command", word(queue), 0x29 | other << 15 | slot << 16)
            check("field flag arguments", word(queue + 4), 0x1001B)
            resolve_draw_effect(self, update, passes, player, slot, files, events)
            check("resolved field flags", word(flag_word), 1 << 27)
            expected = ()
        update(1, 9, phase=0, expected=expected)
        if field and not triggered:
            check("flags after scan", word(flag_word), flags)
        check("no draw effect", word(pending), 0)
        check("draw window closed", word(window), 0)
        first = 8 if triggered else 6
        passes(1, 9, first)
        for stage, step in ((1, 10), (2, 0)):
            update(stage, step, phase=0)
        update(2, 1, phase=0, queued=1)
        check("standby command", word(queue), 11 | player << 15)
        check("standby arguments", word(queue + 4), 0)
        self.check_next_phase(update, player, 1, files, events, field)
        update(2, 3, phase=1)
        passes(2, 3, first + 2)
        for step in (100, 200, 201):
            update(2, step, phase=1)
        update(3, 0, phase=1)
        update(3, 1, phase=1, queued=1)
        check("main command", word(queue), 12 | player << 15)
        check("main arguments", word(queue + 4), 0)
        self.check_next_phase(update, player, 2, files, events, field)
        check("main phase query", word(query + 0x4C), 2)
        check("main phase player", word(query + 0x74), player)
        check("main phase before notification", word(query + 0x54), 0)
        return 4 if triggered else 3

    def check_next_phase(self, update, player, phase, files, events, field):
        """Complete the banner through the normal duel update."""
        active = self.addresses["data_ov003_02299b60"]
        with phase_display(self, files, events, player, phase) as advance:
            stage = phase + 1
            update(stage, 1, phase=phase, busy=1, expected=(("notify", 5, player, phase, 0),))
            check("active phase command", self.word(active), (player << 15) | (10 + phase))
            check("active phase arguments", self.word(active + 4), 0)
            advance()
            reads = (("genre", 0x5580),) if field else ()
            update(stage, stage, phase=phase, expected=(("notify", 38, 0, 0, stage),) + reads, limit=500000)

    def check_battle_field(self, player, notice):
        # Notification 5 has already set all three words before command 20 runs.
        field = self.addresses["data_ov003_022963f8"]
        for offset, value in enumerate((1, 0, player, 0xFFFFFFFF)):
            site = field + 0x954 + 4 * offset
            check(f"before notification {notice} at {site:#x}", self.word(site), value)

    def check_end_lists(self, update, player, seed_lists):
        """Command 3 marks the counted entries of two lists on each side before Draw."""
        players = self.addresses["data_ov003_0229ac94"]
        expected = {}
        for side in range(2):
            base = players + side * 0xB3C
            for count, start, length in ((0x14, 0x55C, 1 + side), (0x1C, 0x7B4, 2 - side)):
                length = length if seed_lists else 0
                expected[base + count] = length
                # Leave a nonzero guard immediately beyond the count, including empty lists.
                for i in range(length + 1):
                    card = (0x1144, 0x1567, 0x1234)[i] | side << 14
                    if i == 1 and i < length:
                        card |= 0x200000  # The second entry is already marked.
                    site = base + start + 4 * i
                    check("initial list entry", self.word(site), 0)
                    self.store(site, card)
                    expected[site] = card | 0x200000 if i < length else card
                check("initial list count", self.word(base + count), 0)
                self.store(base + count, length)
        update(5, 2, phase=5, queued=1, expected=(
            ("notify", 76, player, 0, 0),
            ("field", 0, (), (0, 0, 0, 0)),
            ("notify", 38, 0, 0, 0),
        ))
        for site, value in expected.items():
            check(f"End list at {site:#x}", self.word(site), value)
            self.store(site, 0)

    def check_phase_responses(self, update, respond, player, slot):
        """The active side gets the first prompt after the phase banner."""
        state = self.addresses["data_ov003_0229abfc"]
        stage, step = (3, 22) if slot == 3 else (4, 2)
        if slot == 5:
            update(stage, step, phase=slot)
        check("initial response order", self.word(state + 0x5C), 0)
        respond(stage, step, slot, player, slot + 1, 1)
        respond(stage, step, slot, player ^ 1, slot + 1, 3)
        update(stage, step, phase=slot)
        check("finished response pair", self.word(state + 0x60), 0)
        check("response pair inactive", self.word(self.addresses["data_ov003_0229ab7c"] + 0x30), 0)

    def check_after_responses(self, update, player, slot, seed_lists):
        """Run the next command with its own icon transfers."""
        addr, word = self.addresses, self.word
        query = addr["data_ov003_0229dd94"]
        queue = addr["data_ov003_02299b68"]
        active = addr["data_ov003_02299b60"]

        def command(number, side, *, running=False):
            base = active if running else queue
            check("follow-up command", word(base), number | (side << 15))
            check("follow-up arguments", word(base + 4), 0)

        if slot == 3:
            update(3, 22, phase=3, queued=1)
            command(20, player)
            self.check_battle_field(player, 10)
            writes = ((8, 4, player), (0, 4, 1), (12, 4, 0xFFFFFFFF))
            update(3, 22, phase=3, expected=(
                ("notify", 10, player, 0, 0),
                ("field", 1, writes, (1, 0, player, 0xFFFFFFFF)),
                ("notify", 38, 0, 0, 0),
            ))
            command(20, player, running=True)
            check("battle query type", word(query + 4), 1)
            check("battle query", word(query + 0x4C), 3)
            check("battle query side", word(query + 0x74), player)
            check("battle query pending", word(query + 0x54), 0)
        else:
            for stage, step in ((4, 20), (4, 21), (5, 0)):
                update(stage, step, phase=5)
            update(5, 1, phase=5, queued=1)
            command(3, player)
            self.check_end_lists(update, player, seed_lists)
            command(3, player, running=True)
            command(4, player)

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
