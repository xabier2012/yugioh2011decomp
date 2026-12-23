#!/usr/bin/env python3
"""Exercise the startup dispatchers and their overlay transitions in Unicorn."""

import argparse
import re
import struct
from pathlib import Path

import check_lesson_oam as oam
import lz
import name_filter
import ntbg
import pac
from check_byte_readers import check_byte_readers
from check_card_pictures import check_card_pictures
from check_card_preview import check_card_preview
from check_country import check_country
from check_deck_limits import check_deck_limits
from check_display_targets import check_display_targets
from check_duel_loader import check_duel_loader
from check_duelist_colors import check_duelist_colors
from check_field_lists import check_field_lists
from check_heaps import check_heaps
from check_lesson import check_duel_start, check_lesson_frames, tutorial_panel
from check_lesson_phase import PhaseButtons
from check_link_duel import check_link_duel
from check_overlay18 import check_menu_destination, check_overlay18_menu
from check_portrait import check_portrait
from check_save_variables import check_save_variables
from check_shift import check, overlays
from check_title import TitleWarning, check_labels, check_overlay18, check_title
from check_title_ex import RESET as ON_EXIT_ONE
from check_title_ex import ExWarning
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_CPSR,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_SP,
)

RETURN = 0x023F8000
STAGES = ("Startup_InitDisplays", "Startup_ShowLogos", "Startup_UpdateLogos")
STAGES_13 = (
    "func_ov013_0214cadc",
    "func_ov013_0214df08",
    "func_ov013_02152a70",
    "func_ov013_0214eb28",
    "func_ov001_021469dc",
    "func_ov013_0214cc30",
    "func_ov013_0214cd20",
    "func_ov013_0214ce60",
)
GRAPHICS_BLOCKS = {"Display_LoadPalette": b"PALT", "Display_LoadBackground": b"BGDT"}
GRAPHICS_STUBS = ("File_Load", *GRAPHICS_BLOCKS, "File_Free")
LOGO_STUBS = (
    "Startup_LoadLogoPair",
    "Display_EnablePlanes",
    "GX_DispOn",
    "Display_SelectBrightnessPlanes",
    "Display_SetPlaneBrightness",
    "Display_IsFadeIdle",
    "Display_StartFade",
    "Display_ApplyEffects",
    "Display_FlushSprites",
    "Display_ClearSprites",
    "Touch_WasReleased",
    "func_02011b84",
    "Card_InitFiles",
    "Card_LoadAll",
    "Save_Load",
    "Card_SetFiles",
    "Card_FreeAll",
    "Save_HasProfile",
)
STAGES_31 = ("func_ov031_02179db4", "func_ov031_0217cb64", "func_ov031_0217cf40")
BEFORE_UPDATE = "func_ov028_0214ca5c"
AFTER_UPDATE = "func_ov031_02178f88"
STUBS_31 = (*STAGES_31, BEFORE_UPDATE, AFTER_UPDATE, ON_EXIT_ONE)
WORK_BUFFER = 0x02300000
UTILITY_FRAME = "func_ov006_021b2224"
STUBS_6 = (
    "Display_ResetBanksAndScroll",
    "GX_SetBankForSubBG",
    "GX_SetBankForSubOBJ",
    "func_02084380",
    "GX_SetBankForSubOBJExtPltt",
    "func_0208c7b4",
    "Sound_Shutdown",
    "func_02054cec",
    "Heap_Alloc",
    "Sound_Init",
    "OS_WaitVBlankIntr",
    "func_ov006_021b194c",
    "func_ov006_021b19f0",
    "func_ov006_021bbd00",
    "func_ov006_021c026c",
    UTILITY_FRAME,
    "func_ov006_021c0e4c",
    "func_ov006_021c06d8",
    "func_ov006_021c0d5c",
    "func_ov006_021b1c1c",
)
STUBS = (
    "Heap_Free",
    "Overlay_ConfigureHeap",
    "func_02036d28",
    "FS_UnloadOverlay",
    "FS_SetDefaultDMA",
    "DC_StoreAll",
    "Heap_FreeTransitionGroups",
)


def check_flash_files(cpu, addresses):
    """Run the overlay 0 file callbacks with the game's string routines."""
    events = []
    path = WORK_BUFFER + 0x100

    def hook(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name == "Heap_Free":
            events.append((name, arg))
        else:
            text = bytes(uc.mem_read(arg, 64)).split(b"\0", 1)[0]
            events.append((name, text))
            if name == "RomFile_Exists":
                result = int(exists)
            else:
                check("Flash alignment", uc.reg_read(UC_ARM_REG_R1), 0xFFFFFFFC)
                check("Flash group", uc.reg_read(UC_ARM_REG_R2), 0)
                result = WORK_BUFFER
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("Heap_Free", "File_Load", "RomFile_Exists"):
        addr = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=addr, end=addr)

    def call(name, arg):
        cpu.reg_write(UC_ARM_REG_R0, arg)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name], RETURN, count=10000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    for exists, source, expected in (
        (True, b"/Flash/title.ntf", b"/Flash/title.ntf"),
        (False, b"/Flash/title.ntf", b"/Flash/title.LZntf"),
        (False, b"a.b.ntf", b"a.LZb.ntf"),
        (False, b".ntf", b".ntf"),
        (False, b"x" * 57 + b".ntf", b"x" * 57 + b".LZntf"),
    ):
        events.clear()
        cpu.mem_write(path, source + b"\0")
        data = call("Flash_LoadFile", path)
        check("Flash result", data, WORK_BUFFER)
        call("Flash_FreeFile", data)
        if events != [
            ("RomFile_Exists", source),
            ("File_Load", expected),
            ("Heap_Free", data),
        ]:
            raise SystemExit(f"Flash path {source!r}: {events}")


def check_effects(cpu, addresses, word):
    """Check both window slots and the shared fade independently of startup."""
    state = addresses["gDisplayEffects"]
    engines = (0x04000000, 0x04001000)

    def call(name, *args):
        regs = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
        for reg, value in zip(regs, args):
            cpu.reg_write(reg, value)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name], RETURN, count=10000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    cpu.mem_write(state, b"\xa5" * 0x60)
    for base in engines:
        cpu.mem_write(base, b"\xff" * 4)
    call("Display_ResetEffects")
    if cpu.mem_read(state, 0x60) != bytes(0x5C) + b"\xa5" * 4:
        raise SystemExit("display reset crossed its state boundary")
    cpu.mem_write(state + 0x5C, bytes(4))
    for engine, base in enumerate(engines):
        check("window reset", word(base), 0xFFFF1FFF)
        call("Display_SetWindowMask", engine, 5)
        check("window mask", word(base), 0xFFFFBFFF)
        for slot in (0, 1):
            rect = state + 0x2C * engine + 0x10 + 12 * slot
            cpu.mem_write(rect, struct.pack("<4h", -2, 0x108, 200, 150))
            cpu.mem_write(base + 0x40, b"\xff" * 12)
            call("Display_WriteWindow", engine, slot, 5, 10)
            # Only the low byte of each coordinate reaches the selected window.
            check("horizontal", word(base + 0x40), (0xFFFFFEC8, 0xFEC8FFFF)[slot])
            check("vertical", word(base + 0x44), (0xFFFF0896, 0x0896FFFF)[slot])
            check("inside/outside", word(base + 0x48), (0xFFEAFFE5, 0xFFEAE5FF)[slot])
        for mode in range(4):
            value = 0x3F3F | mode << 6
            cpu.mem_write(base + 0x50, struct.pack("<H", value))
            call("Display_ClearBrightnessMode", engine)
            check(
                "blend control",
                word(base + 0x50) & 0xFFFF,
                value if mode < 2 else 0x3F3F,
            )

    for engine, base in enumerate(engines):
        for level in (-16, -1, 0, 1, 16):
            call("Display_ResetEffects")
            cpu.mem_write(base + 0x50, b"\xa5" * 8)
            call("Display_SelectBrightnessPlanes", engine, 5)
            call("Display_SetPlaneBrightness", engine, level)
            call("Display_ApplyEffects")
            control = 5 | (0xC0 if level < 0 else 0x80)
            check("plane brightness mode", word(base + 0x50), 0xA5A50000 | control)
            check("plane brightness level", word(base + 0x54), 0xA5A50000 | abs(level))

    for mode in (0, 1):
        call("Display_ResetEffects")
        check("idle", call("Display_IsFadeIdle"), 1)
        call("Display_StartFade", mode, 16)
        for frame in range(16):
            if frame:
                call("Display_ApplyEffects")
            remaining = max(255 - (frame + 1) * 16, 0)
            check("fade remaining", word(state + 0x58) & 0xFF, remaining)
            check("fade complete", call("Display_IsFadeIdle"), int(not remaining))
            level = frame if mode else -frame
            for engine in range(2):
                value = word(state + engine * 0x2C + 8)
                check("all planes", value & 0x3FF, 0x23F)
                check("signed brightness", (value >> 10) & 63, level & 63)


def check_sprite_buffers(cpu, addresses, allocated):
    """Fill both engines, including all 32 affine matrices and sprite buckets."""
    def call(name, *args):
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1), args):
            cpu.reg_write(reg, value)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=20000)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    flushes = []

    def flush(uc, pc, size, data):
        flushes.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    address = addresses["DC_FlushRange"]
    hook = cpu.hook_add(UC_HOOK_CODE, flush, begin=address, end=address)
    cpu.mem_write(addresses["gGxDmaChannel"], b"\xff" * 4)  # GX CPU copy path.
    for display in (0, 3):
        check("invalid selector", call("Display_GetBuffer", display), 0)
    allocated.clear()
    call("Display_AllocBuffers", 0)
    check("empty display mask", len(allocated), 0)
    call("Display_AllocBuffers", 3)
    check("combined display mask", len(allocated), 2)
    hidden = struct.pack("<I", 192) * 256
    matrix = WORK_BUFFER + 0x2000
    expected = bytearray(hidden * 2)
    for display, base in enumerate(allocated, 1):
        check("display selector", call("Display_GetBuffer", display), base)
        start = (display - 1) * 0x400
        for slot in range(32):
            dest = call("Display_GetAffineSlot", display, slot)
            check("affine slot", dest, base + 32 * slot)
            values = (4096 + slot * 16, -slot * 16, display * 256, -4096)
            cpu.mem_write(matrix, struct.pack("<4i", *values))
            call("Display_SetAffineMatrix", dest, matrix)
            for i, value in enumerate(values):
                struct.pack_into("<h", expected, start + slot * 32 + 8 * i + 6, value >> 4)

        entries = []
        for i in range(128):
            bucket = (7 * i + display) % 32
            record = call("Display_AllocSprite", display, bucket)
            check("sprite record", record, base + 0x400 + 12 * i)
            attrs = struct.pack("<3H", i, 0x100 + bucket, 0x200 + display)
            cpu.mem_write(record, attrs + b"\xaa\xaa")
            entries.append((bucket, -i, attrs))
        before = cpu.mem_read(base, 0xA4C)
        check("full sprite queue", call("Display_AllocSprite", display, 0), 0)
        if cpu.mem_read(base, 0xA4C) != before:
            raise SystemExit("rejected sprite changed the queue")
        for i, (_, _, attrs) in enumerate(sorted(entries)):
            dest = start + i * 8
            expected[dest:dest + 6] = attrs
        call("Display_FlushSprites", display)
        if cpu.mem_read(0x07000000, 0x800) != expected:
            raise SystemExit(f"display {display} sprite order or affine matrix differs")
        call("Display_ClearSprites", display)
        if cpu.mem_read(base, 0x400) != hidden or cpu.mem_read(base + 0xA00, 66) != bytes(2) + b"\xff" * 64:
            raise SystemExit(f"display {display} sprite reset differs")
    if flushes != [(base, 0x400) for base in allocated]:
        raise SystemExit(f"unexpected OAM cache flushes {flushes}")
    cpu.hook_del(hook)


def check_displays(root, table, addresses):
    """Run stage 0 with memory-backed display registers and a two-buffer heap."""
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_map(0x06800000, 0xA4000)
    cpu.mem_map(0x07000000, 0x1000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    for module in ("ov000", "ov002"):
        cpu.mem_write(
            table[module][1], (root / f"build/arm9_{module}.bin").read_bytes()
        )

    # Emulate the shared cartridge metadata, leaving both ID checks intact.
    cpu.mem_map(0x02FFF000, 0x1000)

    def hook(uc, pc, size, user_data):
        if pc == addresses["Heap_Alloc"]:
            check("sprite buffer size", uc.reg_read(UC_ARM_REG_R0), 0xA4C)
            check("sprite alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("sprite group", uc.reg_read(UC_ARM_REG_R2), 1)
            result = WORK_BUFFER + len(allocated) * 0x1000
            allocated.append(result)
            uc.mem_write(result, b"\xa5" * 0xA4C)
        else:
            result = present
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("Heap_Alloc", "func_02091f6c"):
        address = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, hook, begin=address, end=address)

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    brightness = addresses["data_020b908c"] + 0xA4
    check("brightness alias", addresses["data_020b910c"] + 0x24, brightness)
    logos = addresses["gStartupLogos"]
    # Region, presence, module ID, three extra IDs, flags, first pair.
    cases = (
        (0, 0, 0x1801, 0, 0, 0),
        (0, 1, 0x1801, 0, 0, 1),
        (0, 1, 0x1801, 0, 1, 0),
        (0, 1, 0x1701, 0, 0, 0),
        (0, 1, 0x1701, 0x180000, 0, 1),
        (0, 1, 0x9701, 0x180000, 0, 0),
        (0, 1, 0, 0x18, 0, 0),
        (0, 1, 0xFFFF, 0x18, 0, 0),
        (1, 1, 0x1801, 0, 0, 0),
        (2, 1, 0x1801, 0, 0, 0),
        (3, 1, 0x1801, 0, 0, 0),
    )
    for region, present, module_id, extra_ids, flags, pair in cases:
        allocated = []
        cpu.mem_write(
            0x02FFFC30, struct.pack("<HI", module_id, extra_ids | flags << 24)
        )
        cpu.mem_write(addresses["gGameState"] + 0x30, struct.pack("<I", region))
        cpu.mem_write(logos, b"\xa5" * 16)
        cpu.mem_write(brightness, b"\xff" * 4)
        cpu.mem_write(0x04000304, b"\xff\xff")
        cpu.mem_write(0x04000060, b"\xff\xff")
        cpu.mem_write(0x06800000, b"\xa5" * 0xA4000)
        cpu.mem_write(0x05000000, b"\xa5" * 0x1000)
        cpu.mem_write(0x07000000, b"\xa5" * 0x1000)
        for base in (0x04000000, 0x04001000):
            cpu.mem_write(base, b"\xff" * 4)
            cpu.mem_write(base + 0x6C, b"\xff\xff")
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses["Startup_InitDisplays"], RETURN, count=300000)
        check("display init return", cpu.reg_read(UC_ARM_REG_PC), RETURN)
        check("display stage complete", cpu.reg_read(UC_ARM_REG_R0), 1)
        check("skip flag preserved", word(logos), 0xA5A5A5A5)
        check("initial phase", word(logos + 4), 0)
        check("initial frame", word(logos + 8), 0)
        check("initial pair", word(logos + 12), pair)
        check("display routing", word(0x04000304) & 0xFFFF, 0x7FFF)
        check("VRAM banks A-D", word(0x04000240), 0x84848281)
        check("VRAM banks E-G", word(0x04000244) & 0xFFFFFF, 0)
        check("VRAM banks H-I", word(0x04000248) & 0xFFFF, 0)
        check("3D flags", word(0x04000060) & 0xFFFF, 0xCFF9)
        check("background bases", word(0x04000000) & 0x3F000000, 0)
        check("stored brightness", word(brightness), 0)
        check("sprite buffers", len(allocated), 2)
        for i, base in enumerate((0x04000000, 0x04001000)):
            check("hidden planes and windows", word(base) & 0xFF00, 0)
            check("master brightness", word(base + 0x6C) & 0xFFFF, 0)
            check(
                "sprite pointer", word(addresses["sDisplayBuffers"] + 4 * i), allocated[i]
            )
            check("sprite selector", word(allocated[i] + 0xA44), i + 1)
            transfer = ("GX_LoadOAM", "GXS_LoadOAM")[i]
            check("OAM transfer", word(allocated[i] + 0xA48), addresses[transfer] | 1)
        if cpu.mem_read(0x06800000, 0xA4000) != bytes(0xA4000):
            raise SystemExit("VRAM clear differs")
        if cpu.mem_read(0x05000000, 0x1000) != bytes(0x800) + b"\xa5" * 0x800:
            raise SystemExit("palette clear differs")
        if (
            cpu.mem_read(0x07000000, 0x1000)
            != struct.pack("<I", 192) * 512 + b"\xa5" * 0x800
        ):
            raise SystemExit("OAM clear differs")
    check_sprite_buffers(cpu, addresses, allocated)
    check_effects(cpu, addresses, word)
    check_flash_files(cpu, addresses)


def check_display_transfers(cpu, addresses, call, store, word, buffer):
    """Run real GX CPU copies into mapped LCDC memory, recording ownership calls."""
    slots = addresses["gDisplayTransfers"]
    check("transfer table", slots - addresses["gGameState"], 0x14E0)
    cursor, count, done = buffer + 32, buffer + 36, buffer + 40
    events = []

    def record(uc, pc, size, name):
        events.append((name, uc.reg_read(UC_ARM_REG_R0)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("File_Free", "Heap_Free", "Display_LoadTexture"):
        address = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, record, name, begin=address, end=address)

    # The allocator skips the first three slots. Reset still releases them.
    last = slots + 50 * 0x24
    for i in range(3, 50):
        store(slots + i * 0x24 + 4, buffer)
        store(slots + i * 0x24, 1)
    check("last free slot", call("Display_FindFreeTransfer"), 50)
    call("Display_QueueOwnedBgExtPalette", buffer, 12, 4, buffer + 8)
    check("full queue", call("Display_FindFreeTransfer"), 0xFFFFFFFF)
    store(slots + 4, buffer)
    store(slots - 4, 123)
    store(last + 0x20, 456)
    store(last + 0x24, 789)
    call("Display_ClearTransfers")
    if events != [("File_Free", buffer), ("Heap_Free", buffer + 8)] or any(cpu.mem_read(slots, 0x72C)):
        raise ValueError(f"transfer reset: {events}")
    check("before queue", word(slots - 4), 123)
    check("after queue", word(last + 0x24), 789)

    store(addresses["gGxDmaChannel"], 0xFFFFFFFF)  # Use MIi_CpuCopy32 instead of DMA.
    masks = addresses["data_0213e264"]
    slot = slots + 3 * 0x24
    for kind, bank_slot, bank, dest, enqueue, owned in (
        (0, 0, 0, None, None, False),
        (1, 5, 16, 0x06880000, None, False),
        (2, 4, 1, 0x06800000, None, False),
        (2, 4, 1, 0x06800000, None, True),
        (3, 8, 32, 0x06890000, "Display_QueueObjExtPalette", False),
        (3, 8, 64, 0x06894000, "Display_QueueOwnedObjExtPalette", True),
        (4, 7, 16, 0x06880000, "Display_QueueOwnedBgExtPalette", True),
    ):
        for cancel in (True, False):
            events.clear()
            store(buffer, 0x12340000 + kind + owned)
            store(cursor, 0)
            store(count, 7)
            store(done, 0)
            initial = [0] * 13
            initial[bank_slot] = bank
            cpu.mem_write(masks, struct.pack("<13H", *initial))
            if enqueue:
                store(slot + 8, 99)
                args = (buffer + 8,) if owned else ()
                call(enqueue, buffer, 12, 4, *args)
                check("queued flag", word(slot + 8), 0)
            else:
                record_data = (kind, buffer, 99, 16, 12, 4, done if owned else 0, buffer + 8, 0)
                cpu.mem_write(slot, struct.pack("<9I", *record_data))
            check("transfer kind", word(slot), kind)
            if cancel:
                call("Display_ReleaseTransfer", 3)
                check("cancel flag", word(slot + 8), 0)
            else:
                if dest:
                    dest_word = dest + (16 if kind == 2 else 12)
                    store(dest_word, 0)
                check("consumer", call("Display_RunNextTransfer", cursor, count), 1)
                check("cursor", word(cursor), 3 if kind >= 3 else 4)
                check("texture count", word(count), 7 + (kind == 2))
                if dest:
                    check("LCDC copy", word(dest_word), word(buffer))
                    check("bank restored", word(masks + bank_slot * 2) & 0xFFFF, bank)
                check("queue drained", call("Display_RunNextTransfer", cursor, count), 0)
                check("end cursor", word(cursor), 51)
            check("source cleared", word(slot + 4), 0)
            if kind >= 3:
                check("palette allocation cleared", word(slot + 0x1C), 0)
            check("completion flag", word(done), int(kind == 2 and owned and not cancel))
            call("Display_ReleaseTransfer", 3)
            expected = []
            if kind == 0:
                if not cancel:
                    expected.append(("Display_LoadTexture", buffer))
                expected.append(("File_Free", buffer))
            elif owned:
                expected.append(("File_Free" if kind == 2 else "Heap_Free", buffer + 8))
            if events != expected:
                raise ValueError(f"transfer kind {kind}, cancel={cancel}: {events} != {expected}")


def check_duel_gradients(root, table, addresses, files):
    """Run the overlay 3 file selector through the conditional gradient call."""
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(table["ov003"][1], (root / "build/arm9_ov003.bin").read_bytes())
    entry = addresses["func_ov003_02183a08"]
    buffer = 0x02320000
    for offset in (0x420, 0x424, 0x428):
        cpu.mem_write(addresses["gDuelSetup"] + offset, b"\x1f")
    for case in range(16):
        cpu.reg_write(UC_ARM_REG_R4, 0)
        cpu.reg_write(UC_ARM_REG_R5, case)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.emu_start(entry + 0x308, addresses["File_Load"], count=100)
        check("duel file load", cpu.reg_read(UC_ARM_REG_PC), addresses["File_Load"])
        path = cpu.mem_read(cpu.reg_read(UC_ARM_REG_R0), 64).split(b"\0")[0].decode().lower()
        source = lz.decompress(files[path])
        skip = 10 <= case <= 13
        check(path, struct.unpack_from("<H", source, 24)[0], 224 if skip else 256)
        cpu.mem_write(buffer, source)
        cpu.reg_write(UC_ARM_REG_R0, buffer)
        cpu.emu_start(cpu.reg_read(UC_ARM_REG_LR), entry + 0x428, count=20000)
        check("duel palette return", cpu.reg_read(UC_ARM_REG_PC), entry + 0x428)
        expected = bytearray(source)
        if not skip:
            shades = [0x421 * (31 * i // 26) for i in range(27)] + [0x7FFF] * 5
            struct.pack_into("<32H", expected, 28 + 448, *shades)
        if cpu.mem_read(buffer, len(source)) != expected:
            raise ValueError(f"unexpected palette change in {path}, case {case}")


def check_gradients(cpu, call, store, word, buffer, masks, ntbg):
    """Run both writers and check the bank assignment during each color store."""
    if ntbg[:4] != b"NTBG" or ntbg[16:20] != b"PALT" or struct.unpack_from("<H", ntbg, 24)[0] != 256:
        raise ValueError("expected a 256-color NTBG palette")

    def ramp(channel):
        shades = [channel * i // 26 for i in range(27)]
        half = (31 - channel) // 2
        return shades + [channel + half * i // 4 for i in range(1, 6)]

    def record_bank(uc, access, address, size, value, data):
        writes.append((address - buffer, size, word(0x04001000) >> 31, word(masks) & 0x100))

    hook = cpu.hook_add(UC_HOOK_MEM_WRITE, record_bank, begin=buffer, end=buffer + len(ntbg))
    for color in (0, 0x7FFF, 0x801F, 0x03E0, 0x7C00, 0x42B7, 0x77BE):
        channels = [ramp((color >> shift) & 31) for shift in (0, 5, 10)]
        colors = struct.pack("<32H", *(r | g << 5 | b << 10 for r, g, b in zip(*channels)))
        for raw in (True, False):
            name = "Display_BuildPaletteGradient" if raw else "Display_BuildNtbgGradient"
            offset = 448 if raw else 28 + 448
            source = bytes(512) if raw else ntbg
            cpu.mem_write(buffer - 1, b"!" + source + b"!")
            cpu.mem_write(masks, struct.pack("<13H", 2, *([0] * 11), 0x100))
            store(0x04001000, 0x80000100)
            cpu.mem_write(0x04000249, b"\x83")
            writes = []
            call(name, buffer, color)
            expected = source[:offset] + colors + source[offset + 64:]
            if cpu.mem_read(buffer - 1, len(source) + 2) != b"!" + expected + b"!":
                raise ValueError(f"{name} changed unexpected bytes for {color:#06x}")
            if writes != [(offset + 2 * i, 2, int(raw), 0 if raw else 0x100) for i in range(32)]:
                raise ValueError(f"{name} palette writes with bank I: {writes}")
            check("sub DISPCNT", word(0x04001000), 0x80000100)
            check("LCDC mask", word(masks) & 0xFFFF, 2)
            check("sub OBJ extended palette", word(masks + 24) & 0xFFFF, 0x100)
            check("VRAMCNT_I", cpu.mem_read(0x04000249, 1)[0], 0x83)
    cpu.hook_del(hook)


def check_touch(cpu, addresses, call, store, word, buffer):
    """Run the game and SDK coordinate conversion with synthetic panel samples."""
    state = addresses["gTouch"]
    params = addresses["data_02140000"]
    buttons = 0x02FFFFA8
    events = []
    sample, retries = b"", 0

    def panel(uc, pc, size, name):
        nonlocal retries
        events.append(name)
        if name == "TP_WaitRawResult":
            if retries:
                retries -= 1
                uc.reg_write(UC_ARM_REG_R0, 1)
            else:
                uc.mem_write(uc.reg_read(UC_ARM_REG_R0), sample)
                uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("TP_Init", "TP_RequestSamplingAsync", "TP_WaitRawResult"):
        address = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, panel, name, begin=address, end=address)

    state_size = 0x3C
    cpu.mem_write(state - 1, b"!" * (state_size + 2))
    call("Touch_Init")
    if events != ["TP_Init"] or cpu.mem_read(state - 1, state_size + 2) != b"!" + bytes(state_size) + b"!":
        raise ValueError("touch initialization or state bounds")
    # Zero user settings avoid hardware division. Supply the two reciprocal
    # scales directly so the real SDK converts four raw units to one pixel.
    check("calibration enabled", word(addresses["data_0213ffe4"] + 0x34) & 0xFFFF, 1)
    for offset in (8, 20):
        store(params + offset, 1 << 18)

    def update(x, y, contact, validity=0, failures=0, closed=False):
        nonlocal sample, retries
        sample = struct.pack("<4H", x * 4, y * 4, contact, validity)
        retries = failures
        events.clear()
        store(buttons, int(closed) << 15)
        call("Touch_Update")
        if events != ["TP_RequestSamplingAsync", "TP_WaitRawResult"] * (failures + 1):
            raise ValueError(f"sampling sequence {events}")

    def position(name, x, y):
        call(name, buffer, buffer + 4)
        check(name + " X", word(buffer), x)
        check(name + " Y", word(buffer + 4), y)

    def edges(contact, held, pressed, released):
        check("contact", call("Touch_HasContact"), contact)
        check("held", call("Touch_IsHeld"), held)
        check("pressed", call("Touch_WasPressed"), pressed)
        check("released", call("Touch_WasReleased"), released)

    for validity in (1, 2, 3):
        update(80, 90, 1, validity)
        edges(1, 0, 0, 0)
        position("Touch_GetPosition", 0, 0)
    update(40, 50, 1, failures=2)
    edges(1, 1, 1, 0)
    check("first press history", word(state + 0x20), 1)
    check("single tap", call("Touch_IsDoubleTap"), 0)
    for _ in range(3):
        update(41, 51, 1)
        edges(1, 1, 0, 0)
        position("Touch_GetPosition", 41, 51)
    update(42, 50, 1)
    position("Touch_GetPosition", 41, 51)
    update(43, 49, 1)
    position("Touch_GetPosition", 43, 49)
    position("Touch_GetPressPosition", 40, 50)
    update(60, 70, 1, closed=True)
    edges(0, 0, 0, 1)
    position("Touch_GetReleasePosition", 43, 49)
    # Sharing just one axis with the last release delays the new press.
    update(43, 60, 1)
    edges(1, 0, 0, 0)
    update(43, 60, 1)
    edges(1, 1, 1, 0)
    check("press history", word(state + 0x20), 0x101)
    check("second press", call("Touch_IsDoubleTap"), 1)
    update(0, 0, 0)
    edges(0, 1, 0, 0)
    check("no new press", call("Touch_IsDoubleTap"), 0)
    update(0, 0, 0)
    edges(0, 0, 0, 1)
    position("Touch_GetReleasePosition", 43, 60)
    update(300, 240, 1)
    position("Touch_GetPosition", 255, 191)
    for bit in range(1, 32):
        history = (1 << bit) | 1
        store(state + 0x20, history)
        check("tap window", call("Touch_IsDoubleTap"), int(bit < 30))
    for value in (0, 0x80000000, 0x12345678, 0xFFFFFFFF):
        check("touch bit count", call("Touch_CountBits", value), value.bit_count())


def check_startup_callbacks(cpu, addresses, call, store, word):
    """Run the interrupt setup, VBlank dispatch and startup heap adapters."""
    irq = addresses["data_027e00c4"]
    flags = addresses["data_027e0000"] + 0x3FF8
    state = addresses["gGameState"]
    setup = addresses["gDuelSetup"]
    ime, ie, dispstat = 0x04000208, 0x04000210, 0x04000004
    store(ime, 0xCAFE0001)
    store(ie, 0xA0)
    store(dispstat, 0x00780030)
    store(irq + 4, 0x12345678)
    call("Game_DisableInterrupts")
    check("disabled IME", word(ime), 0xCAFE0000)
    check("masked CPU", cpu.reg_read(UC_ARM_REG_CPSR) & 0x80, 0x80)
    check("preserved IE", word(ie), 0xA0)

    writes = []

    def mask_write(uc, access, addr, size, value, user_data):
        writes.append((size, value, word(ime) & 0xFFFF))

    handle = cpu.hook_add(UC_HOOK_MEM_WRITE, mask_write, begin=ie, end=ie)
    call("Game_EnableInterrupts")
    cpu.hook_del(handle)
    if writes != [(4, 0x400A0, 0), (4, 0x400A1, 0)]:
        raise ValueError(f"unexpected IE sequence {writes}")
    check("enabled IME", word(ime), 0xCAFE0001)
    check("unmasked CPU", cpu.reg_read(UC_ARM_REG_CPSR) & 0x80, 0)
    check("VBlank generation", word(dispstat), 0x00780038)
    check("installed handler", word(irq), addresses["Game_HandleVBlank"] | 1)
    check("adjacent handler", word(irq + 4), 0x12345678)

    calls = []

    def callback(uc, pc, size, name):
        if name == "Heap_Alloc":
            check("callback size", uc.reg_read(UC_ARM_REG_R0), 37)
            check("callback alignment", uc.reg_read(UC_ARM_REG_R1), 0xFFFFFFFC)
            check("callback group", uc.reg_read(UC_ARM_REG_R2), 3)
            uc.reg_write(UC_ARM_REG_R0, WORK_BUFFER)
        elif name == "Heap_Free":
            check("freed allocation", uc.reg_read(UC_ARM_REG_R0), WORK_BUFFER)
        else:
            check("pending at callback", word(state + 0x28), 8)
            check("VBlank at callback", word(state + 0x14), 0x41)
            check("IRQ flag before return", word(flags), 0x40)
        calls.append(name)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("Heap_Alloc", "Heap_Free"):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, callback, name, begin=address, end=address))
    check("heap adapter", call("Game_AllocCallback", 37), WORK_BUFFER)
    call("Game_FreeCallback", 0)
    call("Game_FreeCallback", WORK_BUFFER)
    if calls != ["Heap_Alloc", "Heap_Free"]:
        raise ValueError(f"unexpected heap callbacks {calls}")

    # Keep the optional palette animation idle. Slot four belongs to the frame poll.
    store(setup + 0x7A0, 0)
    for slot in range(1, 5):
        address = WORK_BUFFER + 4 * slot
        hooks.append(cpu.hook_add(UC_HOOK_CODE, callback, slot, begin=address, end=address))
    for mask in range(8):
        calls.clear()
        for slot in range(1, 5):
            active = slot == 4 or mask & (1 << (slot - 1))
            store(state + 4 * slot, (WORK_BUFFER + 4 * slot) | 1 if active else 0)
        store(flags, 0x40)
        store(state + 0x14, 0x40)
        store(state + 0x28, 7)
        call("Game_HandleVBlank")
        expected = [n for n in (3, 2, 1) if mask & (1 << (n - 1))]
        if calls != expected:
            raise ValueError(f"VBlank mask {mask} called {calls}, expected {expected}")
        check("IRQ flag on return", word(flags), 0x41)
        check("pending frames", word(state + 0x28), 8)
    for handle in hooks:
        cpu.hook_del(handle)


def check_vblank_palette(cpu, addresses, call, store, word):
    """Check the delay before BG3 appears and one full palette cycle."""
    setup = addresses["gDuelSetup"]
    display = 0x04000000
    blend = display + 0x50
    palette = 0x050001E2
    rows = [struct.pack("<2H", 0x294A, 0x3DEF) * i + b"\xFF\x7F" * (10 - 2 * i) for i in range(6)]
    for i, data in enumerate(rows):
        if cpu.mem_read(addresses["sVBlankPalettes"] + i * 20, 20) != data:
            raise ValueError(f"VBlank palette {i} has unexpected colors")
    cpu.mem_write(addresses["gGameState"] + 4, bytes(12))
    sentinel = b"\xA5" * 24

    def frame(enabled, visible, counter, next_counter, row=None, reveal=False):
        planes = 0xA5011700 | (visible << 11)
        store(display, planes)
        store(blend, 0x22221111)
        store(setup + 0x7A0, enabled)
        store(setup + 0x7A4, counter)
        cpu.mem_write(palette - 2, sentinel)
        call("Game_HandleVBlank")
        check("BG3 visibility", word(display), planes | (reveal << 11))
        check("blend coefficients", word(blend), 0x00101111 if reveal else 0x22221111)
        check("palette counter", word(setup + 0x7A4), next_counter)
        expected = sentinel if row is None else sentinel[:2] + rows[row] + sentinel[-2:]
        if cpu.mem_read(palette - 2, 24) != expected:
            raise ValueError(f"VBlank palette at counter {counter} should use row {row}")

    frame(0, 1, 19, 19)
    frame(1, 0, 0, 0)
    frame(1, 1, 0, 0)
    frame(1, 0, 59, 60)
    # The reveal resets the counter to 1, then advances it in the same IRQ.
    frame(1, 0, 60, 2, reveal=True)
    frame(1, 0, 61, 62)
    for count in range(1, 45):
        row = min((count - 19) // 4, 5) if 19 <= count <= 43 else None
        frame(1, 1, count, count + 1, row)
    frame(1, 1, 63, 64, 0)
    frame(1, 1, 0xFFFFFFFF, 0)


def check_profile_weights(cpu, addresses, call, store, buffer):
    """Cover both bonus caps, the weight floor and truncation to the low byte."""
    profile = addresses["gSaveProfile"]
    saved = bytes(cpu.mem_read(profile, 0x2A8))
    for value in (0, 49, 50, 17499, 17500, 0xFFFFFFFF):
        store(profile + 0xC4, value)
        for successes in (0, 1, 2, 499, 500, 65535):
            cpu.mem_write(profile + 0x2A6, struct.pack("<H", successes))
            factor = 150 + min(350, value // 50) + min(250, successes // 2)
            for weights in ((0, 4, 5, 20, 255), (10, 15, 20, 25, 30)):
                cpu.mem_write(profile + 0x22, bytes(weights))
                before = cpu.mem_read(profile, len(saved))
                cpu.mem_write(buffer, b"\xA5" * 7)
                call("DuelProfile_GetWeights", buffer + 1)
                expected = bytes((max(5, w) * factor // 200) & 255 for w in weights)
                if cpu.mem_read(buffer, 7) != b"\xA5" + expected + b"\xA5":
                    raise SystemExit(f"profile weights: value {value}, successes {successes}, weights {weights}")
                if cpu.mem_read(profile, len(saved)) != before:
                    raise SystemExit("weight calculation changed the profile")
    cpu.mem_write(profile, saved)


def check_duel_records(cpu, addresses, call, store):
    """Probe the reward gate one profile byte at a time and select all ordered pairs."""
    profile = addresses["gSaveProfile"]
    setup = addresses["gDuelSetup"]
    single = profile + 0x2EC
    pairs = profile + 0x75C
    for base, count in ((single, 113), (pairs, 49)):
        cpu.mem_write(base, bytes(count * 4))
        for i in range(count):
            cpu.mem_write(base + i * 4, bytes([i + 1]))
    gate = "DuelRecords_HasRequiredResults"
    check("complete results", call(gate), 1)
    for base, count in ((single, 113), (pairs, 49)):
        for i in range(count):
            addr = base + 4 * i
            cpu.mem_write(addr, b"\0\xff\xff\xff")
            optional = i in (0, 1, 72, 111) if base == single else i < 30
            check(f"missing result at {addr:#x}", call(gate), int(optional))
            cpu.mem_write(addr, bytes([i + 1]))
    current = "DuelRecords_GetCurrentResult"
    store(setup + 0xBC, 0)
    for i in range(113):
        store(setup + 0xEC, i)
        check(f"single {i}", call(current), i + 1)

    store(setup + 0xBC, 1)
    table = cpu.mem_read(addresses["sDeckPairs"], 49 * 4)
    for i, (first, second) in enumerate(struct.iter_unpack("<HH", table)):
        store(setup + 0xEC, 0xCAFE0000 | first)
        store(setup + 0xF4, 0xBEEF0000 | second)
        check(f"pair {i}", call(current), i + 1)
    store(setup + 0xEC, 0xFFFF)
    check("unknown pair", call(current), 0)


def check_post_duel(cpu, addresses, call, store, word):
    """Run after check_duel_records has populated all required results."""
    setup = addresses["gDuelSetup"]
    effects = addresses["data_020b910c"]
    profile = addresses["gSaveProfile"]
    story = addresses["gStorySave"] + 0x24
    state = addresses["gOverlayState"]
    stamps = profile + 0x2ACC
    event = stamps + 3 * 0x142

    def date(uc, pc, size, data):
        uc.mem_write(uc.reg_read(UC_ARM_REG_R0), struct.pack("<4I", 0, 1, 2, 0))
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    rtc = addresses["RTC_GetDate"]
    hook = cpu.hook_add(UC_HOOK_CODE, date, begin=rtc, end=rtc)
    # Selector, setup mode, two scores, direct result, flags, request, ID,
    # required records complete, expected story slots 4 and 8, take overlay 42.
    cases = (
        (0, 1, 0x80000000, 1, 2, 0, 3, 0, True, 1, 0, True),
        (5, 4, 8, 8, 1, 0, 1, 0, True, 2, 0, False),
        (0, 4, 1, 2, 1, 0, 1, 0, False, 2, 0, False),
        (5, 0, 0, 0, 1, 0, 1, 0, False, 1, 0, True),
        (0, 2, 0, 0, 1, 0, 0, 0, True, 1, 0, False),
        (0, 2, 0, 0, 1, 0, 1, 0xFFFF, True, 1, 0, False),
        (5, 2, 5, 0, 3, 0, 1, 0, True, 3, 0, False),
        (1, 0, 0, 0, 1, 5, 1, 0, True, 0, 1, False),
        (1, 0, 0, 0, 1, 2, 1, 0, True, 0, 2, False),
        (2, 1, 8, 1, 1, 2, 1, 0, True, 0, 0, False),
    )
    for i, (selector, mode, a, b, result, flags, request, key, full, slot4, slot8, special) in enumerate(cases):
        store(setup + 0x80, mode)
        store(setup + 0x90, a)
        store(setup + 0x94, b)
        store(setup + 0x790, result)
        store(effects + 0x2C, 0xABCD0000 | selector)
        store(effects + 0x34, flags)
        store(effects + 0x44, request)
        store(effects + 0x48, key)
        cpu.mem_write(story, bytes(160))
        cpu.mem_write(stamps, b"\xff" * (665 * 3))
        cpu.mem_write(profile + 0xDD, b"\x81")
        cpu.mem_write(profile + 0x7D4, bytes([int(full)]))
        cpu.mem_write(state, bytes(0x28))
        call("Game_RequestPostDuelTransition", limit=100000)
        label = f"post-duel case {i}"
        check(label + " selector", word(effects + 0x2C), selector)
        check(label + " request", word(effects + 0x44), request if special else 0)
        check(label + " slot 4", word(story + 8), slot4)
        check(label + " slot 8", word(story + 16), slot8)
        reward = full and selector in (0, 5)
        check(label + " reward", cpu.mem_read(profile + 0xDD, 1)[0], 0x91 if reward else 0x81)
        check(label + " event", word(event) & 0xFFFFFF, 1 if reward else 0xFFFFFF)
        first, second, target = (7, 42, "func_ov042_0215cfbc") if special else (31, 28, "func_ov031_0215f568")
        check(label + " first", word(state), first)
        check(label + " second", word(state + 4), second)
        check(label + " pending", word(state + 0x20), 1)
        check(label + " callback", word(state + 0x24), addresses[target])
    cpu.hook_del(hook)


def check_game_init(cpu, addresses, call, store, word):
    """Run the main startup path with a synthetic cartridge header and save state."""
    state = addresses["gGameState"]
    request = addresses["gOverlayState"]
    callbacks = addresses["data_020b46f0"]
    language = addresses["gSaveProfile"] + 0x2438
    vram = 0x06800000
    # The frame poll already intercepts the wait at 0x02052F50.
    stubs = (
        "func_02051b90", "func_02052518", "func_02052738", "func_02082568",
        "func_0208a1dc", "func_0208a418", "func_02092158", "func_020920f0",
        "Touch_Init", "func_0208254c", "OS_GetArenaLo", "OS_GetArenaHi",
        "OS_GetLockID", "Sound_Init", "Overlay_Init", "Pac_Init",
        "func_02010124", "func_020096c4", "OS_GetOwnerInfo", "Save_InitBackup",
        "Save_InitProfile", "func_0204a90c", "SaveNotice_WaitForWifiAcknowledgement", "Save_IsProfileCorrupt",
        "SaveNotice_RecoverCorruptData", "func_02011b84",
    )
    calls = []

    def stub(uc, pc, size, name):
        calls.append(name)
        if name == "OS_GetOwnerInfo":
            uc.mem_write(uc.reg_read(UC_ARM_REG_R0), bytes([owner]))
        uc.reg_write(UC_ARM_REG_R0, results.get(name, 0))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in stubs:
        addr = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=addr, end=addr))
    # Region letter, decoded region, console language, profile language, status,
    # signature error and profile corruption. An unknown letter keeps the cleared region.
    for letter, region, owner, expected, status, signature, corrupt in (
        ("P", 2, 2, 3, 0, 0, 0),
        ("E", 1, 3, 2, 3, 0, 1),
        ("J", 0, 0, 0, 1, 1, 0),
        ("K", 3, 4, 6, 3, 1, 1),
        ("?", 0, 7, 1, 2, 0, 0),
    ):
        calls.clear()
        results = {"OS_GetLockID": 0x4A, "func_02010124": status, "Save_IsProfileCorrupt": corrupt}
        cpu.mem_write(0x02FFFA8F, letter.encode("ascii"))
        cpu.mem_write(state, b"\xA5" * 0x1C98)
        cpu.mem_write(request, b"\xA5" * 0x28)
        cpu.mem_write(vram, b"\xA5" * 0xA4000)
        store(state + 0x1C98, 0xCAFE)
        store(callbacks + 12, 0)
        store(callbacks + 16, 0)
        store(addresses["gSaveLockId"], 0)
        store(addresses["data_0212e7e0"] + 4, ord(letter))
        store(addresses["gFrameState"] + 16, 0)
        store(0x04000304, 0xCAFE8011)
        store(addresses["gSaveSignatureError"], signature)
        store(language, 0xFFFFF8FF | ((expected ^ 7) << 8))
        store(addresses["gGxDmaChannel"], 3)
        call("Game_Init", limit=200000)
        check("startup GX DMA channel", word(addresses["gGxDmaChannel"]), 1)
        check("region " + letter, word(state + 0x30), region)
        check("profile language", word(language), 0xFFFFF8FF | (expected << 8))
        check("state tail", word(state + 0x1C94), 0)
        check("state guard", word(state + 0x1C98), 0xCAFE)
        check("power control", word(0x04000304), 0xCAFE021F)
        check("save lock", word(addresses["gSaveLockId"]), 0x4A)
        check("startup copy", word(addresses["gFrameState"] + 16), ord(letter))
        check("allocation callback", word(callbacks + 12), addresses["Game_AllocCallback"] | 1)
        check("free callback", word(callbacks + 16), addresses["Game_FreeCallback"] | 1)
        if cpu.mem_read(vram, 0xA4000) != bytes(0xA4000):
            raise ValueError("startup did not clear all VRAM banks")
        check("status handler", calls.count("SaveNotice_WaitForWifiAcknowledgement"), int(status == 3))
        check("profile probe", calls.count("Save_IsProfileCorrupt"), int(not signature))
        check("save error handler", calls.count("SaveNotice_RecoverCorruptData"), int(signature or corrupt))
        check("region zero probe", calls.count("func_02011b84"), int(region == 0))
        check("startup flag", word(addresses["gDuelSetup"] + 0x7AC), 1)
        check("first request", word(request), 0)
        check("second request", word(request + 4), 1)
        check("pending", word(request + 32), 1)
        check("startup callback", word(request + 36), addresses["Startup_RunStages"])
    for handle in hooks:
        cpu.hook_del(handle)


def check_lid(cpu, addresses, call, store, word):
    """Run the lid branches with controlled power requests and real brightness writes."""
    frame = addresses["gFrameState"]
    display = addresses["data_020b910c"]
    buttons = 0x02FFFFA8
    main, sub = 0x0400006C, 0x0400106C
    events = []

    def hook(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name == "Link_GetMode":
            events.append("mode")
            return
        if name == "func_0208c7dc":
            events.append("query")
            if not replies:
                raise SystemExit("unexpected lid query")
            value = replies.pop(0)
            if value is None:
                result = 1
            else:
                store(arg, value)
        elif name == "PM_GoSleepMode":
            events.append(("sleep", arg, uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2)))
        else:
            events.append(("power", arg))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in ("Link_GetMode", "func_0208c7dc", "PM_GoSleepMode", "func_0208c790"):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address))

    store(frame, 17)
    store(frame + 4, 23)
    store(frame + 16, 29)
    cpu.mem_write(addresses["data_0213e224"], bytes(2))
    cpu.mem_write(buttons, b"\x00\x80")
    sleep = ("sleep", 12, 0, 0)
    off = ("power", 0)
    # Save word, link mode, initial streak, query replies, final streak, mode reads, request.
    for saved, mode, start, samples, final, reads, request in (
        (0, 0, 7, (), 7, 1, sleep),
        (1, 0, 7, (), 7, 2, off),
        (0, 3, 9, (), 9, 2, off),
        (1, 3, 9, (), 9, 1, off),
        (0, 1, 8, (1,), 9, 3, off),
        (1, 2, 9, (None, None, 1), 10, 2, sleep),
        (0, 2, 10, (1,), 11, 3, sleep),
        (0, 1, 10, (0,), 0, 3, off),
        (1, 1, 10, (2,), 0, 2, off),
        (0, 1, 0xFFFFFFFE, (1,), 0xFFFFFFFF, 3, off),
    ):
        events.clear()
        replies = list(samples)
        store(addresses["data_02122980"], saved)
        store(addresses["data_020b4bf0"], mode)
        store(frame + 8, start)
        store(frame + 12, 42)
        store(0x04000000, 0x1F00)
        call("Game_UpdateLid")
        if events != ["mode"] * reads + ["query"] * len(samples) + [request]:
            raise SystemExit(f"lid closed, save {saved}, mode {mode}: {events}")
        check("lid sample streak", word(frame + 8), final)
        check("closed frame reset", word(frame + 12), 0)
        check("display on after lid handling", word(0x04000000), 0x11F00)

    cpu.mem_write(buttons, b"\xFF\x7F")
    cpu.mem_write(display + 0x24, struct.pack("<hh", -7, 12))
    for enabled in (0, 1):
        events.clear()
        store(0x04000304, 0x820E | enabled)
        store(frame + 12, 41)
        store(main, 0xCAFE1111)
        store(sub, 0xBEEF2222)
        call("Game_UpdateLid")
        if events != ([] if enabled else [("power", 1)]):
            raise SystemExit(f"lid open, power {enabled}: {events}")
        check("open frame count", word(frame + 12), 42)
        check("preserved streak", word(frame + 8), 0xFFFFFFFF)
        check("main brightness", word(main), 0xCAFE1111 if enabled else 0xCAFE8007)
        check("sub brightness", word(sub), 0xBEEF2222 if enabled else 0xBEEF400C)
    for offset, value in ((0, 17), (4, 23), (16, 29)):
        check("neighboring frame state", word(frame + offset), value)
    for handle in hooks:
        cpu.hook_del(handle)


def check_frame_queues(cpu, addresses, call, store, word, buffer):
    """Run the real script ring and display queue, controlling only their external work."""
    state = addresses["gGameState"]
    frame = addresses["gFrameState"]
    script = addresses["sScriptState"]
    slots = addresses["gDisplayTransfers"]
    profile = addresses["gSaveProfile"]
    mode = addresses["gOverlayState"] + 0x4C
    first = script + 0x12B4 + 143 * 0x3C
    second = script + 0x12B4
    transfer = slots + 3 * 0x24
    waits = ("func_01ffb854", "func_01ffba68", "func_01ffbd00")
    cpu.mem_map(0x01FF8000, 0x8000)

    def hook(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name == "ScriptLoad_RunNext":
            events.append(arg)
            return
        if name == "Display_RunNextTransfer":
            check("frame transfer cursor", arg, frame)
            check("frame texture count", uc.reg_read(UC_ARM_REG_R1), frame + 4)
            events.append("transfer")
            return
        if name == "File_Load":
            check("load alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("load group", uc.reg_read(UC_ARM_REG_R2), 0)
            events.append(("load", arg))
            result = buffer + (0x80 if arg == first + 4 else 0x90)
        elif name == "Display_LoadGraphics":
            events.append(("apply", arg, word(arg)))
        elif name == "File_Free":
            events.append(("free", arg))
        elif name == "Display_LoadTexture":
            events.append(("display", arg))
        else:
            events.append(name)
            result = next(replies[name], 0)
            if expire and name == "func_020019ec":
                store(0x04000004, 200 << 16)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in (*waits, "func_020019ec", "ScriptLoad_RunNext", "Display_RunNextTransfer",
                 "File_Load", "File_Free", "Display_LoadGraphics", "Display_LoadTexture"):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address))

    for drain, enabled, wait, expire in (
        (True, True, True, False), (True, False, True, False),
        (False, True, False, False), (False, False, False, False),
        (False, True, True, True),
    ):
        events = []
        replies = {
            waits[0]: iter((1, 0, 0)), waits[1]: iter((1, 0)), waits[2]: iter((1,)),
            "func_020019ec": iter((1,)),
        }
        store(mode, 2 if enabled else 0)
        store(state + 0x10, 0)
        store(state + 0x14, 7)
        store(state + 0x1C, drain)
        store(state + 0x20, wait)
        pending = 3 if drain else 0
        store(state + 0x28, pending)
        store(state + 0x38, 9)
        store(profile + 4, 90)
        store(frame, 51)
        store(frame + 4, 17)
        store(0x04000004, (100 if drain else 191) << 16)
        # Start at the final ring slot so the first completion wraps the head.
        store(script + 0x3474, (143 << 16) | 1)
        for request, target in ((first, buffer), (second, buffer + 0x40)):
            cpu.mem_write(request, bytes(0x3C))
            store(request, 1)
            store(request + 0x2C, target)
            store(target, 0)
        store(transfer, 0)
        store(transfer + 4, buffer + 0xA0)
        call("Game_ProcessFrameQueues")

        expected = [1, ("load", first + 4)]
        if enabled and wait:
            expected.extend((waits[0], waits[0], waits[1], waits[0], waits[1]))
        display = ["transfer", ("display", buffer + 0xA0), ("free", buffer + 0xA0), "transfer"]
        if drain:
            expected.extend(display)
        work = "func_020019ec"
        expected.append(work)
        if not expire:
            if enabled:
                expected.extend((work, waits[2]))
            poll = [work, waits[2]] if enabled else [work]
            expected.extend([*poll, 2, ("apply", buffer, buffer + 0x80), ("free", buffer + 0x80)])
            if drain:
                expected.extend([*poll, 2, 1, ("load", second + 4), *poll, 2,
                                 ("apply", buffer + 0x40, buffer + 0x90), ("free", buffer + 0x90),
                                 *poll, 2, 1])
            else:
                expected.extend([*poll, 2, *display[:-1], *poll, 2, "transfer"])
        if events != expected:
            raise SystemExit(f"frame queues {drain=} {enabled=} {wait=} {expire=}: {events}, expected {expected}")
        head = 143 if expire else int(drain)
        check("script ring indices", word(script + 0x3474), (head << 16) | 1)
        check("first handle", word(first + 0x38), buffer + 0x80 if expire else 0)
        check("display source", word(transfer + 4), buffer + 0xA0 if expire else 0)
        check("transfer index", word(frame), 0 if expire else 51)
        check("reset texture count", word(frame + 4), 0)
        check("drain flag", word(state + 0x1C), 0)
        check("wait flag", word(state + 0x20), 0)
        check("frame flags", word(state + 0x14), 0)
        check("profile frames", word(profile + 4), 90 + pending)
        check("frame delta", word(state + 0x2C), (pending - 1) & 0xFFFFFFFF)
        check("pending frames", word(state + 0x28), 0)
        check("frame count", word(state + 0x38), 10)

    for handle in hooks:
        cpu.hook_del(handle)
    store(mode, 0)
    store(script + 0x3474, 0)
    store(transfer + 4, 0)
    for request in (first, second):
        cpu.mem_write(request, bytes(0x3C))


def check_frame_loop(root, addresses):
    """Run one iteration of either frame path with controlled updates and queue progress."""
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    state = addresses["gGameState"]
    setup = addresses["gDuelSetup"]
    effects = addresses["data_020b910c"]
    frame = addresses["gFrameState"]
    request = addresses["gOverlayState"]
    profile = addresses["gSaveProfile"]
    loop = addresses["Game_MainLoop"]
    callback, handler = 0x02310000, 0x02310004
    updates = ["Buttons_Update", "Touch_Update", "func_020104ec", "Task_RunFrame"]
    common = ["Overlay_ApplyTransition", "Game_UpdateLid"]
    alternate = "func_ov028_0214ca5c"
    counters = ["Sound_Update", "OS_WaitVBlankIntr"]
    queues = "Game_ProcessFrameQueues"

    def store(ptr, value):
        cpu.mem_write(ptr, struct.pack("<I", value))

    def word(ptr):
        return struct.unpack("<I", cpu.mem_read(ptr, 4))[0]

    def hook(uc, pc, size, name):
        if name == "iteration":
            if events:
                uc.emu_stop()
            return
        events.append(name)
        if name in ("Game_RunFrame", "Overlay_RequestTransition"):
            return
        result = 0
        if name == "callback":
            result = response
            if clear:
                store(effects + 0x28, 0)
        elif name == queues:
            store(frame, next(progress, 51))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in (*updates, *common, alternate, *counters, queues, "Game_RunFrame", "Overlay_RequestTransition"):
        address = addresses[name]
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address)
    for address, name in ((callback, "callback"), (handler, "handler"), (loop + 10, "iteration")):
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address)

    # Flags in priority order at +7E4, +7AC and +7C4. The selector at +2E
    # chooses between the two callbacks in overlay 18.
    cases = (
        (None, 7, 0, None),
        (0, 7, 0, None),
        (1, 0, 0, None),
        (1, 7, 1, (22, 1, "func_ov021_02152804")),
        (2, 6, 0, (7, 18, "func_ov018_0214e104")),
        (1, 6, 1, (7, 18, "func_ov018_0214e1f4")),
        (1, 4, 1, (31, 28, "func_ov031_0217f7a4")),
    )
    for use_handler, clear in ((False, False), (True, False), (True, True)):
        for response, flags, selector, route in cases:
            if clear and response is None:
                continue
            events = []
            progress = iter((0xFFFFFFFF, 50, 51))
            store(state, 0 if response is None else callback | 1)
            store(effects + 0x28, handler | 1 if use_handler else 0)
            store(effects + 0x2C, selector << 16)
            for bit, offset in enumerate((0x7E4, 0x7AC, 0x7C4)):
                store(setup + offset, flags & (1 << bit))
            store(state + 0x14, 7)
            store(state + 0x28, 3)
            store(state + 0x38, 9)
            store(profile + 4, 90)
            store(request + 32, 0)
            store(request + 36, 0)
            cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
            cpu.emu_start(loop | 1, RETURN, count=2000)
            check("next frame", cpu.reg_read(UC_ARM_REG_PC), loop + 10)
            expected = [alternate] if use_handler else ["Game_RunFrame", *updates]
            expected.extend(common)
            if response is not None:
                expected.append("callback")
            if route:
                expected.append("Overlay_RequestTransition")
                first, second, target = route
                check("frame first index", word(request), first)
                check("frame second index", word(request + 4), second)
                check("frame target", word(request + 36), addresses[target])
            check("frame pending", word(request + 32), int(route is not None))
            if use_handler:
                expected.extend(counters if clear else ["handler"])
            else:
                expected.append(queues)
                expected.extend([*updates, *common, queues] * 2)
                check("frame return", cpu.reg_read(UC_ARM_REG_R0), 1)
            if events != expected:
                raise SystemExit(f"frame calls {events}, expected {expected}")
            check("profile frames", word(profile + 4), 93 if clear else 90)
            check("frame flags", word(state + 0x14), 0 if clear else 7)
            check("pending frames", word(state + 0x28), 0 if clear else 3)
            check("frame count", word(state + 0x38), 10 if clear else 9)
            if clear:
                check("extra frames", word(state + 0x2C), 2)


def check_sound(cpu, addresses, call, store, word):
    """Run the game wrappers and the third VBlank setter with the ARM sound library intercepted."""
    timer = addresses["gSoundTimer"]
    slot = addresses["gGameState"] + 0xC
    cue = 0x08F00042
    idle = 0xFFFFFFFF
    calls = []

    def library(uc, pc, size, name):
        args = [uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        args.append(word(uc.reg_read(UC_ARM_REG_SP)))
        calls.append(name)
        result = 0
        if name == "func_02031d74":
            if cpu.mem_read(args[0], 8) != b"/sound/\0" or args[1:] != [addresses["gSoundWork"], 350000, 10, 24]:
                raise ValueError(f"sound initialization arguments {args}")
            result = success
        elif name in ("func_020356ec", "func_020314b8"):
            check(name, args[0], 1)
            check("sound callback at library call", word(slot), expected_slot)
        elif name == "func_020358b8":
            check("frames before cue lookup", word(timer + 4), frames)
            result = cue
        elif name == "func_0203641c":
            check("saved sound cue", word(timer), cue)
            if args != [0x08F00000, 1, frames, frames, frames]:
                raise ValueError(f"sound timer arguments {args}")
        elif name == "func_02033b5c":
            check("expired cue", args[0], expected_cue)
            check("cue option", args[1], 0)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def expect(*names):
        if calls != list(names):
            raise ValueError(f"sound calls {calls}, expected {names}")
        calls.clear()

    hooks = []
    for name in ("func_02031d74", "func_020356ec", "func_020314b8", "func_02032894",
                 "func_020358b8", "func_0203641c", "func_02033b5c"):
        pc = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, library, name, begin=pc, end=pc))

    check("initial cue", word(timer), idle)
    check("initial frames", word(timer + 4), idle)
    for success in (0, 1):
        store(slot, RETURN | 1)
        expected_slot = addresses["func_02031da4"] if success else RETURN | 1
        call("Sound_Init")
        expect("func_02031d74", "func_020356ec")
        call("Sound_Shutdown")
        expect("func_020314b8")
        check("cleared sound callback", word(slot), 0)

    # Only -1 means idle. A negative duration of -2 expires immediately.
    for frames, countdown, expired in ((2, (1, 0), 0), (0, (), 0), (0xFFFFFFFE, (), 0xFFFFFFFE)):
        call("Sound_StartTimer", frames)
        expect("func_020358b8", "func_0203641c")
        for remaining in countdown:
            check("busy timer", call("Sound_PollTimer"), 1)
            call("Sound_Update")
            expect("func_02032894")
            check("sound countdown", word(timer + 4), remaining)
        call("Sound_Update")
        expect("func_02032894")
        check("expired frames", word(timer + 4), expired)
        for expected_cue in (cue, idle):
            check("expired timer", call("Sound_PollTimer"), 2)
            expect("func_02033b5c")
            check("cleared cue", word(timer), idle)

    frames = 5
    call("Sound_StartTimer", frames)
    expect("func_020358b8", "func_0203641c")
    call("Sound_ResetTimer")
    check("reset cue", word(timer), idle)
    check("reset frames", word(timer + 4), idle)
    check("idle timer", call("Sound_PollTimer"), 0)
    expect()
    for hook in hooks:
        cpu.hook_del(hook)


def check_frame_helpers(root, addresses, ntbg):
    """Run the frame poll with idle and populated queues, then exercise the individual helpers."""
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_map(0x027E0000, 0x4000)
    cpu.mem_map(0x02FFF000, 0x1000)
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_map(0x06800000, 0xA4000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    callback = 0x02310000
    compare = callback + 4
    buffer = callback + 0x100

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def call(name, *args, limit=20000):
        regs = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
        for reg, value in zip(regs, args):
            cpu.reg_write(reg, value)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        if len(args) == 5:
            store(0x023F0000, args[4])
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(addresses[name] | 1, RETURN, count=limit)
        check(name, cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    check_sound(cpu, addresses, call, store, word)
    comparisons = []

    def stub(uc, pc, size, name):
        result = 0
        if pc == compare:
            comparisons.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)))
            left = uc.mem_read(uc.reg_read(UC_ARM_REG_R0), 3)
            right = uc.mem_read(uc.reg_read(UC_ARM_REG_R1), 3)
            result = ((left > right) - (left < right)) & 0xFFFFFFFF
        elif pc == callback:
            calls.append(pc)
            result = response
        elif name in ("Display_RunNextTransfer", "Sound_Update", "OS_WaitVBlankIntr"):
            if name == "Display_RunNextTransfer":
                check("transfer cursor", uc.reg_read(UC_ARM_REG_R0), addresses["gFrameState"])
                check("texture count", uc.reg_read(UC_ARM_REG_R1), addresses["gFrameState"] + 4)
            calls.append(pc)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    idle_hooks = []
    for name in ("Sound_Update", "ScriptLoad_RunNext", "OS_WaitVBlankIntr",
                 "func_020019ec", "Overlay_GetModelState", "Display_RunNextTransfer"):
        address = addresses[name]
        hook = cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address)
        if name not in ("Sound_Update", "OS_WaitVBlankIntr"):
            idle_hooks.append(hook)
    for address in (callback, compare):
        cpu.hook_add(UC_HOOK_CODE, stub, begin=address, end=address)

    state = addresses["gGameState"]
    store(0x04000208, 1)
    for line, response in ((190, 1), (191, 1), (199, 2), (200, 1), (192, 0), (192, None)):
        calls = []
        store(0x04000210, 0xA0)
        slot = 0 if response is None else callback | 1
        call("Overlay_SetScanlineCallback", slot)
        check("poll slot", word(state + 0x10), slot)
        check("VBlank enabled", word(0x04000210), 0xA1)
        check("IME preserved", word(0x04000208), 1)
        store(0x04000004, line << 16)
        store(state + 0x28, 2)
        call("Game_ProcessFrameQueues")
        active = 191 <= line <= 199
        check("poll count", calls.count(callback), int(active and slot != 0))
        check("work count", calls.count(addresses["Display_RunNextTransfer"]), int(active and not response))
        check("transfer cursor", word(addresses["gFrameState"]), 51 if active and response else 0)

    masks = addresses["data_0213e264"]
    profile = addresses["gSaveProfile"]
    transfer = addresses["data_0213e244"]
    for name, slot, bank, saved in (
        ("Display_BeginTextureLoad", 4, 1, 0x14),
        ("Display_BeginTexturePaletteLoad", 5, 16, 0x0C),
    ):
        for line, pending in ((191, 3), (192, 3), (204, 3), (205, 0), (205, 3)):
            calls = []
            initial = [0] * 13
            initial[slot] = bank
            cpu.mem_write(masks, struct.pack("<13H", *initial))
            store(transfer + saved, 0)
            store(0x04000004, line << 16)
            store(profile + 4, 90)
            store(state + 0x14, 7)
            store(state + 0x28, pending)
            store(state + 0x2C, 8)
            store(state + 0x38, 9)
            call(name)
            sync = line < 192 or line > 204
            expected = [addresses["Sound_Update"], addresses["OS_WaitVBlankIntr"]] if sync else []
            if calls != expected:
                raise ValueError(f"{name} sync order at line {line}: {calls}")
            check("profile frames", word(profile + 4), 90 + pending if sync else 90)
            check("reset flag", word(state + 0x14), 0 if sync else 7)
            check("pending frames", word(state + 0x28), 0 if sync else pending)
            check("frame delta", word(state + 0x2C), (pending - 1) & 0xFFFFFFFF if sync else 8)
            check("update count", word(state + 0x38), 9 + sync)
            check("saved transfer bank", word(transfer + saved), bank)
            check("bank returned to LCDC", word(masks) & 0xFFFF, bank)

    # Verify each slot independently. Preserve LCDC bank B and ARM7 bank C.
    for index, bank in enumerate((0, 1, 1, 0, 1, 16, 1, 16, 32, 128, 8, 128, 256)):
        if not bank:
            continue
        initial = [2, 0, 0, 4] + [0] * 9
        initial[index] = bank
        cpu.mem_write(masks, struct.pack("<13H", *initial))
        call("Display_ResetBanksAndScroll")
        for i, mask in enumerate(struct.unpack("<13H", cpu.mem_read(masks, 26))):
            check(f"reset slot {index}, mask {i}", mask, {0: 2 | bank, 3: 4}.get(i, 0))
    for base in (0x04000000, 0x04001000):
        store(base, 0xC0000000)
        cpu.mem_write(base + 0x10, b"\xff" * 16)
    call("Display_ResetBanksAndScroll")
    for base in (0x04000000, 0x04001000):
        check("extended palettes", word(base) >> 30, 0)
        for i in range(4):
            check("scroll pair", word(base + 0x10 + 4 * i), 0)

    # On a miss the search returns count but records the last midpoint.
    key = buffer + 32
    rows = b"aaa" * 3 + b"ccc" + b"eee" * 2 + b"ggg"
    for data, value, result, index, probes in (
        (rows, b"aaa", 0, 0, [3, 1, 0]),
        (rows, b"ccc", 3, 3, [3, 2]),
        (rows, b"eee", 4, 4, [3, 5, 4, 3]),
        (rows, b"ggg", 6, 6, [3, 5, 6, 5]),
        (rows, b"000", 7, 0, [3, 1, 0]),
        (rows, b"bbb", 7, 2, [3, 1, 2]),
        (rows, b"ddd", 7, 4, [3, 5, 4]),
        (rows, b"zzz", 7, 6, [3, 5, 6]),
        (b"aaa", b"aaa", 0, 0, [0]),
        (b"aaa", b"bbb", 1, 0, [0]),
        (b"aaa" * 8, b"aaa", 0, 0, [3, 2, 1, 0]),
        (b"aaa" + b"bbb" * 7, b"bbb", 1, 1, [3, 2, 1, 0]),
    ):
        comparisons.clear()
        cpu.mem_write(buffer, data)
        cpu.mem_write(key, value)
        store(state + 0x24, 0xFFFFFFFF)
        check("sorted search", call("Array_FindFirst", key, buffer, len(data) // 3, 3, compare | 1), result)
        check("search index", word(state + 0x24), index)
        if comparisons != [(key, buffer + 3 * i) for i in probes]:
            raise SystemExit(f"sorted search for {value!r} in {data!r}: unexpected probes {comparisons}")
        if cpu.mem_read(buffer, len(data)) != data or cpu.mem_read(key, 3) != value:
            raise SystemExit("sorted search changed the key or records")

    for data, expected in ((b"", b""), (b"abc", b"abc"), (b"abcabcabcxyzabc", b"abcxyzabc")):
        cpu.mem_write(buffer - 1, b"!" + data + b"!")
        count = call("Array_RemoveAdjacentDuplicates", buffer, len(data) // 3, 3, compare | 1)
        check("unique runs", count, len(expected) // 3)
        if expected and cpu.mem_read(buffer, len(expected)) != expected:
            raise ValueError("adjacent duplicate removal changed record order")
        for guard in (buffer - 1, buffer + len(data)):
            check("record guard", cpu.mem_read(guard, 1)[0], ord("!"))
    for value in (0, 1, 0x80000000, 0x12345678, 0xFFFFFFFF):
        check("set bits", call("Bits_CountSet", value), value.bit_count())

    for hook in idle_hooks:
        cpu.hook_del(hook)
    check_frame_queues(cpu, addresses, call, store, word, buffer)
    check_display_transfers(cpu, addresses, call, store, word, buffer)
    check_gradients(cpu, call, store, word, buffer, masks, ntbg)
    check_touch(cpu, addresses, call, store, word, buffer)
    check_startup_callbacks(cpu, addresses, call, store, word)
    check_vblank_palette(cpu, addresses, call, store, word)
    check_profile_weights(cpu, addresses, call, store, buffer)
    check_duel_records(cpu, addresses, call, store)
    check_post_duel(cpu, addresses, call, store, word)
    check_game_init(cpu, addresses, call, store, word)
    check_lid(cpu, addresses, call, store, word)


# Each file has one or two (graphics offset, palette offset, layer and mode) targets.
# Only bits 0..4 of the layer word are initialized for all five nouse files.
LESSON_GRAPHICS = (
    ("cursor_2011", (0x10680, 0, 4)),
    ("hand_icon", (0x1EC00, 0x20, 4)),
    ("chain_circle_pal16", (0x14C00, 0x80, 4)),
    ("chain_number_pal16", (0x14E00, -1, 4)),
    ("atk_icon_pal16", (0x14600, 0xA0, 4)),
    ("affect_icon_2011", (0x15680, 0x800, 0x14), (-1, 0x1000, 0x10)),
    *((f"nouse{i + 1}", (0x3640 + i * 0x400, -1, 0x10)) for i in range(5)),
    ("duel_stage_part1_P", (0x6E80, 0xE00, 0x11)),
    ("duel_stage_part2_P", (0x8F80, 0x1000, 0x11)),
    ("duel_stage_phase1_P", (0xF2C0, 0x1200, 0x11)),
    ("phase_cursor", (0x11680, 0, 4)),
    ("btn_act_2011", (-1, 0, 0x14)),
    ("2011_btn_cancel", (0x1C00, 0xE00, 0x10)),
    ("2011_btn_chain", (0x2080, -1, 0x10)),
    ("2011_btn_select", (0x2A40, -1, 0x10)),
    ("shuffle_btn", (0x5240, 0x1200, 0x10)),
    ("next_btn", (0x5B40, 0, 0)),
    ("scroll_btn", (0x6440, 0, 0)),
    ("mini_num_obj", (-1, 0x160, 4)),
    ("Deck", (0xD800, 0xC0, 4)),
    ("card_frame48_back", (0x1A800, -1, 0x14)),
    ("card_frame128_nomal", (-1, 0xC00, 0x12)),
    ("pazzle_edit_result_wnd", (-1, 0x1600, 0x12), (-1, 0x1400, 0x12)),
    ("pazzle_edit_result_pal_def.5pl", (-1, 0x1800, 0x12), (-1, 0x1600, 0x12)),
    ("pazzle_edit_result_pal_on.5pl", (-1, 0x1A00, 0x12), (-1, 0x1800, 0x12)),
)
LESSON_BLOCKS = {**GRAPHICS_BLOCKS, "Display_LoadObject": b"OBJD"}


def lesson_graphics(files, buffer):
    """Predict dispatcher calls from the linked PAC and the stage 1 load targets."""
    for name, *targets in LESSON_GRAPHICS:
        path = "/Duel2D/" + (name if name.endswith(".5pl") else name + ".LZ5bg")
        raw = ntbg.decode(files[path.lower()])
        blocks = ntbg.blocks(raw)
        if buffer + len(raw) > 0x023E0000:
            raise ValueError(f"tutorial graphics would reach the test stack at {path}")
        yield "File_Load", path, buffer, raw
        for offset, palette, layer in targets:
            yield "Display_LoadGraphics", buffer, offset, palette, layer
            for tag, (payload, _) in blocks.items():
                if tag == b"DFPL" or (tag == b"PALT" and palette == -1):
                    continue
                yield tag, buffer + payload - ntbg.BLOCK.size
        yield "File_Free", buffer
        # Keep addresses distinct so a stale handle cannot pass the next check.
        buffer += (len(raw) + 3) & ~3


def start_graphics(files, buffer, language):
    """Both localized members are live before the first background dispatch."""
    for i in range(2):
        path = f"/duel2d/duel_start_#{i + 1}_2011.LZ5bg"
        raw = ntbg.decode(files[path.lower().replace("#", "jegfisk"[language])])
        if len(raw) > 0x4000:
            raise SystemExit(f"oversized duel start graphic {path}")
        yield "File_Load", path, buffer + i * 0x4000, raw
    for i in range(2):
        handle = buffer + i * 0x4000
        yield "Display_LoadGraphics", handle, 0x3000 + i * 0x6000, 0x200, 0x12 + i
        yield b"PALT", handle + 0x10
        yield b"BGDT", handle + 0x21C
        yield "File_Free", handle


def check_lesson_setup(cpu, addresses, index, call, word, events, files, heap, language):
    """Run stage 1 through the mode 9 loader and inspect its initial command queue."""
    game = addresses["gGameState"]
    state = addresses["data_ov003_022943f8"]
    tutorial = addresses["data_ov003_022985f4"]
    backgrounds = ("mini_num_bg", "mini_num_bg02", "icon_pal256", "mini_num_obj", "icon_pal16")
    paths = [f"/Duel2D/{name}.LZ5bg" for name in backgrounds]
    paths.append(f"tutorial/tuto_field_{index:02}.LZydq")
    if index < 18:
        paths.append(f"tutorial/tuto_cmd_{index:02}.LZbin")

    # Keep the stage's branches, path formatting, YDQ reader and command queue.
    # Keep the first graphics loader, BG0 controls and duel start.
    loader = "func_ov003_02141818"
    controls = "func_ov003_02179e8c"
    panel = addresses["data_ov003_02296df8"]
    colors = bytes(cpu.mem_read(addresses["gTextGrayPalette"], 32))
    start = "func_ov003_02168644"
    graphics = (
        "02194658", "0218c670", "0218cfc8", "0218347c", "0214ee48",
        "0215f9f0", "02169fd8", "0217eb80", "02171454", "02179e8c", "021536a8", "02143194",
    )
    graphics_calls = [f"func_ov003_{addr}" for addr in graphics]
    parser = "func_ov003_0219b550"
    stubs = [
        loader, *graphics_calls, parser, "func_ov003_0219d964", "func_ov003_02170f24",
        start, start, "func_ov003_02142444", "func_02034df4", "func_02035474",
    ]
    loaded = []
    calls = []
    transfers = lesson_graphics(files, heap + 0x20000)
    released = []
    target = None
    loading = False
    screen = 0x06000000
    guard = b"\xA5" * 0x40

    def transfer(kind):
        expected = next(transfers, None)
        if not expected or expected[0] != kind:
            raise SystemExit(f"tutorial {index} graphics: got {kind}, expected {expected and expected[0]}")
        return expected[1:]

    def stub(uc, pc, size, name):
        nonlocal loading, target, transfers
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name == start:
            check("duel start owner", arg, addresses["data_ov003_022956c4"])
            check("duel start state", uc.reg_read(UC_ARM_REG_R1), 2 + calls.count(start))
            check("duel start parameter", uc.reg_read(UC_ARM_REG_R2), 0)
            calls.append(name)
            if not loading:
                loading = True
                released.clear()
                transfers = start_graphics(files, heap + 0x20000, language)
            return
        if name == controls:
            check("duel controls owner", arg, panel)
            cpu.mem_write(0x05000240, guard + guard[:32])
            cpu.mem_write(panel + 0x98, b"\xA5" * 4)
            calls.append(name)
            return
        if name == loader:
            check("persistent graphics", len(loaded), 5)
            loading = True
            cpu.mem_write(screen, guard + bytes(0x7C0) + guard)
            calls.append(name)
            return
        if name == "Display_LoadGraphics":
            handle, offset, palette, layer = transfer(name)
            target = arg
            check("graphics handle", word(arg), handle)
            check("graphics offset", word(arg + 12), offset & 0xFFFFFFFF)
            check("palette offset", word(arg + 16) & 0xFFFF, palette & 0xFFFF)
            check("layer and mode", word(arg + 20) & 0x1F, layer)
            return
        if name in LESSON_BLOCKS:
            tag = LESSON_BLOCKS[name]
            (block,) = transfer(tag)
            check("graphics target", arg, target)
            check(f"{tag} block", uc.reg_read(UC_ARM_REG_R1), block)
        elif name == "File_Free":
            if loading:
                (handle,) = transfer(name)
                check("released graphic", arg, handle)
                released.append(("buffer", handle))
            return
        elif name == "File_Load":
            path = bytes(uc.mem_read(arg, 40)).split(b"\0", 1)[0].decode("ascii")
            check("tutorial alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("tutorial group", uc.reg_read(UC_ARM_REG_R2), 0)
            if loading:
                expected, result, raw = transfer(name)
                if path != expected:
                    raise SystemExit(f"tutorial {index} graphic {path}, expected {expected}")
                uc.mem_write(result, raw)
            else:
                i = len(loaded)
                if i >= len(paths) or path != paths[i]:
                    raise SystemExit(f"unexpected tutorial {index} file {i}: {path}")
                raw = lz.decompress(files[path.lower()])
                if len(raw) > 0x4000:
                    raise SystemExit(f"tutorial file too large for test buffer: {path}")
                result = heap + 0x1000 + i * 0x4000
                uc.mem_write(result, raw)
                loaded.append(result)
        elif name != "func_ov003_0219c99c":
            if name == graphics_calls[0]:
                loading = False
                if next(transfers, None) or events != released:
                    raise SystemExit(f"tutorial {index} incomplete graphics loads or releases")
                events.clear()
                check("tutorial BG0 control", word(0x04000008) & 0xFFFF, 0x2091)
                check("tutorial BG0 scroll", word(0x04000010), 0x80000)
                if cpu.mem_read(screen, 0x840) != guard + struct.pack("<H", 0x706F) * 992 + guard:
                    raise SystemExit(f"tutorial {index} BG0 map fill or bounds")
            calls.append(name)
            if name == parser:
                check("field pointer", arg, loaded[5])
                check("field still allocated", len(events), 0)
                return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in (
        "File_Load", "File_Free", "Display_LoadGraphics", *LESSON_BLOCKS,
        "func_ov003_0219c99c", *dict.fromkeys(stubs),
    ):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address))
    call(word(game), limit=3000000)
    for hook in hooks:
        cpu.hook_del(hook)
    if calls != stubs:
        raise SystemExit(f"tutorial {index} stage 1 calls: {calls}")
    if cpu.mem_read(0x05000240, 96) != guard[:32] + colors + guard[:32]:
        raise SystemExit(f"tutorial {index} control palette or bounds")
    for offset in (0x10, 0x48):
        if cpu.mem_read(panel + offset, 28) != b"\xff" * 28:
            raise SystemExit(f"tutorial {index} control sentinels at +{offset:#x}")
    for offset in (0x68, 0xA4):
        check("control sentinel", word(panel + offset), 0xFFFFFFFF)
    check("optional control disabled", word(panel + 0x98), 0)
    check("tutorial file count", len(loaded), len(paths))
    if next(transfers, None) or events != [("buffer", loaded[5]), *released]:
        raise SystemExit(f"tutorial {index} field and duel start transfers: {events}")
    events.clear()
    check("next duel stage", word(state), 2)
    check("duel timer", word(state + 4), 0)
    check("duel mode 9 setup", word(game + 0xBCC), 5)
    for i, ptr in enumerate(loaded[:5]):
        check("loaded tutorial graphic", word(state + 0x1A4 + 4 * i), ptr)
    commands = loaded[6] if index < 18 else 0
    check("tutorial state", word(tutorial) & 0xFFFF, 2)
    check("command buffer", word(tutorial + 4), commands)
    check("command cursor", word(tutorial + 8), commands)
    check("loaded lesson index", word(tutorial + 12) & 0xFFFF, index)
    check("tutorial sentinel", word(tutorial + 0x1C) & 0xFFFF, 0xFFFF)
    field = lz.decompress(files[paths[5].lower()])
    values = dict(line.split(b"=", 1) for line in field.splitlines() if b"=" in line)
    # The text reader selects 5 for End. No spelling selects phase 4.
    phase = {b"D": 0, b"S": 1, b"M": 2, b"B": 3, b"E": 5}[values[b"Phase"][:1]]
    check("starting phase", word(addresses["data_ov003_0229dd14"] + 0x48), phase)
    hands = []
    for player in range(2):
        lp = int(values[f"PlayerLP{player}".encode()])
        check("starting LP", word(addresses["data_ov003_0229ac94"] + 0xB3C * player), lp)
        # Use the indexed entries. Field 26 declares four but supplies five.
        prefix = f"CardInHand{player}_".encode()
        hands.append(sum(key.startswith(prefix) for key in values))

    expected = [(1, 0, 0, 0)]
    if index == 2:
        expected.extend([(0x43, 0x4004, 0xFAE, 0), (0x8043, 0x4005, 0xFD8, 0)])
    if index == 17:
        expected.extend([(0x35, 0x30B, 0xDAC, 1), (0x8035, 0x30B, 0xDAC, 1)])
    expected.extend([(0x56, 0xFFFF, hands[0], 0), (0x8056, 0xFFFF, hands[1], 0)])
    if index == 17:
        expected.extend([(0x43, 0x4014, 0xD48, 0), (0x8043, 0x4015, 0xD48, 0), (0x13, 0xD48, 1, 0)])
    elif index >= 20:
        expected.append((10 + phase, 0, 0, 0))
    check("queued command count", word(addresses["data_ov003_0229a360"] + 8), len(expected))
    queue = addresses["data_ov003_02299b68"]
    for i, record in enumerate(expected):
        if struct.unpack("<4H", cpu.mem_read(queue + i * 8, 8)) != record:
            raise SystemExit(f"tutorial {index} command {i}: {cpu.mem_read(queue + i * 8, 8).hex()}")
    # The field was freed immediately. The other buffers survive until stage 3.
    return loaded[:5] + loaded[6:]


def check_tutorial_duel(cpu, addresses, lesson, call, word, store, events, files,
                        replay_language=None, stylus=False):
    """Follow a menu selection through the duel dispatcher, with controlled stage results."""
    game = addresses["gGameState"]
    setup = addresses["gDuelSetup"]
    state = addresses["data_ov003_022943f8"]
    table = addresses["data_ov003_0228faa8"]
    entry = addresses["func_ov003_0214651c"]
    stages = ("func_ov003_02142ac4", "func_ov003_02144d40", "func_ov003_02145fc0", "func_ov003_021462a0")
    check("tutorial ID", word(game + 0x12B4), lesson << 16)
    check("tutorial mode", word(setup + 0x80), 9)
    index = lesson - (97 if lesson > 100 else 1)
    check("tutorial index", word(setup + 0x88), index)
    check("paired tutorial", word(setup + 0xBC), int(lesson in (16, 123)))
    check("duel return stage", word(setup + 0xA8), 3)
    check("initial duel stage", word(state), 0)
    check("initial duel timer", word(state + 4), 0)
    check("duel stage terminator", word(table + 16), 0)
    calls = []

    def stub(uc, pc, size, name):
        calls.append(name)
        if name in oam.INIT:
            return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def intercept(name):
        address = addresses[name]
        return cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address)

    for i, name in enumerate(stages):
        check(name, word(table + i * 4), addresses[name])
        hook = intercept(name)
        for result in (0, 2 if i % 2 == 0 else 1):
            calls.clear()
            store(state + 4, 17)
            call(word(game))
            if calls != [name]:
                raise SystemExit(f"tutorial {lesson} stage {i} called {calls}")
            check("duel dispatcher", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("next duel stage", word(state), i + int(result != 0))
            check("duel timer", word(state + 4), 0 if result else 17)
        cpu.hook_del(hook)
    call(word(game))
    check("null duel stage", cpu.reg_read(UC_ARM_REG_R0), 1)
    check("terminal duel index", word(state), 4)

    # Replay initialization without running the duel itself.
    store(state, 0)
    heap = 0x023A0000  # Above both resident overlays, below the test stack.
    allocations = []

    def allocate(uc, pc, size, data):
        check("duel buffer size", uc.reg_read(UC_ARM_REG_R0), 0x200)
        check("duel buffer alignment", uc.reg_read(UC_ARM_REG_R1), 4)
        check("duel buffer group", uc.reg_read(UC_ARM_REG_R2), 0)
        allocations.append(heap + len(allocations) * 0x200)
        uc.reg_write(UC_ARM_REG_R0, allocations[-1])
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    calls.clear()
    result = 0
    init_calls = (
        *oam.INIT, "func_02003264", "Font_SetLanguage",
        "Card_InitFiles", "Card_LoadWithCache", "Script_Init", "Script_SetOption",
        "Script_SetInitArg", "Script_SetInitArg", "Card_ClearNewFlags", "func_ov003_0214cbbc", "func_ov003_0214656c",
    )
    hooks = [intercept(name) for name in dict.fromkeys(init_calls)]
    alloc = addresses["Heap_Alloc"]
    hooks.append(cpu.hook_add(UC_HOOK_CODE, allocate, begin=alloc, end=alloc))
    cpu.mem_write(0x06800000, b"\xa5" * 0xA4000)
    cpu.mem_write(0x07000000, b"\xa5" * 0x800)
    cpu.mem_write(0x05000000, b"\xa5" * 0x800)
    call(entry, limit=500000)
    for hook in hooks:
        cpu.hook_del(hook)
    if tuple(calls) != init_calls:
        raise SystemExit(f"tutorial {lesson} initialization calls: {calls}")
    check("duel initialization", word(state), 1)
    check("duel active", word(game + 0x12A0), 1)
    check("duel VBlank", word(game + 4), addresses["func_ov003_021425d8"])
    check("duel allocations", len(allocations), 4)
    check("main duel planes", word(0x04000000) & 0xFF00, 0x1300)
    check("sub duel planes", word(0x04001000) & 0xFF00, 0x1000)
    masks = struct.unpack("<13H", cpu.mem_read(addresses["data_0213e264"], 26))
    if masks != (0, 1, 2, 0, 0, 0, 0, 16, 32, 4, 8, 128, 256):
        raise SystemExit(f"tutorial {lesson} VRAM banks: {masks}")
    if any(cpu.mem_read(0x06800000, 0xA4000)) or any(cpu.mem_read(0x05000000, 0x800)):
        raise SystemExit("duel VRAM or palettes not cleared")
    if cpu.mem_read(0x07000000, 0x800) != struct.pack("<I", 192) * 512:
        raise SystemExit("duel OAM reset")

    language = index % 7 if replay_language is None else replay_language
    allocations.extend(check_lesson_setup(cpu, addresses, index, call, word, events, files, heap, language))
    check_duel_start(cpu, addresses, call, word, files, events, store)

    check_lesson_frames(cpu, addresses, index, call, word, store, files, events, replay_language, stylus)
    for frame in range(1, 16):
        call(word(game))
        check("fade stage", word(state), 3)
        check("fade timer", word(state + 4), frame)
        for engine in (0x04000000, 0x04001000):
            check("duel fade", word(engine + 0x6C) & 0xFFFF, 0x8000 | frame)
    result = 0
    calls.clear()
    exit_calls = ("Script_Exit", "Card_FreeAll", "Font_Reset", "func_02033b5c", "func_02033b5c", "func_ov003_02143a34")
    hooks = [intercept(name) for name in dict.fromkeys(exit_calls)]
    tutorial = addresses["data_ov003_022985f4"] + 4
    call(word(game))
    for hook in hooks:
        cpu.hook_del(hook)
    if tuple(calls) != exit_calls:
        raise SystemExit(f"tutorial {lesson} cleanup calls: {calls}")
    if events != [("buffer", ptr) for ptr in allocations] + [("free",)]:
        raise SystemExit(f"tutorial {lesson} release sequence: {events}")
    events.clear()
    check("tutorial buffer released", word(tutorial), 0)
    for i in range(5):
        check("released tutorial graphic", word(state + 0x1A4 + 4 * i), 0)
    check("duel inactive", word(game + 0x12A0), 0)
    check("duel VBlank cleared", word(game + 4), 0)
    check("duel cleanup timer", word(state + 4), 16)
    check("duel cleanup return", cpu.reg_read(UC_ARM_REG_R0), 0)
    check("duel return callback", word(game), addresses["DuelSetup_Update"] | 1)
    for engine in (0x04000000, 0x04001000):
        check("duel brightness reset", word(engine + 0x6C) & 0xFFFF, 0)
    call(word(game))
    check("tutorial return", cpu.reg_read(UC_ARM_REG_R0), 1)
    check("tutorial return pending", word(addresses["gOverlayState"] + 32), 0)


def run(root: Path, filter_rom: Path | None = None, scan_filters: bool = False) -> None:
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    table = overlays(rom)
    archives = pac.nitrofs_files(rom)
    archive = archives["Data_arc_pac/logo.pac"]
    logo_files = {"/logo/" + name: data for name, data in pac.parse_pac(archive)}
    bin2 = {
        name: data
        for name, data in pac.parse_pac(archives["Data_arc_pac/bin2.pac"])
        if name.startswith(("game_indx_", "game_text_", "dlg_indx_", "dlg_text_"))
        or name in ("card_prop.bin", "card_intid.bin", "card_genre.bin")
    }
    members = {
        f"/{group.lower()}/{name}"
        for group in ("CharaMake", "Common", "MenuCommon")
        for name, _ in pac.parse_pac(archives[f"Data_arc_pac/{group}.pac"])
    }
    graphics = {
        f"/{group.lower()}/{name}": data
        for group in ("Common", "MainMenu")
        for name, data in pac.parse_pac(archives[f"Data_arc_pac/{group}.pac"])
        if name.endswith(".lz5bg")
    }
    filter_archive = archives["Data_arc_pac/bin.pac"]
    limits = dict(pac.parse_pac(filter_archive))["limit201009.bin"]
    duel_files = {
        "/duel2d/" + name: data
        for name, data in pac.parse_pac(archives["Data_arc_pac/duel2d.pac"])
        if name.endswith((".lz5bg", ".5pl")) or name.startswith("phase_btn")
    }
    duel_files.update({
        "/duel2d/effect2d/" + name: data
        for name, data in pac.parse_pac(archives["Data_arc_pac/duel2d/effect2d.pac"])
        if name.startswith(("effect001.", "effect027.", "effect028.", "ef_card1_2011.", "ef_card2_2011."))
    })
    # Keep only The World's 64 by 64 artwork for the opposing field effect.
    index = struct.unpack_from("<H", bin2["card_intid.bin"], (0x1DA5 - 0xD48) * 2)[0] & 0x3FFF
    check("The World artwork index", index, 0xAB0)
    card_files = dict(pac.parse_pac(archives["Data_arc_pac/card.pac"]))
    check_card_pictures(root, bin2, duel_files, card_files)
    check_card_preview(root, bin2, duel_files, card_files)
    pictures = card_files["card_5bg64x64.bin"]
    duel_files["/card/card_5bg64x64.bin"] = pictures[index * 0xB04:(index + 1) * 0xB04]
    del pictures, card_files
    duel_files.update({
        "tutorial/" + name: data
        for name, data in pac.parse_pac(archives["Data_arc_pac/tutorial.pac"])
        if name.startswith(("tuto_field_", "tuto_cmd_", "tuto_text_"))
    })
    duel_files.update({
        group.lower() + "/" + name: data
        for group in ("font", "LCFont")
        for name, data in pac.parse_pac(archives[f"Data_arc_pac/{group}.pac"])
        if name.endswith(".bin")
    })
    lp_bar = dict(pac.parse_pac(archives["Data_arc_pac/duel2d/MOBJ.pac"]))["lp_bar.lz5bg"]
    del rom, archives
    if filter_rom is not None:
        filter_archive = pac.nitrofs_files(filter_rom.read_bytes())["Data_arc_pac/bin.pac"]
    name_files = {
        "/bin/" + name: data
        for name, data in pac.parse_pac(filter_archive)
        if name in name_filter.MEMBERS
    }
    for suffix in name_filter.COUNTS:
        index, text = name_filter.filenames(suffix)
        name_filter.unpack(suffix, name_files["/bin/" + index], name_files["/bin/" + text])
    symbols = (root / "arm9.o.xMAP").read_text(encoding="utf-8", errors="replace")
    addresses = {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.(?:text|bss|data|rodata)\s+(\w+)\s",
            symbols,
            re.MULTILINE,
        )
    }
    check_heaps(root, addresses, table)
    check_byte_readers(root, addresses, table)
    check_link_duel(root, addresses, table)
    check_deck_limits(root, addresses, table, bin2, limits)
    check_save_variables(root, addresses)
    check_display_targets(root, addresses)
    check_portrait(root, addresses, table)
    check_duelist_colors(root, addresses, table, lz.decompress(lp_bar))
    check_displays(root, table, addresses)
    check_frame_loop(root, addresses)
    # Overlay 29 reads contact and both coordinates directly from gTouch.
    menu = (root / "build/arm9_ov029.bin").read_bytes()
    literal = addresses["func_ov029_021688fc"] + 0x22C - table["ov029"][1]
    check("overlay 29 touch pointer", struct.unpack_from("<I", menu, literal)[0], addresses["gTouch"])
    check_frame_helpers(root, addresses, lz.decompress(duel_files["/duel2d/duel2d_pc_dwa.lz5bg"]))
    check_duel_gradients(root, table, addresses, duel_files)
    state = addresses["gOverlayState"]
    current = addresses["gGameState"]
    check("duel setup offset", addresses["gDuelSetup"] - current, 0xB00)
    stage = addresses["gDuelSetup"] + 0x64
    stubs = {addresses[name]: name for name in STUBS}
    events = []
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_map(0x06000000, 0x80000)
    cpu.mem_map(0x06200000, 0x20000)
    cpu.mem_map(0x0641E000, 0x3000)  # Effect picture at 0x0641F000 with guards.
    cpu.mem_map(0x06608000, 0x1000)
    cpu.mem_map(0x06800000, 0xA4000)
    cpu.mem_map(0x07000000, 0x1000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())

    def load(module: str) -> None:
        start = table[module][1]
        data = (root / f"build/arm9_{module}.bin").read_bytes()
        check(module + " size", len(data), table[module][2])
        cpu.mem_write(start, data)
        cpu.mem_write(start + len(data), bytes(table[module][3]))
        # Successive modules can occupy the same memory. Discard translated blocks too.
        cpu.ctl_remove_cache(start, start + len(data))

    def word(address: int) -> int:
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address: int, value: int) -> None:
        cpu.mem_write(address, struct.pack("<I", value))

    def hook(uc, pc, size, user_data):
        name = stubs.get(pc)
        if name is None:
            return
        result = 1
        if name in STAGES or name in STAGES_13:
            events.append((name,))
            result = stage_result
        elif name == "File_Load":
            ptr = uc.reg_read(UC_ARM_REG_R0)
            path = bytes(uc.mem_read(ptr, 32)).split(b"\0", 1)[0].decode("ascii")
            check("file alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("file group", uc.reg_read(UC_ARM_REG_R2), 0)
            uc.mem_write(WORK_BUFFER, lz.decompress(logo_files[path.lower()]))
            events.append(("file", path))
            result = WORK_BUFFER
        elif name in GRAPHICS_BLOCKS:
            target = uc.reg_read(UC_ARM_REG_R0)
            block = uc.reg_read(UC_ARM_REG_R1)
            tag = GRAPHICS_BLOCKS[name]
            check("graphics block", word(block), int.from_bytes(tag, "little"))
            check("logo handle", word(target), WORK_BUFFER)
            check("logo defaults", word(target + 0x1C), 0x2020)
            for offset in (4, 8, 12, 16, 24, 32, 36):
                check("logo target field", word(target + offset), 0)
            events.append((tag, word(target + 0x14)))
        elif name == "File_Free":
            events.append(("release", uc.reg_read(UC_ARM_REG_R0)))
        elif name in LOGO_STUBS:
            result = results.get(name, 0)
            if name == "Display_SetPlaneBrightness":
                events.append(
                    (name, uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1))
                )
            elif name == "Startup_LoadLogoPair":
                events.append((name, uc.reg_read(UC_ARM_REG_R0)))
            elif name.startswith(("Card_", "Save_")):
                events.append((name,))
        elif name in STAGES_31 or name == AFTER_UPDATE:
            events.append((name, uc.reg_read(UC_ARM_REG_R0)))
            result = stage_result if name in STAGES_31 else int(stage_result != 1)
        elif name in (BEFORE_UPDATE, ON_EXIT_ONE):
            events.append((name,))
            if name == ON_EXIT_ONE:
                return  # Observe the real story reset even with controlled stage results.
        elif name == "Heap_Alloc":
            args = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
            events.append(("alloc", *(uc.reg_read(reg) for reg in args)))
            result = WORK_BUFFER
        elif name == UTILITY_FRAME:
            check("utility IME", word(0x04000208), 0)
            check("utility CPU mask", uc.reg_read(UC_ARM_REG_CPSR) & 0x80, 0x80)
            # The real validator and callback setter ran. End the loop after one frame.
            check("utility data", word(shared), addresses["data_ov006_021d33a0"])
            events.append(
                ("frame", word(utility + 4), word(utility) & 0xFF, word(utility + 8))
            )
            uc.mem_write(utility + 1, b"\x01")
        elif name == "Heap_Free":
            events.append(("buffer", uc.reg_read(UC_ARM_REG_R0)))
        elif name == "func_02036d28":
            events.append(("load", uc.reg_read(UC_ARM_REG_R0)))
        elif name == "FS_UnloadOverlay":
            events.append(("unload", uc.reg_read(UC_ARM_REG_R1)))
        elif name == "Heap_FreeTransitionGroups":
            events.append(("free",))
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def call(entry: int, *, limit=20000) -> None:
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.emu_start(entry, RETURN, count=limit)
        check(f"return from {entry:#x}", cpu.reg_read(UC_ARM_REG_PC), RETURN)

    def consume(first, second, callback, expected_events):
        check("request", word(state), first)
        check("second request", word(state + 4), second)
        check("pending", word(state + 32), 1)
        check("callback", word(state + 36), addresses[callback])
        call(addresses["Overlay_ApplyTransition"] | 1)
        if events != expected_events:
            raise SystemExit(f"loader events {events}, expected {expected_events}")
        events.clear()
        check("installed callback", word(current), addresses[callback])
        check("stage after callback change", word(stage), 0)
        check("first VBlank callback", word(current + 4), 0)
        check("pending after load", word(state + 32), 0)
        check("callback after load", word(state + 36), 0)
        call(addresses["Overlay_ApplyTransition"] | 1)
        if events:
            raise SystemExit(f"idle transition triggered {events}")

    dispatch = cpu.hook_add(UC_HOOK_CODE, hook)
    load("ov002")
    entry = word(0x02015FC8)
    check("main callback", entry, addresses["Startup_RunStages"])

    # Test the real IRQ mask writes against memory-backed IE and IME registers.
    setters = (
        "Overlay_SetVBlankCallback",
        "Overlay_SetSecondVBlankCallback",
        "Overlay_SetThirdVBlankCallback",
    )
    store(0x04000208, 1)
    store(0x04000210, 0xA0)
    for i, setter in enumerate(setters, 1):
        cpu.reg_write(UC_ARM_REG_R0, entry + 4 * i)
        call(addresses[setter] | 1)
        check(setter, word(current + 4 * i), entry + 4 * i)
        check("interrupt enable", word(0x04000210), 0xA1)
        check("master interrupt enable", word(0x04000208), 1)

    # Supply stage results without running graphics, file or save operations.
    for i, name in enumerate(STAGES):
        stubs[addresses[name]] = name
        for stage_result in (0, 1):
            store(current + 0x18, 123)
            call(entry)
            check("dispatcher result", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("startup clear", word(current + 0x18), 0)
            check("stage index", word(stage), i + stage_result)
            if events != [(name,)]:
                raise SystemExit(f"stage {i} called {events}")
            events.clear()
        del stubs[addresses[name]]

    # Run the actual string comparison and target initializer. Each path is
    # loaded, submitted and released before the other display is touched.
    for name in GRAPHICS_STUBS:
        stubs[addresses[name]] = name
    common = ("nintendo", "konamilogo256")
    extended = ("CESA_Attention", *common, "yuugilogo1_256")
    for region in (0, 1, 2, 3, 4):
        store(current + 0x30, region)
        for pair, sub in enumerate(extended if region in (0, 4) else common):
            cpu.reg_write(UC_ARM_REG_R0, pair)
            call(addresses["Startup_LoadLogoPair"])
            expected = []
            if pair == 3:
                expected.extend(
                    [
                        ("file", "/logo/yuugilogo2_256.LZ5bg"),
                        (b"PALT", 0),
                        (b"BGDT", 0),
                        ("release", WORK_BUFFER),
                    ]
                )
            expected.extend(
                [
                    ("file", f"/logo/{sub}.LZ5bg"),
                    (b"PALT", 5),
                    (b"BGDT", 5),
                    ("release", WORK_BUFFER),
                ]
            )
            if events != expected:
                raise SystemExit(
                    f"region {region} pair {pair} triggered {events}, expected {expected}"
                )
            events.clear()
    for name in GRAPHICS_STUBS:
        del stubs[addresses[name]]

    # Exercise the actual stage bodies separately, keeping file and display I/O isolated.
    for name in LOGO_STUBS:
        stubs[addresses[name]] = name
    results = {}
    logos = addresses["gStartupLogos"]
    update = addresses["Startup_UpdateLogos"]
    store(logos + 12, 0)
    shifts = addresses["sObjMappingShift"]
    store(shifts, 1)
    store(shifts + 4, 3)
    call(addresses["Startup_ShowLogos"])
    check("show logos", cpu.reg_read(UC_ARM_REG_R0), 1)
    check("main logo OBJ shift", word(shifts), 2)
    check("sub logo OBJ shift", word(shifts + 4), 2)
    if events != [("Startup_LoadLogoPair", 0)]:
        raise SystemExit(f"initial pair {events}")
    events.clear()
    for region, delay in ((0, 300), (1, 0)):
        store(current + 0x30, region)
        for frame, level in (
            (0, -16),
            (15, -8),
            (30, 0),
            (90 + delay, 0),
            (105 + delay, -8),
            (120 + delay, -16),
        ):
            store(logos + 8, frame)
            call(update)
            check("logo frame", word(logos + 8), frame + 1)
            if events != [
                ("Display_SetPlaneBrightness", i, level & 0xFFFFFFFF) for i in (0, 1)
            ]:
                raise SystemExit(f"frame {frame} brightness {events}")
            events.clear()
        call(update)
        check("next pair", word(logos + 12), 1)
        check("new pair frame", word(logos + 8), 1)
        if events != [("Startup_LoadLogoPair", 1)]:
            raise SystemExit(f"next pair {events}")
        events.clear()
        store(logos + 12, 0)

    snapshot = bytes(cpu.mem_read(0x02000000, table["ov001"][1] - 0x02000000))
    for profile, first, second, callback in (
        (0, 28, 31, "Overlay31_RunThreeStages"),
        (1, 7, 18, "func_ov018_0214e104"),
    ):
        results.update(func_02011b84=1, Save_HasProfile=profile)
        store(logos + 8, 121)
        store(logos + 12, 0)
        call(update)
        check("early return", cpu.reg_read(UC_ARM_REG_R0), 0)
        check("profile mode", word(current + 0x12B0), 0x3004 if profile else 0)
        check("profile flag", word(current + 0x12A8) >> 16, profile)
        expected = [
            ("Startup_LoadLogoPair", 1),
            ("Card_InitFiles",),
            ("Card_LoadAll",),
            ("Save_Load",),
            ("Card_SetFiles",),
            ("Card_FreeAll",),
            ("Save_HasProfile",),
        ]
        if events != expected:
            raise SystemExit(f"save path {events}")
        events.clear()
        consume(
            first,
            second,
            callback,
            [("free",), ("load", 1 if profile else 28), ("load", second)],
        )
        cpu.mem_write(0x02000000, snapshot)
    for name in LOGO_STUBS:
        del stubs[addresses[name]]

    # Stage 3 releases both display buffers before the null entry at index 4.
    buffers = addresses["sDisplayBuffers"]
    store(buffers, 0x02380000)
    store(buffers + 4, 0x02381000)
    call(entry)
    if events != [("buffer", 0x02380000), ("buffer", 0x02381000), ("free",)]:
        raise SystemExit(f"unexpected startup cleanup {events}")
    events.clear()
    check("terminal index", word(stage), 4)
    check("pending before terminator", word(state + 32), 0)
    call(entry)
    consume(16, 0xFFFFFFFF, "Overlay16_RequestOverlay31", [("free",), ("load", 16)])
    for i in (2, 3):
        check("remaining VBlank callback", word(current + 4 * i), entry + 4 * i)
    load("ov016")
    call(word(current))
    consume(
        31,
        28,
        "Overlay31_RunThreeStages",
        [("free",), ("unload", 16), ("load", 31), ("load", 28)],
    )
    load("ov031")
    load("ov028")
    dispatcher = word(current)
    snapshot = bytes(cpu.mem_read(0x02000000, table["ov001"][1] - 0x02000000))
    check_labels(cpu, addresses, call, word, store)
    cpu.mem_write(0x02000000, snapshot)
    load("ov031")
    for profile in (0, 1):
        for extra in (0, 1):
            for stylus in (False, True):
                check_title(cpu, addresses, call, word, store, profile, extra, stylus)
                consume(
                    6,
                    1,
                    "func_ov006_0219155c",
                    [
                        ("free",),
                        ("unload", 31),
                        ("unload", 28),
                        ("load", 6),
                        ("load", 0),
                    ],
                )
                cpu.mem_write(0x02000000, snapshot)
                load("ov031")
                load("ov028")

    for language in range(7):
        for extra, selection in ((0, 0), (1, 0), (1, 1)):
            for stylus in (False, True):
                if selection == 1:
                    ExWarning(language, graphics, bin2, events).run(cpu, addresses, call, word, store, stylus)
                    consume(
                        7, 18, "func_ov018_0214e104",
                        [("free",), ("unload", 31), ("unload", 28), ("load", 1), ("load", 18)],
                    )
                else:
                    warning = TitleWarning(language, graphics, bin2)
                    check_title(cpu, addresses, call, word, store, 1, extra, stylus, selection, warning=warning)
                cpu.mem_write(0x02000000, snapshot)
                load("ov031")
                load("ov028")

    def consume_setup():
        consume(
            7,
            18,
            "func_ov018_0214e104",
            [("free",), ("unload", 1), ("unload", 13), ("load", 1), ("load", 18)],
        )
        load("ov001")

    for stylus in (False, True):
        check_title(cpu, addresses, call, word, store, 0, 0, stylus, selection=0)
        consume(
            7,
            13,
            "func_ov013_0214cef4",
            [("free",), ("unload", 31), ("unload", 28), ("load", 1), ("load", 13)],
        )
        load("ov001")
        load("ov013")
        setup = addresses["data_ov013_02154104"]
        check("initial setup stage", word(setup), 0)
        check("initial setup substage", word(setup + 4), 0)
        if not stylus:
            handoff = check_country(cpu, addresses, members, bin2, name_files, scan_filters)
        for i, name in enumerate(STAGES_13):
            stubs[addresses[name]] = name
            store(setup + 4, 123)
            # Unlike the title dispatcher, any nonzero result advances here.
            for stage_result in (0, 2 if stylus else 1):
                call(word(current))
                if events != [(name,)]:
                    raise SystemExit(
                        f"setup stage {i} called {events}, expected {name}"
                    )
                events.clear()
                check("setup return", cpu.reg_read(UC_ARM_REG_R0), 0)
                check("setup stage", word(setup), i + bool(stage_result))
                check("setup substage", word(setup + 4), 0 if stage_result else 123)
                check("premature setup request", word(state + 32), 0)
            del stubs[addresses[name]]
        call(word(current))
        consume_setup()
        for setup_flag in (0, 1):
            load("ov018")
            check_overlay18(cpu, addresses, call, word, store, setup_flag)
        if not stylus:
            # Replay the request from the actual setup stages, including the edited profile.
            cpu.mem_write(0x02000000, handoff)
            consume_setup()
            load("ov018")
            exits, lessons = check_overlay18_menu(cpu, addresses, bin2, graphics, len(snapshot))
            destinations = ((31, "func_ov031_0215f568", 0x1000), (35, "func_ov035_021650c8", 0x8000))
            profile_start = addresses["gSaveProfile"] + 12
            identity = cpu.mem_read(profile_start, 0x70)
            for ram, (module, callback, action) in zip(exits, destinations, strict=True):
                cpu.mem_write(0x02000000, ram)
                consume(
                    module, 28, callback,
                    [("free",), ("unload", 1), ("unload", 18), ("load", module), ("load", 28)],
                )
                check("resident destination", word(state + 16), module)
                check("resident companion", word(state + 20), 28)
                check("preserved menu action", word(current + 0x12B0), action)
                load(f"ov{module:03}")
                load("ov028")
                if cpu.mem_read(profile_start, 0x70) != identity:
                    raise SystemExit(f"overlay {module} lost the setup profile")
                check_menu_destination(cpu, addresses, module, call, consume, word, store)
            cpu.mem_map(0x01FF8000, 0x8000)
            cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
            # The stub set stays fixed here. Keep Python out of the glyph loops.
            cpu.hook_del(dispatch)
            targets = [cpu.hook_add(UC_HOOK_CODE, hook, begin=a, end=a) for a in stubs]
            # Run the phase input code before lesson frames install their update stubs.
            # Each lesson restores its own menu snapshot and reloads the duel overlays.
            display = bytes(cpu.mem_read(0x04000000, 0x2000))
            load("ov003")
            store(current + 0xB80, 9)
            buttons = PhaseButtons(cpu, addresses, word, store, call)
            check_duel_loader(cpu, addresses, word, store, load)
            # Share the registered file tables, but keep the field commands
            # and animation state out of the following phase input replay.
            check_field_lists(buttons, duel_files, events, table["ov003"], bin2["card_intid.bin"])
            buttons.load(duel_files, events)
            buttons.check_input(table["ov003"], bin2, tutorial_panel, duel_files, events)
            cpu.mem_write(0x04000000, display)
            cpu.ctl_flush_tb()
            cases = [(lesson, None, False) for lesson in lessons]
            # Replay the first lesson from the menu snapshot for each translation of message 20.
            cases.extend((1, language, stylus) for language in range(7) for stylus in (False, True))
            # Lesson 11 (file 10) also has a dialogue with the card state icon.
            cases.extend((11, language, False) for language in range(7))
            for lesson, replay_language, stylus in cases:
                ram = lessons[lesson]
                cpu.mem_write(0x02000000, ram)
                consume(
                    2, 4, "func_ov003_0214651c",
                    [("free",), ("unload", 1), ("unload", 18), ("load", 3), ("load", 5)],
                )
                check("resident duel", word(state + 16), 3)
                check("resident duel companion", word(state + 20), 5)
                load("ov003")
                load("ov005")
                if cpu.mem_read(profile_start, 0x70) != identity:
                    raise SystemExit(f"tutorial {lesson} lost the setup profile")
                check_tutorial_duel(cpu, addresses, lesson, call, word, store, events, duel_files,
                                    replay_language, stylus)
            for target in targets:
                cpu.hook_del(target)
            cpu.hook_add(UC_HOOK_CODE, hook)
            cpu.mem_unmap(0x01FF8000, 0x8000)
        cpu.mem_write(0x02000000, snapshot)
        load("ov031")
        load("ov028")

    for name in STUBS_31:
        stubs[addresses[name]] = name
    flag = addresses["data_ov028_0215c64c"]
    context = addresses["data_ov031_021caf8c"]
    route = addresses["data_ov031_021cab4c"] + 0x10
    cleared = addresses["data_020b8f3c"]

    def dispatch(index, expected):
        store(flag, 123)
        call(word(current), limit=150000 if (ON_EXIT_ONE,) in expected else 20000)
        check("overlay 31 return", cpu.reg_read(UC_ARM_REG_R0), 0)
        check("overlay 28 flag", word(flag), 0)
        check("overlay 31 stage", word(stage), index + int(stage_result == 1))
        if events != expected:
            raise SystemExit(
                f"overlay 31 stage {index} called {events}, expected {expected}"
            )
        events.clear()

    # Stage 1 must use the middle call's result even when the last call disagrees.
    for i, name in enumerate(STAGES_31):
        expected = [(name, context)]
        if i == 1:
            expected = [(BEFORE_UPDATE,), *expected, (AFTER_UPDATE, context)]
        results = (0, 2, 1) if i < 2 else (0, 2)
        for stage_result in results:
            dispatch(i, expected)
            check("premature request", word(state + 32), 0)

    # Replay the last step from the same main RAM for each jump table entry.
    # Request indices 7, 6 and 1 map to physical overlays 1, 6 and 0.
    snapshot = bytes(cpu.mem_read(0x02000000, table["ov001"][1] - 0x02000000))
    exits = (
        (7, 13, "func_ov013_0214cef4", 1, 13),
        (7, 18, "func_ov018_0214e104", 1, 18),
        (7, 18, "func_ov018_0214e104", 1, 18),
        (6, 1, "func_ov006_0219155c", 6, 0),
    )
    stage_result = 1
    store(route, len(exits))
    store(cleared, 123)
    dispatch(2, [(STAGES_31[2], context)])
    check("unknown route pending", word(state + 32), 0)
    check("unknown route preserves field", word(cleared), 123)
    for value, (first, second, callback, load_a, load_b) in enumerate(exits):
        cpu.mem_write(0x02000000, snapshot)
        store(route, value)
        store(cleared, 123)
        expected = [(STAGES_31[2], context)]
        if value == 1:
            expected.append((ON_EXIT_ONE,))
        # Continue requests the same overlays as EX without resetting either section.
        if value == 2:
            saved = [(addresses[name], bytes([0xA5]) * size)
                     for name, size in (("gStorySave", 0x4AC), ("gSaveProfile", 0x3338))]
            for base, data in saved:
                cpu.mem_write(base, data)
        dispatch(2, expected)
        if value == 2 and any(cpu.mem_read(base, len(data)) != data for base, data in saved):
            raise SystemExit("Continue changed the synthetic save")
        check("exit clear", word(cleared), 0)
        consume(
            first,
            second,
            callback,
            [
                ("free",),
                ("unload", 31),
                ("unload", 28),
                ("load", load_a),
                ("load", load_b),
            ],
        )

    # Exit 3 replaces both modules. Do not intercept stale code in shared RAM.
    for name in STUBS_31:
        del stubs[addresses[name]]
    for name in STUBS_6:
        stubs[addresses[name]] = name
    load("ov006")
    load("ov000")
    cpu.mem_map(0x027E0000, 0x4000)
    utility = addresses["data_ov006_0225b7cc"]
    shared = addresses["data_020ac2b4"]
    language = addresses["gSaveProfile"] + 0x2438
    # Invalid arguments must return -1 before reaching the frame callback.
    for code, flags in ((7, 0), (0xFFFFFFFF, 0), (1, 2), (1, 32), (1, 16), (0, 0)):
        cpu.reg_write(UC_ARM_REG_R0, WORK_BUFFER)
        cpu.reg_write(UC_ARM_REG_R1, code)
        cpu.reg_write(UC_ARM_REG_R2, flags)
        call(addresses["func_ov006_021b1884"] | 1)
        check("invalid utility arguments", cpu.reg_read(UC_ARM_REG_R0), 0xFFFFFFFF)
        if events:
            raise SystemExit(f"invalid utility arguments triggered {events}")

    previous_data = 0x02350000
    store(shared, previous_data)
    snapshot = bytes(cpu.mem_read(0x02000000, table["ov001"][1] - 0x02000000))
    for region in (0, 1, 2):
        for saved, mapped in enumerate((0, 1, 3, 2, 4, 5, 6, 1)):
            cpu.mem_write(0x02000000, snapshot)
            store(current + 0x30, region)
            profile_bits = 0xFFFFF8FF | (saved << 8)
            store(language, profile_bits)
            cpu.mem_write(utility, bytes(16))
            cpu.mem_write(0x05000400, b"\xa5" * 1024)
            store(0x04001000, 0xFF00)
            store(0x04000208, 1)
            store(0x04000210, 0xA0)
            store(addresses["data_027e00c4"], 0)
            for base in (0x04000000, 0x04001000):
                store(base + 0x6C, 0)
            call(word(current))
            check("overlay 6 return", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("restored IME", word(0x04000208), 1)
            check("restored IE", word(0x04000210), 0x400A1)
            check("restored CPU mask", cpu.reg_read(UC_ARM_REG_CPSR) & 0x80, 0)
            check("restored VBlank", word(addresses["data_027e00c4"]), addresses["Game_HandleVBlank"] | 1)
            check("restored data", word(shared), previous_data)
            check("saved language", word(language), profile_bits)
            check("sub display", word(0x04001000) & 0x1FF00, 0x10000)
            for base in (0x04000000, 0x04001000):
                check("master brightness", word(base + 0x6C) & 0xFFFF, 0x4010)
            if any(cpu.mem_read(0x05000400, 1024)):
                raise SystemExit("overlay 6 did not clear the sub palette")
            consume(
                28,
                31,
                "Overlay31_RunThreeStages",
                [
                    ("alloc", 0x40000, 32, 0),
                    ("frame", WORK_BUFFER, mapped, 16 if mapped == 0 else 0),
                    ("buffer", WORK_BUFFER),
                    ("free",),
                    ("unload", 6),
                    ("unload", 0),
                    ("load", 28),
                    ("load", 31),
                ],
            )
    for name in STUBS_6:
        del stubs[addresses[name]]
    load("ov028")
    load("ov031")
    for name in STUBS_31:
        stubs[addresses[name]] = name
    dispatch(0, [(STAGES_31[0], context)])

    # A null callback must leave the current one installed. Check the physical
    # IDs passed to the loader independently of the request indices.
    physical = [2, 0, 3, 4, 5, 7, 6, 1, *range(8, 50)]
    physical[21], physical[22] = 22, 21
    installed = word(current)
    for index, module in enumerate(physical):
        previous = [word(state + 16), word(state + 20)]
        cpu.reg_write(UC_ARM_REG_R0, index)
        cpu.reg_write(UC_ARM_REG_R1, 0xFFFFFFFF)
        cpu.reg_write(UC_ARM_REG_R2, 0)
        call(addresses["Overlay_RequestTransition"] | 1)
        call(addresses["Overlay_ApplyTransition"] | 1)
        expected = [("free",)]
        expected.extend(("unload", old) for old in previous if old != 0xFFFFFFFF)
        expected.append(("load", module))
        if events != expected:
            raise SystemExit(f"index {index} triggered {events}, expected {expected}")
        events.clear()
        check("loaded module", word(state + 16), module)
        check("no second module", word(state + 20), 0xFFFFFFFF)
        check("consumed request", word(state + 32), 0)
        check("preserved callback", word(current), installed)
    print(
        f"{root} OK: IRQ setup, VBlank dispatch, lid handling, heap callbacks, duel records, 10 post-duel cases, "
        "deck limits and paired checks, 80 save variables and 1530 flags, "
        "display targets and OBJ shifts, sound initialization and timer, "
        "frame poll, transfer queue, "
        "GX copies, gradients, bank reset, arrays, "
        "displays, sprite order and affine slots, touch sampling and tap history, windows, fades, Flash paths, "
        f"frame queue drain and expiry, 2 -> 16 -> (31, 28) at {dispatcher:#010x}, title keys/touch, "
        "New Game and New Game EX warnings in 7 languages, EX story reset, four exits, "
        "New Game via (1, 13) -> (1, 18), 42 countries, 8 region lists, "
        "gender, name, appearance, menu dialogs, collection threshold, 34 submenu actions, "
        "20 frame loop cases, 25 tutorial fields and queues, 29 setup and 2 start graphics per lesson, "
        "18 dialogue exits and follow-ups, page turns, cursors and card state icons in 7 languages, "
        "both OAM managers and uploads, duel timer sprites, BG0 controls, duel rotations and side markers, "
        "duel file tables, phase button assets, hit tests, animations, 17 input cases, phase playback and banners, "
        "localized draw icons, English fallback and deck masks, "
        "response windows in 7 languages, field inspection and playback, both passes after the banner, "
        "response scans, "
        "battle queries, turn banners in 7 languages, "
        "181 turn table entries, "
        "deck taps, draw transfers, empty decks, "
        "localized draw and effect responses, field effect animation and resolution, "
        "chain selection and number tiles, field lists and mode 7 effects through completion, "
        "polls 23/24/26/28 across 52 records, moves, swaps, turns and field OAM, "
        "card backs, thumbnail cache and face-up indicators, "
        "hand previews, script queue replacement and both palette fades, "
        "Standby and Main Phase 1 requests, "
        "duel start animation, duel cleanup, "
        "14 routes in 31, 0xA81 deck selection, 0xA82, 72 profile weight cases, portrait orientation and loads, "
        "appearance colors and LP bar gradients, "
        "13 post-duel modes and 49 deck pairs, 35 -> 18, "
        "24 returns via (6, 0) -> (28, 31), 50 indices"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="BYYP build directories")
    parser.add_argument("--filter-rom", type=Path, help="read the four name filter files from this ROM")
    parser.add_argument("--scan-filters", action="store_true", help="probe every name filter row that fits the validator")
    args = parser.parse_args()
    for link in args.links:
        run(link, args.filter_rom, args.scan_filters)
