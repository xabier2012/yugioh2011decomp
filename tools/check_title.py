"""Exercise overlay 31 from the intro through New Game and Wi-Fi."""

import struct

import ntbg
from card_text import LANGUAGES
from check_shift import check
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

# Leave the dispatcher, three stages, save predicates, input and fades intact.
STUBS = (
    "func_ov028_0214ca5c",
    "func_ov031_02178f88",
    "Card_InitFiles",
    "Card_LoadAll",
    "Save_Load",
    "Card_SetFiles",
    "Card_FreeAll",
    "func_ov031_021672a4",
    "func_ov031_02179440",
    "func_ov031_02179484",
    "Display_ResetBanksAndScroll",
    "func_ov028_0214c8bc",
    "func_ov028_0214c840",
    "NNS_G3dInit",
    "func_ov031_0216baf8",
    "func_ov031_0215ec6c",
    "func_ov031_0215f3b8",
    "func_ov031_0215f320",
    "Heap_Alloc",
    "func_ov028_0214fcac",
    "GameText_Load",
    "Font_LoadLC08Prefix",
    "Font_SetLanguage",
    "func_ov028_0214c8e4",
    "func_ov031_0217b54c",
    "func_ov031_02168434",
    "func_02034df4",
    "func_ov031_0217c1ac",
    "func_ov031_0217c228",
    "func_02033b5c",
    "func_ov031_0217aa28",
    "func_ov031_0217bfbc",
    "func_ov031_02166fb0",
    "func_ov031_02166f64",
    "func_ov031_02167c8c",
    "func_ov031_02167cb8",
    "func_ov031_0217b840",
    "func_ov031_0217b7f0",
    "func_ov031_0217b570",
    "func_ov031_0217b5f0",
    "Save_ProbeBackup",
    "Save_Reset",
    "func_ov028_0214fb30",
    "func_ov028_0214fa80",
    "func_02034b80",
    "func_ov031_0215f398",
    "Display_FreeBuffer",
    "func_ov031_02179288",
    "func_ov031_0216bb04",
    "GameText_Free",
    "Font_Reset",
)


def check_labels(cpu, addresses, call, word, store):
    """Run the title sprite setup separately from scene construction."""
    context = addresses["data_ov031_021caf8c"]
    stubs = {
        addresses[name]
        for name in (
            "func_ov031_021672c8",
            "func_ov031_021672d8",
            "func_ov031_02167644",
            "func_02040fa8",
            "func_ov031_02166fb0",
        )
    }
    names = ("newgame", "newgame_ex", "continue", "wifi")

    def hook(uc, pc, size, user_data):
        if pc not in stubs:
            return
        if pc == addresses["func_ov031_02167644"]:
            slot = word(uc.reg_read(UC_ARM_REG_SP) + 0x1C)
            if slot < len(names):
                check(
                    "title sprite",
                    uc.reg_read(UC_ARM_REG_R2),
                    context + 0x30 + 0x64 * slot,
                )
                ptr = uc.reg_read(UC_ARM_REG_R1)
                labels.append((slot, bytes(uc.mem_read(ptr, 64)).split(b"\0", 1)[0]))
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    handle = cpu.hook_add(UC_HOOK_CODE, hook)
    for language, suffix in enumerate(("j", "EN", "GE", "FR", "IT", "SP", "KR")):
        labels = []
        store(addresses["gSaveProfile"] + 0x2438, language << 8)
        cpu.reg_write(UC_ARM_REG_R0, context)
        call(addresses["func_ov031_0217a4e0"])
        expected = [
            (i, f"/data/title_{name}_{suffix}".encode()) for i, name in enumerate(names)
        ]
        if sorted(labels) != expected:
            raise SystemExit(f"title labels {labels}, expected {expected}")
    cpu.hook_del(handle)


def check_pulse(cpu, base, colors, step, period, strength):
    """Compare the two halves of the title's RGB555 interpolation."""
    weight = min(step % period, period - step % period)
    for index, color in colors:
        expected = 0
        for shift in (0, 5, 10):
            start = (color >> shift) & 31
            delta = (31 - start) // strength
            expected |= (start + delta * weight // (period // 2)) << shift
        actual, = struct.unpack("<H", cpu.mem_read(base + index * 2, 2))
        check("title palette pulse", actual, expected)


class TitleWarning:
    """Supply the loaded GAME files and the Common frame for a synthetic profile."""

    STUBS = (
        "File_Load", "File_Free", "Display_LoadPalette", "Display_LoadBackground",
        "TextPage_BuildPalette", "TextPage_Init", "TextPage_DrawOutlined", "TextPage_FillTilemap",
        "func_ov031_0217b734", "func_ov031_0217b640", "Save_InvalidateBackup", "Save_InitProfile",
    )
    PANEL = 0x02310000
    INDEX = 0x02320000
    TEXT = 0x02330000

    def __init__(self, language, graphics, messages):
        self.language = language
        suffix = LANGUAGES[language]
        self.index = messages[f"game_indx_{suffix}.bin"]
        self.text = messages[f"game_text_{suffix}.bin"]
        self.panel = ntbg.decode(graphics["/common/mojiwaku.lz5bg"])
        self.blocks = ntbg.blocks(self.panel)
        if len(self.index) > self.TEXT - self.INDEX or len(self.text) > 0x80000 or len(self.panel) > 0x10000:
            raise SystemExit("title warning resources exceed test workspace")
        self.rows = []
        self.events = []
        self.allocations = []
        self.writes = []
        self.expected_writes = []

    def hook(self, cpu, name, arg, addr, word, store):
        r1, r2, r3 = (cpu.reg_read(reg) for reg in (UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
        if name == "GameText_Load":
            check("warning language", arg, self.language)
            cpu.mem_write(self.INDEX, self.index)
            cpu.mem_write(self.TEXT, self.text)
            files = addr["data_ov031_021cacc4"]
            store(files + 0x1C, self.INDEX)
            store(files + 0x20, self.TEXT)
        elif name == "File_Load":
            path = bytes(cpu.mem_read(arg, 32)).split(b"\0", 1)[0]
            if (path, r1, r2) != (b"/common/MojiWaku.LZ5bg", 4, 0):
                raise SystemExit(f"unexpected title panel load {path}, {r1}, {r2}")
            self.events.append("load")
            cpu.mem_write(self.PANEL, self.panel)
            return self.PANEL
        elif name in ("Display_LoadPalette", "Display_LoadBackground"):
            tag = b"PALT" if name == "Display_LoadPalette" else b"BGDT"
            check("warning panel", word(arg), self.PANEL)
            check("warning block", r1, self.PANEL + self.blocks[tag][0] - ntbg.BLOCK.size)
            self.rows.append((tag, word(arg + 0x18), word(arg + 0x24)))
        elif name == "File_Free":
            check("release warning panel", arg, self.PANEL)
            self.events.append("free")
        elif name == "TextPage_DrawOutlined":
            sp = cpu.reg_read(UC_ARM_REG_SP)
            check("warning font", arg, addr["gTextPage"])
            check("warning text mode", r3, 1)
            check("warning text argument 5", word(sp), 2)
            check("warning text argument 6", word(sp + 4), 12)
            # BG0 can retain a different character base after the intro.
            base = 0x06200000 + ((word(0x04001008) >> 2) & 15) * 0x4000
            self.events.append(("text", r1, r2 - base))
        elif name in ("Save_Reset", "Save_InvalidateBackup", "Save_InitProfile"):
            self.events.append(name)
            return int(name == "Save_Reset")
        return 0

    def text_event(self, cpu, message):
        offset, end = struct.unpack_from("<II", self.index, message * 4)
        if not offset < end <= len(self.text):
            raise SystemExit(f"invalid GAME span for title message {message}")
        if cpu.mem_read(self.TEXT + offset, end - offset) != self.text[offset:end]:
            raise SystemExit(f"changed GAME bytes for title message {message}")
        return "text", self.TEXT + offset, 0x3040 if message == 45 else 0x40

    def panel_events(self, cpu, message):
        return ["load", "free", self.text_event(cpu, message)]

    def check_rows(self, height):
        expected = []
        for i in range(height + 2):
            source = 0 if i == 0 else 2 if i == height + 1 else 1
            # Source rectangle (0, row, 32, row + 1), destination (0, 6 + i).
            rect = ((source + 1) << 24) | (32 << 16) | (source << 8)
            for tag in (b"PALT", b"BGDT"):
                expected.append((tag, (6 + i) << 7, rect))
        if self.rows != expected:
            raise SystemExit(f"unexpected title panel rows {self.rows}")
        self.rows.clear()

    def exercise(self, cpu, frame, word, store, context, route, touch, phase, extra, stylus, probes, cues,
                 addresses, call):
        """Cancel, reopen and observe START with every save operation intercepted."""
        if stylus:
            store(touch, 128)
            store(touch + 4, 32 if extra else 48)
            store(touch + 0x24, 1)
            frame()
            check("press before warning", word(context), 0)
            check("touch selects New Game", word(route), 0)
            store(touch + 0x24, 0)
            store(touch + 0x30, 1)
            frame()
            store(touch + 0x30, 0)
        else:
            for index in ([1, 0] if extra else [0]):
                frame(0x40)
                check("up to New Game", word(route), index)
            frame(3)
            check("B vetoes A", word(context), 0)
            if self.events:
                raise SystemExit(f"premature warning events {self.events}")
            frame(1)

        def state(opened, timer=0, confirmed=0):
            check("warning phase", word(phase), 5)
            check("warning route", word(route), 0)
            check("warning open", word(context), opened)
            check("warning confirmation", word(context + 12), confirmed)
            check("warning timer", word(context + 0x2C), timer)
            check("warning layers", word(0x04001000) & 0x1F00, 0xB00 if opened else 0x800)

        expected = self.panel_events(cpu, 802)
        state(1)
        check("warning kind", word(context + 4), 1)
        self.check_rows(12)
        for keys in (0, 1, 0x80):
            frame(keys)
            state(1)
        frame(2)
        state(0)
        check("cancelled warning kind", word(context + 4), 0)
        if self.events != expected or probes != [2] or cues[-2:] != [0x55, 0x4B]:
            raise SystemExit(f"cancelled warning {self.events}, probes {probes}, sounds {cues}")

        frame(1)
        state(1)
        self.check_rows(12)
        # START takes precedence over B. The dispatcher increments the initial 1 immediately.
        frame(8 | (2 if extra else 0))
        state(1, 2)
        self.check_rows(4)
        expected = expected * 2 + self.panel_events(cpu, 45) + ["Save_Reset", "Save_InvalidateBackup"]
        if self.events != expected:
            raise SystemExit(f"warning START events {self.events}")
        counter = addresses["data_ov031_021cab4c"] + 0x28
        check("initial warning pulse", word(counter), 0)
        for timer in range(3, 181):
            callback = word(addresses["gGameState"] + 4)
            check("warning VBlank", callback, addresses["func_ov031_02178ff8"])
            call(callback)
            check("warning pulse count", word(counter), timer - 2)
            check_pulse(cpu, 0x05000424, [(0, 0x28C0)], timer - 2, 64, 2)
            frame(2 if timer in (3, 180) else 0)
            state(1, timer)
        if self.events != expected:
            raise SystemExit(f"early warning completion {self.events}")
        frame(2)
        state(0, confirmed=1)
        check("cleared warning VBlank", word(addresses["gGameState"] + 4), 0)
        expected += ["Save_InitProfile", "Save_Reset"]
        if self.events != expected or probes != [2] or cues[-2:] != [0x55, 0x4A]:
            raise SystemExit(f"warning completion {self.events}, probes {probes}, sounds {cues}")


def check_title(cpu, addresses, call, word, store, profile, extra, stylus, selection=3, *, warning=None):
    current = addresses["gGameState"]
    stage = addresses["gDuelSetup"] + 0x64
    buttons = addresses["gDuelSetup"] + 0x54
    touch = addresses["gTouch"]
    context = addresses["data_ov031_021caf8c"]
    menu = addresses["data_ov031_021cab4c"]
    route = menu + 0x10
    pending = addresses["gOverlayState"] + 32
    stubs = {addresses[name]: name for name in STUBS}
    if warning:
        del stubs[addresses["Card_InitFiles"]]
        stubs.update({addresses[name]: name for name in warning.STUBS})
        save = addresses["gSaveProfile"]
        cpu.mem_write(save, b"\xA5" * 0x3338)
        if selection == 1 and stylus:
            cpu.mem_write(save + 0x32E5, b"\xAD")
        store(save + 0x2438, warning.language << 8)
    cues, probes, releases, resets = [], [], [], []
    labels = []

    def hook(uc, pc, size, user_data):
        name = stubs.get(pc)
        if name is None:
            return
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if warning and name == "Heap_Alloc" and warning.allocations:
            size, result = warning.allocations.pop(0)
            check("warning allocation", arg, size)
            check("warning alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("warning group", uc.reg_read(UC_ARM_REG_R2), 0)
        elif warning and (name in warning.STUBS or name in ("GameText_Load", "Save_Reset")):
            result = warning.hook(uc, name, arg, addresses, word, store)
        elif name == "Heap_Alloc":
            check("title allocation", arg, 0x1A4)
            result = 0x02300000
        elif name == "func_ov028_0214c8e4":
            check("title state allocation", arg, 16)
            result = 0x02301000
        elif name == "func_02034b80":
            cues.append(arg)
        elif name == "func_ov031_02166fb0":
            labels.append((uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)))
        elif name == "Save_ProbeBackup":
            probes.append(word(route))
        elif name == "Save_Reset":
            resets.append(word(route))
            result = 1
        elif name == "Display_FreeBuffer":
            releases.append(arg)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def frame(keys=0):
        check("premature title request", word(pending), 0)
        labels.clear()
        store(buttons, keys)
        call(word(current), limit=150000 if warning else 20000)

    # Save_Load is stubbed. The real flag reader checks story bit 0x2C0F.
    store(addresses["gSaveLoadState"], profile)
    cpu.mem_write(addresses["gStorySave"] + 0x163, bytes([extra << 7]))
    handle = cpu.hook_add(UC_HOOK_CODE, hook)
    frame()
    phase = word(menu + 0x1C) + 8
    check("title update", word(stage), 1)
    check("intro", word(phase), 2)
    check("title profile", word(context + 0x14), profile)
    check("extra menu item", word(context + 0x18), profile and extra)
    initial = 2 if profile else 0
    check("initial menu selection", word(route), initial)

    frame(8)  # Start
    for _ in range(14):
        frame()
    check("intro skipped", word(phase), 3)
    frame()
    check("title fade in", word(phase), 4)
    for _ in range(16):
        frame()
    check("title ready", word(phase), 5)
    check("initial backup probes", len(probes), 1)

    visible = [0]
    if profile:
        if extra:
            visible.append(1)
        visible.append(2)
    visible.append(3)

    if warning:
        def watch(uc, access, address, size, value, user_data):
            warning.writes.append((address - save, size, value, len(probes)))

        before = cpu.mem_read(save, 0x3338)
        guard = cpu.hook_add(UC_HOOK_MEM_WRITE, watch, begin=save, end=save + len(before) - 1)
        warning.exercise(cpu, frame, word, store, context, route, touch, phase, extra, stylus, probes, cues,
                         addresses, call)
        if warning.writes != warning.expected_writes:
            raise SystemExit(f"unexpected profile writes {warning.writes}")
        for offset, size, value, _ in warning.expected_writes:
            before[offset:offset + size] = value.to_bytes(size, "little")
        if cpu.mem_read(save, len(before)) != before:
            raise SystemExit("title warning changed the synthetic save profile")
        cpu.hook_del(guard)
        if selection != 1:
            cpu.hook_del(handle)
            return
    elif stylus:
        if selection == 0:
            # Release tests the last contact, so move outside while still touching.
            for edge, outside in (
                ((48, 64), (47, 64)), ((208, 64), (209, 64)),
                ((128, 48), (128, 47)), ((128, 80), (128, 81)),
            ):
                store(touch + 0x24, 1)
                for (x, y), hit in ((edge, 0), (outside, 0xFFFFFFFF)):
                    store(touch, x)
                    store(touch + 4, y)
                    frame()
                    check("New Game last contact", word(context + 0x1C), hit)
                store(touch + 0x24, 0)
                store(touch + 0x30, 1)
                frame()
                store(touch + 0x30, 0)
                check("cancelled selection", word(context + 12), 0)
                check("cancelled timer", word(context + 16), 0)
                check("cancelled route", word(route), 0)
                check("cancelled backup probe", len(probes), 1)
                check("cancelled reset", len(resets), 0)
        for x in (47, 48):
            store(touch, x)
            store(touch + 4, 64 if selection == 0 else 128)
            store(touch + 0x24, 1)
            frame()
            check("press alone", word(context + 12), 0)
            store(touch + 0x24, 0)
            store(touch + 0x30, 1)
            frame()
            store(touch + 0x30, 0)
            check("touch confirmation", word(context + 12), int(x == 48))
    else:
        for index in reversed(visible[:-2]):
            frame(0x40)
            check("up", word(route), index)
        frame(0x40)
        check("top boundary", word(route), 0)
        if selection == 3:
            for index in visible[1:]:
                frame(0x80)
                check("down", word(route), index)
            frame(0x80)
            check("bottom boundary", word(route), 3)
        frame(1)  # A
    check("selected route", word(route), selection)
    check("confirmed", word(context + 12), 1)
    expected_probes = 5 if selection == 1 else 2
    check("backup probes", len(probes), expected_probes)
    if resets != ([0] if selection == 0 else []):
        raise SystemExit(f"unexpected save resets on title routes {resets}")
    if not cues or cues[-1] != (0x55 if selection == 0 else 0x4A):
        raise SystemExit(f"missing title confirmation sound in {cues}")
    # Input precedes label submission. The fade increments the timer after drawing.
    for tick in range(35):
        if tick:
            frame(0x81 if tick == 1 else 0)  # Confirmation locks out further input.
        before = tick % 21
        expected = [
            (context + 0x30 + 0x64 * slot, int(slot != selection))
            for slot in visible if slot != selection or before % 4 == 0
        ]
        if selection == 1 and not tick:
            expected = []  # The EX prompt still owns the screen on the Yes frame.
        if labels != expected:
            raise SystemExit(f"title tick {tick}: labels {labels}, expected {expected}")
        check("locked title route", word(route), selection)
        check("confirmation timer", word(context + 0x10), (tick + 1) % 21)
        level = 0 if tick < 20 else tick - 18
        check("title fade counter", word(context + 8), -level & 0xFFFFFFFF)
        check("title fade stage", word(phase), 8 if tick == 34 else 5)
        for register in (0x0400006C, 0x0400106C):
            check("title brightness", word(register) & 0xFFFF, 0x8000 | level if level else 0)
    check("no duplicate title probe", len(probes), expected_probes)
    frame()
    check("title cleanup", word(stage), 2)
    frame()
    check("title exit", word(stage), 3)
    if releases != [1, 2]:
        raise SystemExit(f"title buffer releases {releases}")
    cpu.hook_del(handle)


def check_overlay18(cpu, addresses, call, word, store, flag):
    """Run the dispatcher installed after New Game with controlled stage results."""
    stages = ("func_ov018_0214d8b0", "func_ov018_0214d8c0", "func_ov018_0214d950")
    init, update = "func_ov018_0214cd94", "func_ov018_0214cf14"
    cue = "func_02033b5c"
    sprites = ("Display_FlushSprites", "Display_ClearSprites")
    stubs = {addresses[name]: name for name in (*stages, init, update, cue, *sprites)}
    state = addresses["data_ov018_0215e68c"]
    work = addresses["data_ov018_0215e740"]
    pointer = addresses["data_ov018_0215e680"]
    entry = word(addresses["gGameState"])
    events = []

    def hook(uc, pc, size, user_data):
        name = stubs.get(pc)
        if name is None:
            return
        args = ()
        if name == init:
            args = (uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1))
        elif name == cue or name in sprites:
            args = (uc.reg_read(UC_ARM_REG_R0),)
        events.append((name, *args))
        uc.reg_write(UC_ARM_REG_R0, result if name in stages else 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    handle = cpu.hook_add(UC_HOOK_CODE, hook)
    check("overlay 18 initial work pointer", word(pointer), 0)
    check("overlay 18 initial stage", word(state), 0)
    store(state + 8, flag)
    for i, stage in enumerate(stages):
        store(state + 4, 123)
        for result in (0, 2):
            expected = [(init, work, 13)] if i == 0 and not result else []
            expected.append((stage,))
            if i == 1 and result and not flag:
                expected.append((cue, 0x08F00000))
            if i < 2 or not result:
                expected.append((update,))
                expected.extend((op, screen) for op in sprites for screen in (1, 2))
            call(entry)
            if events != expected:
                raise SystemExit(f"overlay 18 events {events}, expected {expected}")
            events.clear()
            check("overlay 18 return", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("overlay 18 work pointer", word(pointer), work)
            check("overlay 18 stage", word(state), i + bool(result))
            check("overlay 18 substage", word(state + 4), 0 if result else 123)
    call(entry)
    check("overlay 18 terminator", cpu.reg_read(UC_ARM_REG_R0), 1)
    check("overlay 18 trailing calls", len(events), 0)
    cpu.hook_del(handle)
