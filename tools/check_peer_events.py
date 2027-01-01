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


def check_reward(save, calls, ids, quantity, owned, close_tick, *, persist=False):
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

    def skip(cpu, pc, size, data):
        cpu.reg_write(ARGS[0], 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def tick(pressed=0):
        cpu.mem_write(buttons, struct.pack("<H", pressed))
        save.call("PeerReward_UpdateView", reward, thumb=False)

    with ExitStack() as ui:
        for name in ("func_ov006_02190550", "TextPage_Init", "Display_GetCharBase", "GameText_Get",
                     "Card_GetName", "OS_SPrintf", "func_ov006_02191f94", "func_ov006_02191fa4",
                     "func_ov006_02190a94", "CardInfo_HasPagePrompt", "func_ov006_02152a7c", "func_ov006_0218f4e8",
                     "Card_InitFiles", "Card_LoadAll", "GameText_Load", "Link_GetLevel", "func_ov006_02152e7c"):
            address = addr[name] & ~1
            ui.callback(cpu.hook_del, cpu.hook_add(UC_HOOK_CODE, skip, begin=address, end=address))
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
        calls.clear()
        tick(1)
        expect("terminator", save.word(cursor), len(ids))
        expect("no extra reward", calls, [])
        expect("no next quantity", save.word(pending), 0)
        if persist:
            # Let the parent request a save. Only the dialog state is supplied.
            dialog = addr["data_ov006_02258f6c"] + 0x2C

            def scene():
                return save.call("PeerRewardScene_Update", parent, thumb=False)

            save.store(dialog, 0)
            for frame in range(34, close_tick):
                expect("wait tick", save.word(reward + 0x118), frame)
                expect("still active", scene(), 1)
                expect(f"no early close at {frame}", cpu.mem_read(reward + 0x11C, 2), bytes(2))
                tick()
            expect("close threshold", save.word(reward + 0x118), close_tick)
            save.store(dialog, 1)
            expect("busy scene", scene(), 1)
            expect("busy dialog blocks save", cpu.mem_read(reward + 0x11C, 2), bytes(2))
            save.store(dialog, 0)
            expect("wait for profile commit", scene(), 1)
            expect("save requested", cpu.mem_read(reward + 0x11C, 2), b"\x01\0")
            tick()
            expect("closed", cpu.mem_read(reward + 0x11D, 1), b"\x01")
            expect("wrote profile", bool(save.transfers), True)
            tick()
            expect("no repeated commit", save.transfers, [])
            expect("scene exit", scene(), 0)
            expect("finished", cpu.mem_read(parent + 0xE90, 1), b"\x01")
            expect("result", save.word(parent + 0xE94), 1)
            save.load_copy(0, 0, False, story_index=1)
            for card, count in owned.items():
                expect(f"reloaded copies of {card}", save.call("Card_GetOwnedCount", card), count)


def sound(number):
    return [("sound", number, 0xFFFFFFFF, 0, 1)]


def check_confirm(save, calls, rom, target, first, close_tick):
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
            check_reward(save, calls, accepted, missing, {dragon: owned, elf: 1}, close_tick, persist=persist)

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


def check(root, cue, single_target, first, close_tick):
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
        check_confirm(save, calls, rom, single_target, first, close_tick)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--event-9-cue", type=int, choices=(73, 74), default=74)
    parser.add_argument("--single-target", type=int, choices=(2, 3), default=3)
    parser.add_argument("--first-quantity", action="store_true", help="use the first eligible card for the initial quantity")
    parser.add_argument("--close-tick", type=int, choices=(48, 64), default=64)
    args = parser.parse_args()
    for root in args.links:
        check(root, args.event_9_cue, args.single_target, args.first_quantity, args.close_tick)
        print(f"{root} OK: peer dispatch, event 9 cue {args.event_9_cue}, event 16, row edges and taps")
        print(f"{root} OK: single card target {args.single_target}, ten-ID limit, close tick {args.close_tick} and reload")
        print(f"{root} OK: initial quantity from the {'first' if args.first_quantity else 'last'} eligible ID")
