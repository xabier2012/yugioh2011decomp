"""Exercise overlay 31 from the intro through New Game and Wi-Fi."""

from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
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
    "func_02003264",
    "func_02003468",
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
    "func_02003344",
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


def check_title(cpu, addresses, call, word, store, profile, extra, stylus, selection=3):
    current = addresses["gGameState"]
    stage = addresses["gDuelSetup"] + 0x64
    buttons = addresses["gDuelSetup"] + 0x54
    touch = addresses["gTouch"]
    context = addresses["data_ov031_021caf8c"]
    menu = addresses["data_ov031_021cab4c"]
    route = menu + 0x10
    pending = addresses["gOverlayState"] + 32
    stubs = {addresses[name]: name for name in STUBS}
    cues, probes, releases, resets = [], [], [], []
    labels = []

    def hook(uc, pc, size, user_data):
        name = stubs.get(pc)
        if name is None:
            return
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name == "Heap_Alloc":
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
        call(word(current))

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

    if stylus:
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
    check("backup probes", len(probes), 2)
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
        if labels != expected:
            raise SystemExit(f"title tick {tick}: labels {labels}, expected {expected}")
        check("locked title route", word(route), selection)
        check("confirmation timer", word(context + 0x10), (tick + 1) % 21)
        level = 0 if tick < 20 else tick - 18
        check("title fade counter", word(context + 8), -level & 0xFFFFFFFF)
        check("title fade stage", word(phase), 8 if tick == 34 else 5)
        for register in (0x0400006C, 0x0400106C):
            check("title brightness", word(register) & 0xFFFF, 0x8000 | level if level else 0)
    check("no duplicate title probe", len(probes), 2)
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
