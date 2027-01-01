"""Replay peer list input, card offers and the first reward in memory."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_download_results import cartridge
from check_peer_import import load_overlay
from check_shift import destination, overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

VIEW = ARGUMENT + 0x8000
EVENT = ARGUMENT + 0x4000
CONTEXT = ARGUMENT + 0x4100
SIZE = 0x2100


def check_start(save):
    cpu = save.cpu
    exchange = ARGUMENT + 0x1000
    cpu.mem_write(VIEW, bytes(SIZE))
    save.store(VIEW + 0x2078, exchange)
    save.store(exchange + 4, 1)
    payload = struct.pack("<I", 1) + bytes(range(4, 48))
    cpu.mem_write(save.addr["gPeerProfiles"], payload)
    save.call("PeerList_Init", VIEW, thumb=False)
    cpu.mem_write(VIEW + 0x2088, b"\xa5" * 16)
    expect("begin", save.call("PeerList_BeginEvents", VIEW, thumb=False), 1)
    expect("count", save.word(VIEW + 0x1904), 1)
    expect("head", save.word(VIEW + 0x190C), VIEW + 0x1914)
    expect("profile", cpu.mem_read(VIEW + 0x1914, 48), payload)
    steps = struct.pack("<4I", save.addr["func_ov006_0215f46c"], 0, 0, 0)
    expect("callbacks", cpu.mem_read(VIEW + 0x2088, 16), steps)


def check_view(save):
    """Check the link indicator and both update destinations without rendering."""
    cpu, addr = save.cpu, save.addr
    reward = ARGUMENT + 0x5020
    trace = []

    def observe(cpu, pc, size, name):
        if name == "Link_GetLevel":
            cpu.reg_write(ARGS[0], level & 0xFFFFFFFF)
        elif name == "func_ov006_02152e7c":
            args = tuple(cpu.reg_read(reg) for reg in ARGS)
            trace.append(args + struct.unpack("<5I", cpu.mem_read(cpu.reg_read(UC_ARM_REG_SP), 20)))
        else:
            trace.append((name, cpu.reg_read(ARGS[0])))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    with ExitStack() as ui:
        for name in ("Link_GetLevel", "func_ov006_02152e7c", "func_ov006_0218f690", "func_ov006_0218f8cc"):
            address = addr[name] & ~1
            ui.callback(cpu.hook_del, cpu.hook_add(UC_HOOK_CODE, observe, name, begin=address, end=address))
        for mode, level, frame, tile in ((0, -1, 0, 0), (0, 2, 127, 4), (1, 2, 128, 5)):
            trace.clear()
            cpu.mem_write(reward + 0x2C, bytes([mode]))
            save.store(reward + 0xE58, frame)
            save.call("PeerReward_UpdateView", reward, thumb=False)
            handler = "func_ov006_0218f690" if mode else "func_ov006_0218f8cc"
            expect("view route", trace, [(reward, 4, 240, 0, 0, tile, 0x40000000, 1, 0), (handler, reward)])


def check_pages(save):
    """Distinguish a page request from a press that only highlights the prompt."""
    cpu, addr = save.cpu, save.addr
    parent = ARGUMENT + 0x5000
    panel = addr["sCardInfoPanel"]
    keys = addr["data_ov006_021d4ca4"]
    advances = []

    def advance(cpu, pc, size, data):
        advances.append(pc)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    target = addr["CardInfo_AdvancePage"] & ~1
    with ExitStack() as ui:
        ui.callback(cpu.hook_del, cpu.hook_add(UC_HOOK_CODE, advance, begin=target, end=target))
        for first, second, button, prompt, pressed, next_page in (
            (5, 0, 0, 1, 1, 1),
            (0, 5, 0, 1, 1, 0),
            (0, 0, 0x800, 1, 1, 1),
            (0, 0, 1, 1, 0, 0),
            (5, 0, 0x800, 0, 0, 0),
        ):
            advances.clear()
            cpu.mem_write(parent, bytes(0xEA0))
            cpu.mem_write(parent + 0xE84, bytes((first, second)))
            cpu.mem_write(parent + 0x134, b"\xff")
            save.store(keys, button)
            save.store(panel, 1)
            save.store(panel + 0x34, 1)
            save.store(panel + 0x1C, prompt)
            save.call("PeerRewardScene_CheckClose", parent, thumb=False)
            expect("page press", cpu.mem_read(parent + 0x134, 1)[0], pressed)
            expect("page request", len(advances), next_page)
            expect("page inputs", cpu.mem_read(parent + 0xE84, 2), bytes(2) if pressed else bytes((first, second)))
    save.store(keys, 0)
    save.store(panel, 0)
    save.store(panel + 0x34, 0)
    save.store(panel + 0x1C, 0)


def check_dialog(save, calls, reward, flash_ticks, *, shared=False, mode=3, before_idle=None):
    """Advance the actual dialog separately from the card and scene updates."""
    cpu, addr = save.cpu, save.addr
    dialog = addr["data_ov006_02258f6c"]
    buttons = addr["gDuelSetup"] + 0x54

    def step(keys=0):
        cpu.mem_write(buttons, struct.pack("<H", keys))
        if shared:
            save.call("LinkDialog_Update", dialog, thumb=False)
        else:
            save.call("func_ov006_0218fbf8", reward, thumb=False)

    def state(label, phase, timer):
        expect(label, (save.word(dialog + 0x2C), save.word(dialog + 0x44)), (phase, timer))

    calls.clear()
    expect("dialog mode", cpu.mem_read(dialog + 0x4E, 2), struct.pack("<H", mode))
    state("open", 1, 0)
    for i in range(1, 9):
        step()
        state("slide in", 1 if i < 8 else 2, i)
    step(0x40)
    state("up ignored", 2, 8)
    expect("no confirmation yet", calls, [])
    step(1 if shared or mode == 5 else 2)
    expect("confirmation sound", calls, sound(74))
    state("start flash", 2, 8 + flash_ticks)
    for left in reversed(range(flash_ticks)):
        step()
        state("flash countdown", 2 if left else 3, 8 + left)
    for left in range(7, 0, -1):
        step()
        state("slide out", 3, left)
    if before_idle:
        before_idle()
    step()
    state("idle", 0, 0)
    expect("one confirmation", calls, sound(74))
    calls.clear()


def check_dialog_input(save, calls, choice_ticks):
    """Supply touch samples to the actual input reader, with each layout opened by the game."""
    cpu, addr = save.cpu, save.addr
    dialog, touch = addr["data_ov006_02258f6c"], addr["gTouch"]
    buttons = addr["gDuelSetup"] + 0x54
    old_touch = bytes(cpu.mem_read(touch, 0x3C))

    def step(keys=0):
        calls.clear()
        cpu.mem_write(buttons, struct.pack("<H", keys))
        return save.call("LinkDialog_Update", dialog, thumb=False)

    def verify(label, pressed, choice, cue=None, delay=0, phase=2):
        actual = tuple(save.word(dialog + i) for i in (0x2C, 0x30, 0x34, 0x44))
        expect(label, actual, (phase, pressed, choice, 8 + delay))
        expect(label + " cue", calls, [] if cue is None else sound(cue))

    for mode, width in ((3, 42), (4, 64), (5, 42)):
        cpu.mem_write(touch, bytes(0x3C))
        save.call("LinkDialog_Show", dialog, ARGUMENT, mode, thumb=False)
        for _ in range(8):
            expect("opening", step(), 0)
        expect("button width", save.word(dialog + 0x38), width)
        top = (192 - save.word(dialog + 0x3C)) // 2 - 6 + save.word(dialog + 0x40)
        active = bytes(cpu.mem_read(dialog + 0x2C, 0x24))
        delay = choice_ticks if mode == 5 else 32
        for index, left in enumerate((43, 171) if mode == 5 else ((256 - width) // 2,)):
            for x, y, inside in (
                (left, top, True), (left + width - 1, top + 23, True),
                (left - 1, top, False), (left + width, top, False),
                (left, top - 1, False), (left, top + 24, False),
            ):
                label = f"mode {mode}, touch ({x}, {y})"
                cpu.mem_write(dialog + 0x2C, active)
                initial = 1 - index if mode == 5 else 0
                save.store(dialog + 0x34, initial)
                save.store(dialog + 0x30, 1)
                # The last release was outside. Only mode 5 follows a held stylus.
                cpu.mem_write(touch, bytes(0x3C))
                cpu.mem_write(touch, struct.pack("<II", x, y))
                save.store(touch + 0x24, 1)
                save.store(touch + 0x28, 1)
                step()
                selected = index if inside else initial
                verify(label + " held", int(mode == 5 and inside), selected)
                cpu.mem_write(touch + 0x18, struct.pack("<II", x, y))
                save.store(touch + 0x24, 0)
                save.store(touch + 0x28, 0)
                save.store(touch + 0x30, 1)
                step()
                cue = (78 if index else 74) if inside else None
                verify(label + " released", int(inside), selected, cue, delay if inside else 0)

        cpu.mem_write(dialog + 0x2C, active)
        cpu.mem_write(touch, bytes(0x3C))
        if mode == 5:
            step(0x10)
            verify("right", 0, 1, 73)
            step(0x20)
            verify("left", 0, 0, 73)
            step(3)
            verify("A before B", 0, 0, 74, delay)
            cpu.mem_write(dialog + 0x2C, active)
            step(0x10)
            step(1)
            verify("confirm second choice", 0, 1, 78, delay)
        elif mode == 4:
            step(1)
            verify("ignore A", 0, 0)
            step(2)
            verify("back", 0, 0, 76, delay)
        else:
            step(2)
            verify("acknowledge", 0, 0, 74, delay)
        for left in reversed(range(8 + delay)):
            expect("closed only on last tick", step(), int(left == 0))
            expect("remaining ticks", save.word(dialog + 0x44), left)
            expect("no repeated cue", calls, [])
    cpu.mem_write(touch, old_touch)


def check_reward(save, calls, ids, quantity, owned, close_tick, flash_ticks, choice_ticks, *, persist=False):
    """Run the session 17 handoff and advance the reward screen with A."""
    cpu, addr = save.cpu, save.addr
    parent = ARGUMENT + 0x5000
    reward = parent + 0x20
    pending = addr["data_020b8cd8"]
    cursor = addr["data_ov006_02258f5c"]
    buttons = addr["gDuelSetup"] + 0x54
    overlay = addr["gOverlayState"]
    save.store(addr["gOverlayContext"], ARGUMENT + 0x7000)
    save.store(overlay + 0x20, 0)
    expect("leave list", save.call("func_ov006_0215e564", VIEW, thumb=False), 1)
    expect("overlay request", tuple(save.word(overlay + i) for i in (0, 4, 0x20, 0x24)),
           (6, 1, 1, addr["func_ov006_02152090"]))

    dialog = addr["data_ov006_02258f6c"]
    graphics = {"G2S_GetBG0CharPtr": 0x02340000, "G2S_GetBG0ScrPtr": 0x02345000, "G2S_GetBG1ScrPtr": 0x02346000}

    def skip(cpu, pc, size, name):
        cpu.reg_write(ARGS[0], graphics.get(name, 0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def tick(pressed=0):
        cpu.mem_write(buttons, struct.pack("<H", pressed))
        save.call("PeerReward_UpdateView", reward, thumb=False)

    with ExitStack() as ui:
        for name in ("func_ov006_02190550", "TextPage_Init", "Display_GetCharBase", "GameText_Get",
                     "Card_GetName", "OS_SPrintf", "File_Load", "File_Free", "Display_LoadGraphics",
                     "TextPage_DrawOutlined", "Touch_Init", "func_ov006_021530e8", "func_ov006_021926b4", *graphics,
                     "func_ov006_02190a94", "CardInfo_HasPagePrompt", "func_ov006_02152a7c", "func_ov006_0218f4e8",
                     "Card_InitFiles", "Card_LoadAll", "GameText_Load", "Link_GetLevel", "func_ov006_02152e7c"):
            address = addr[name] & ~1
            ui.callback(cpu.hook_del, cpu.hook_add(UC_HOOK_CODE, skip, name, begin=address, end=address))
        # Supply storage for the overlay constructor and keep the bound card database.
        cpu.mem_write(parent, bytes(0xEA0))
        save.call("func_ov006_0218ddd8", parent, thumb=False)
        save.call("func_ov006_0218debc", parent, thumb=False)
        expect("reward child", save.word(parent + 4), reward)
        expect("scene callback", save.word(save.word(parent) + 0x14), addr["PeerRewardScene_Update"])
        expect("view callback", save.word(save.word(reward) + 0x0C), addr["PeerReward_UpdateView"])
        expect("session mode", save.word(parent + 0xE80), 1)
        expect("reward route", cpu.mem_read(reward + 0x2C, 1), b"\0")
        expect("pending after handoff", save.word(pending), quantity)
        site = addr["func_ov006_0218fbf8"] + 0x2C
        expect("reward dialog call", destination("arm_call", site, save.word(site)), addr["PeerReward_UpdateDialog"])
        save.store(cursor, 99)
        for index, cid in enumerate(ids):
            calls.clear()
            if index:
                tick()
                expect("idle cursor", save.word(cursor), index - 1)
                expect("idle quantity", save.word(pending), 0)
                tick(1)
                quantity = 3 - owned[cid]
                expect("new quantity", save.word(pending), quantity)
                expect("new tick", save.word(reward + 0x118), 1)
            for _ in range(32 - int(index > 0)):
                tick()
            expect("cursor", save.word(cursor), index)
            expect("reward tick", save.word(reward + 0x118), 32)
            expect("no early reward", calls, [])
            expect("not closing at award", save.call("PeerRewardScene_Update", parent, thumb=False), 1)
            expect("award allowed", cpu.mem_read(reward + 0x11C, 2), bytes(2))
            expect("before reward", save.call("Card_GetOwnedCount", cid), owned[cid])
            tick()
            expect("reward sound", calls, sound(193))
            expect("quantity consumed", save.word(pending), 0)
            owned[cid] += quantity
            for card, count in owned.items():
                expect(f"copies of {card} after reward {index}", save.call("Card_GetOwnedCount", card), count)
            if not persist or index < len(ids) - 1:
                check_dialog(save, calls, reward, flash_ticks)
        calls.clear()
        tick(1)
        expect("terminator", save.word(cursor), len(ids))
        expect("no extra reward", calls, [])
        expect("no next quantity", save.word(pending), 0)
        if not persist:
            # Check the threshold with an already idle dialog, independently of its flash timer.
            for frame in range(34, close_tick):
                expect("idle wait", save.call("PeerRewardScene_Update", parent, thumb=False), 1)
                expect(f"no early idle close at {frame}", cpu.mem_read(reward + 0x11C, 1), b"\0")
                tick()
            expect("idle threshold", save.word(reward + 0x118), close_tick)
            expect("idle scene", save.call("PeerRewardScene_Update", parent, thumb=False), 1)
            expect("idle save request", cpu.mem_read(reward + 0x11C, 1), b"\x01")
        else:
            def scene():
                return save.call("PeerRewardScene_Update", parent, thumb=False)

            def busy():
                expect("busy scene", scene(), 1)
                expect("busy dialog blocks save", cpu.mem_read(reward + 0x11C, 2), bytes(2))

            # Run the dialog up to its last slide step with the scene at the threshold.
            for frame in range(34, close_tick):
                expect("wait tick", save.word(reward + 0x118), frame)
                expect("still active", scene(), 1)
                expect(f"no early close at {frame}", cpu.mem_read(reward + 0x11C, 2), bytes(2))
                tick()
            expect("close threshold", save.word(reward + 0x118), close_tick)
            check_dialog(save, calls, reward, flash_ticks, before_idle=busy)
            expect("wait for profile commit", scene(), 1)
            expect("save requested", cpu.mem_read(reward + 0x11C, 2), b"\x01\0")
            tick()
            expect("closed", cpu.mem_read(reward + 0x11D, 1), b"\x01")
            expect("wrote profile", bool(save.transfers), True)
            expect("save message closed", save.word(dialog + 0x2C), 0)
            expect("save message mode", cpu.mem_read(dialog + 0x4E, 2), b"\x02\0")
            expect("dialog layers hidden", save.word(0x04001000) & 0x300, 0)
            tick()
            expect("no repeated commit", save.transfers, [])
            expect("scene exit", scene(), 0)
            expect("finished", cpu.mem_read(parent + 0xE90, 1), b"\x01")
            expect("result", save.word(parent + 0xE94), 1)
            # Other callers of the common mode 3 dialog retain the original delay.
            save.call("LinkDialog_Show", dialog, ARGUMENT, 3, thumb=False)
            check_dialog(save, calls, reward, 32, shared=True)
            check_dialog_input(save, calls, choice_ticks)
            # The reward wrapper respects the shared two-choice timer.
            save.call("LinkDialog_Show", dialog, ARGUMENT, 5, thumb=False)
            check_dialog(save, calls, reward, choice_ticks, mode=5)
            # B cancels immediately without a confirmation flash.
            save.call("LinkDialog_Show", dialog, ARGUMENT, 5, thumb=False)
            for _ in range(8):
                save.call("PeerReward_UpdateDialog", reward, thumb=False)
            cpu.mem_write(buttons, b"\x02\0")
            save.call("PeerReward_UpdateDialog", reward, thumb=False)
            expect("cancel sound", calls, sound(78))
            expect("cancel choice", save.word(dialog + 0x34), 1)
            expect("cancel state", save.word(dialog + 0x2C), 3)
            expect("cancel skips flash", save.word(dialog + 0x44), 8)
            cpu.mem_write(buttons, bytes(2))
            calls.clear()
            for _ in range(8):
                save.call("PeerReward_UpdateDialog", reward, thumb=False)
            expect("cancel idle", save.word(dialog + 0x2C), 0)
            save.call("LinkDialog_Show", dialog, ARGUMENT, 2, thumb=False)
            save.store(dialog + 0x48, 4)
            expect("shutdown", save.call("LinkDialog_Shutdown", dialog, thumb=False), 1)
            expect("shutdown planes", save.word(dialog + 0x48), 0)
            expect("instant close", save.word(dialog + 0x2C), 0)
            save.load_copy(0, 0, False, story_index=1)
            for card, count in owned.items():
                expect(f"reloaded copies of {card}", save.call("Card_GetOwnedCount", card), count)


def sound(number):
    return [("sound", number, 0xFFFFFFFF, 0, 1)]


def check_confirm(save, calls, rom, target, first, close_tick, flash_ticks, choice_ticks):
    cpu = save.cpu
    db = ARGUMENT + 0xB000
    save.call("Card_InitFiles", db)
    save.store(db + 0x3C, db + 0x1000)
    cards = pac.nitrofs_files(rom)["Data_arc_pac/bin2.pac"]
    cpu.mem_write(db + 0x1000, dict(pac.parse_pac(cards))["card_intid.bin"])
    dragon, elf = 0xFA7, 0xFA8
    exchange = ARGUMENT + 0x1000
    deck = save.addr["gGameState"] + 0x104C
    option = save.addr["gGameState"] + 0x12A8
    session = save.addr["sOverlaySession"]
    expect("shared quantity", save.addr["data_020b8cd8"], deck)
    expect("shared IDs", save.addr["data_020b8ce4"], deck + 12)

    def confirm(state, owned, listed=None, accepted=(), missing=0, *, persist=False):
        label = f"profile {state}, owned {owned}, list {listed}"
        save.call("Card_SetOwnedCount", dragon, owned)
        save.call("Card_SetOwnedCount", elf, 1)
        if persist:
            save.call("Save_ResetDirectory")
            expect("initial save", save.call("Save_CommitStory"), 0)
        # Row 1 comes from source slot 2. A nonzero first name byte selects the single ID.
        profile = bytearray(48)
        struct.pack_into("<II", profile, 0, state, dragon)
        struct.pack_into("<I", profile, 0x10, 123)
        profile[0x15] = 0x81
        if listed is None:
            profile[0x16:0x19] = b"A" + struct.pack(">H", elf)
        else:
            struct.pack_into(f">{len(listed)}H", profile, 0x17, *listed)
            struct.pack_into(">H", profile, 0x2B, elf)
        cpu.mem_write(save.addr["gPeerProfiles"], struct.pack("<I", 1) + bytes(92) + bytes(profile))
        cpu.mem_write(VIEW, bytes(SIZE))
        save.store(VIEW + 0x2078, exchange)
        save.store(exchange + 4, 3)
        save.call("PeerList_Init", VIEW, thumb=False)
        save.call("PeerList_BeginEvents", VIEW, thumb=False)
        expect("two rows", save.word(VIEW + 0x1904), 2)
        save.store(VIEW + 0x1850, 1)
        cpu.mem_write(VIEW + 0x1890, struct.pack("<3I", 1, 2, 2))
        cpu.mem_write(VIEW + 0x20B9, b"\xa5" * 5)
        cpu.mem_write(option, b"\xa5")
        expected = bytearray(b"\xa5" * 40)
        cpu.mem_write(deck, bytes(expected))
        save.store(session, 99)
        save.store(save.addr["gTouch"] + 4, 82)
        save.store(EVENT, 14)
        calls.clear()
        save.call("PeerList_DispatchEvent", VIEW, 1, EVENT, CONTEXT, thumb=False)
        expect(label + " first tap", cpu.mem_read(VIEW + 0x2098, 1), b"\x01")
        expect(label + " first calls", calls, [])
        expect(label + " first deck", cpu.mem_read(deck, len(expected)), expected)
        expect(label + " first session", save.word(session), 99)
        view = cpu.mem_read(VIEW, SIZE)
        view[0x20BC:0x20BE] = b"\x00\x01"
        save.call("PeerList_DispatchEvent", VIEW, 1, EVENT, CONTEXT, thumb=False)
        if accepted:
            struct.pack_into("<I", expected, 0, missing)
            struct.pack_into(f"<{len(accepted) + 1}H", expected, 12, *accepted, 0)
            struct.pack_into("<I", view, 0x1850, 13)
            expect(label + " accepted", calls, [])
        elif state in (5, 6):
            struct.pack_into("<I", view, 0x1858, 1 if state == 5 else 123)
            view[0x20B9] = int(state == 5)
            expect(label + " route", calls, [("02159b48", VIEW + 0x2030, 2, 123),
                                            *sound(74), ("02161f0c", VIEW, 2)])
        else:
            expect(label + " rejected", calls, sound(76))
        expect(label + " view", cpu.mem_read(VIEW, SIZE) == view, True)
        expect(label + " session", save.word(session), 17 if accepted else 99)
        expect(label + " deck", cpu.mem_read(deck, len(expected)), expected)
        expect(label + " option", cpu.mem_read(option, 1)[0], {5: 0, 6: 0x81}.get(state, 0xA5))
        expect(label + " before reward", save.call("Card_GetOwnedCount", dragon), owned)
        if accepted:
            check_reward(save, calls, accepted, missing, {dragon: owned, elf: 1}, close_tick, flash_ticks,
                         choice_ticks, persist=persist)

    for owned in range(4):
        confirm(4, owned, accepted=(dragon,) if owned < target else (), missing=target - owned)
    confirm(4, 2, (dragon, 0, elf), (dragon,), 1)
    confirm(4, 3, (dragon, elf, dragon), (elf,), 2)
    confirm(4, 2, (dragon, elf), (dragon, elf), 1 if first else 2)
    confirm(4, 0, (dragon, elf), (dragon, elf), 3 if first else 2, persist=True)
    confirm(4, 0, (elf, dragon), (elf, dragon), 2 if first else 3)
    confirm(4, 2, (dragon,) * 10, (dragon,) * 10, 1)
    confirm(4, 3, (dragon,))
    confirm(4, 0, ())
    for state in (1, 5, 6, 7):
        confirm(state, 1)


def check(root, cue, single_target, first, close_tick, flash_ticks, choice_ticks):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        rom = (root / "yugioh2011_eur.nds").read_bytes()
        table = overlays(rom)
        load_overlay(root, table, save, "ov006")
        save.cpu.mem_map(0x04000000, 0x2000)
        for name, offset in (("PeerList_HandleEvent", 0x19C), ("func_ov006_0215f46c", 0x200)):
            pc = save.addr[name] + offset
            expect("ARM BL", save.word(pc) >> 24, 0xEB)
            expect("confirmation call", destination("arm_call", pc, save.word(pc)), save.addr["PeerList_Confirm"])
        # All nine callers must follow a resized dialog, including the movable reward wrapper.
        for caller, offset in (
            ("func_ov006_02168550", 0x10), ("func_ov006_02171658", 0x20),
            ("func_ov006_0217a648", 0x2C), ("func_ov006_0217e074", 0x2C),
            ("func_ov006_021823d0", 0x2C), ("func_ov006_02185fc8", 0x28),
            ("func_ov006_0218d128", 0x28), ("PeerReward_UpdateDialog", 0x0C),
            ("func_ov006_021a3e4c", 0x34),
        ):
            pc = save.addr[caller] + offset
            expect(f"{caller} BL", save.word(pc) >> 24, 0xEB)
            expect(f"{caller} dialog", destination("arm_call", pc, save.word(pc)), save.addr["LinkDialog_Update"])
        check_start(save)
        cpu = save.cpu
        calls = []
        routes = {2: "02162fe8", 3: "02162318", 5: "02164664", 6: "02160e7c", 12: "021651d8"}

        def record(cpu, pc, size, name):
            registers = ARGS[:{"02159b48": 3, "02161f0c": 2}.get(name, 4)]
            calls.append((name, *(cpu.reg_read(reg) for reg in registers)))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        for name in ("sound", "02159b48", "02161f0c", *routes.values()):
            target = save.addr["func_02034b80" if name == "sound" else f"func_ov006_{name}"]
            hook = cpu.hook_add(UC_HOOK_CODE, record, name, begin=target, end=target)
            hooks.callback(cpu.hook_del, hook)

        def dispatch(event, phase, writes, expected=(), *, state=1, initial=None, y=0, armed=0):
            label = f"state {state}, event {event}, phase {phase}, y {y}, armed {armed}"
            # Fill unrelated fields with a sentinel except where real row helpers need zeroed inputs.
            view = bytearray(b"\x5a" * SIZE) if initial is None else bytearray(SIZE)
            struct.pack_into("<I", view, 0x1850, state)
            for offset, value in (initial or {}).items():
                struct.pack_into("<I", view, offset, value)
            view[0x2098] = armed
            cpu.mem_write(VIEW, bytes(view))
            save.store(save.addr["gTouch"] + 4, y)
            data = bytes([event, 0xA5, 0xA5, 0xA5])
            cpu.mem_write(EVENT, data)
            cpu.mem_write(CONTEXT, b"\xcc" * 16)
            calls.clear()
            save.call("PeerList_DispatchEvent", VIEW, phase, EVENT, CONTEXT, thumb=False)
            expect(label + " calls", calls, list(expected))
            expect(label + " input", cpu.mem_read(EVENT, 4), data)
            expect(label + " context", cpu.mem_read(CONTEXT, 16), b"\xcc" * 16)
            for offset, value in writes.items():
                if offset in (0x185C, 0x2098):
                    view[offset] = value
                else:
                    struct.pack_into("<I", view, offset, value)
            actual = cpu.mem_read(VIEW, SIZE)
            if actual != view:
                i = next(i for i in range(SIZE) if actual[i] != view[i])
                expect(f"{label} at +{i:#x}", actual[i], view[i])

        for state, target in routes.items():
            dispatch(9, 1, {}, [(target, VIEW, 1, EVENT, CONTEXT)], state=state)
        for state in (0, 14):
            dispatch(9, 1, {}, state=state)
        dispatch(9, 1, {0x185C: 1, 0x1860: 0, 0x18F0: 9}, sound(cue))
        dispatch(9, 3, {0x1860: 0, 0x18F0: 9})
        dispatch(16, 1, {0x1850: 14, 0x18F0: 16}, sound(75))
        dispatch(16, 3, {0x18F0: 16})
        for event in (17, 255):
            dispatch(event, 1, {0x18F0: event})
        for event in (3, 4):
            dispatch(event, 1, {0x1860: 2, 0x18F0: event}, initial={})
        dispatch(5, 3, {}, initial={0x1904: 2})
        dispatch(5, 3, {0x1860: 2, 0x18F0: 5, 0xD14: 14}, initial={0x1904: 3})

        row = {0x1904: 1}
        tap = {0x2098: 1, 0x1860: 2, 0x18F0: 14}
        for y in (17, 82):
            dispatch(14, 1, {0x2098: 0}, initial=row, y=y, armed=1)
        for y in (18, 81):
            dispatch(14, 1, tap, initial=row, y=y)
        rows = {0x1904: 2, 0x1894: 2, 0x1898: 2}
        dispatch(14, 1, tap, initial=rows, y=81)
        changed = {**tap, 0x2098: 0, 0x1890: 1}
        dispatch(14, 1, changed, sound(73), initial=rows, y=82, armed=1)
        check_view(save)
        check_pages(save)
        check_confirm(save, calls, rom, single_target, first, close_tick, flash_ticks, choice_ticks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--event-9-cue", type=int, choices=(73, 74), default=74)
    parser.add_argument("--single-target", type=int, choices=(2, 3), default=3)
    parser.add_argument("--first-quantity", action="store_true", help="use the first eligible card for the initial quantity")
    parser.add_argument("--close-tick", type=int, choices=(48, 64), default=64)
    parser.add_argument("--reward-flash", type=int, choices=range(1, 33), default=32)
    parser.add_argument("--choice-flash", type=int, choices=range(1, 33), default=32)
    args = parser.parse_args()
    for root in args.links:
        check(root, args.event_9_cue, args.single_target, args.first_quantity, args.close_tick, args.reward_flash,
              args.choice_flash)
        print(f"{root} OK: reward flash {args.reward_flash}, notice flash 32, dialog open and close")
        print(f"{root} OK: choice flash {args.choice_flash}, key priority, touch edges and release")
        print(f"{root} OK: peer dispatch, event 9 cue {args.event_9_cue}, event 16, row edges and taps")
        print(f"{root} OK: single card target {args.single_target}, ten-ID limit, close tick {args.close_tick} and reload")
        print(f"{root} OK: initial quantity from the {'first' if args.first_quantity else 'last'} eligible ID")
