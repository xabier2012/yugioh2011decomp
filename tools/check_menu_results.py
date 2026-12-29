"""Follow the selected download into main menu notice 26 with a supplied duel finish."""

import argparse
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import ARGS, expect
from check_download_results import (
    COUNTS,
    DATA,
    TAG,
    cartridge,
    record,
    reload_records,
    request_download,
    resolve,
    seed,
)
from check_peer_import import load_overlay
from check_rpg_paths import STACK
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

FRAME_SERVICES = (
    "Buttons_Update", "Touch_Update", "func_020104ec", "Task_RunFrame",
    "Overlay_ApplyTransition", "Game_UpdateLid", "Game_ProcessFrameQueues",
)


def finish(root, table, save, outcome):
    """Run the save marker and the callback installation, skipping the rest of settlement."""
    cpu, addr = save.cpu, save.addr
    setup, game = addr["gDuelSetup"], addr["gGameState"]
    save.call("DuelSetup_InitMode0", 1, 0)
    save.store(setup + 0xA8, 3)
    save.store(setup + 0xA4, outcome)
    save.store(setup + 0x790, outcome)
    save.store(setup + 0x7AC, 1)
    load_overlay(root, table, save, "ov003")
    end = addr["func_ov003_021462a0"]
    cpu.reg_write(UC_ARM_REG_R4, 0)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    expect("no initial save", save.word(game + 0x34), 0)
    save.replay.run(end + 0x218, addr["func_ov003_02143a34"] + 0x10, limit=100)
    expect("duel marks profile", save.word(game + 0x34), 1)
    save.replay.run(end + 0x238, end + 0x248, limit=100)
    expect("return callback", save.word(game), addr["DuelSetup_Update"] | 1)

    def skip(cpu, pc, size, name):
        cpu.reg_write(UC_ARM_REG_R0, 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    with ExitStack() as hooks:
        for name in FRAME_SERVICES:
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, skip, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        save.store(addr["gFrameState"], 51)
        save.call("Game_RunFrame")
    state = addr["gOverlayState"]
    expect("return to menu", tuple(save.word(state + i) for i in (0, 4, 0x20, 0x24)),
           (7, 18, 1, addr["func_ov018_0214e104"]))


def queue(save):
    cpu, addr = save.cpu, save.addr
    start = addr["func_ov018_0214cf98"]
    cpu.reg_write(UC_ARM_REG_R7, 0)  # No unlocks alongside the pending save.
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    save.replay.run(start + 0x7F0, start + 0x84C, limit=500)


def menu(save, slot):
    cpu, addr = save.cpu, save.addr
    dialog = addr["gMainMenuDialog"]
    pending = addr["gDuelSetup"] + 0x7E0
    dirty = addr["gGameState"] + 0x34
    head = addr["data_ov018_0215e68c"] + 0x24
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_write(head, bytes(54))
    cpu.mem_write(dialog, bytes(0x34))
    queue(save)
    expect("save notice", save.word(head), 26)
    save.call("MainMenu_QueueNotice", 26, thumb=False)
    expect("duplicate ignored", save.word(head), 26)
    events = []

    def display(cpu, pc, size, name):
        a, b, _, _ = (cpu.reg_read(reg) for reg in ARGS)
        if name == "func_ov018_02156880":
            expect("save dialog", (a, b), (dialog, 3))
            save.store(dialog + 4, 1)
            save.store(dialog + 0x20, b << 16)
        events.append((name, a))
        cpu.reg_write(UC_ARM_REG_R0, 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    with ExitStack() as hooks:
        for name in ("GameText_Get", "func_ov018_02156880", "func_02034b80"):
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, display, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        expect("open notice", save.call("MainMenu_ShowNextNotice", thumb=False), 1)
        expect("notice consumed", save.word(head), 0)
        for tick in range(1, 18):
            save.call("func_ov018_02153e44", ARGUMENT, thumb=False)
            expect("selected request", save.word(pending), slot + 1 if tick < 9 else 0)
            expect("save pending", save.word(dirty), int(tick < 17))
            expect("dialog active", save.word(dialog + 4), int(tick < 17))
    expect("notice and opening cue", events, [
        ("GameText_Get", 0x2E), ("func_ov018_02156880", dialog), ("func_02034b80", 92),
    ])
    queue(save)
    expect("no second save notice", save.word(head), 0)
    expect("no repeat save", save.call("MainMenu_ShowNextNotice", thumb=False), 0)


def check_result(root, table, outcome, count, skip, *, duplicate=False, slot=1, duel_dialog=False):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov007")
        counts = [10, 20, 30]
        counts[outcome - 1] = count
        records = [
            record(0, 10, 123, (1, 2, 3)),
            record(1, 10 if duplicate else 20, 456, counts, identifier=slot),
        ]
        seed(save, records)
        request_download(save, 0x2001, [(1, records[1])])
        if duel_dialog:
            resolve(save, outcome, 7, slot)
        else:
            finish(root, table, save, outcome)
            expect("request survives return", save.word(save.addr["gDuelSetup"] + 0x7E0), slot + 1)
            load_overlay(root, table, save, "ov018")
            menu(save, slot)
        write = duel_dialog or not (skip and count == 255)
        expect("profile and optional result", save.word(save.addr["gSaveDirectoryGeneration"]) & 0xFFFF, 4 + write)
        if write:
            target = 0 if duplicate else 1
            changed = bytearray(records[target])
            changed[DATA:TAG] = records[1][DATA:TAG]
            changed[COUNTS + outcome - 1] = min(count + 1, 255)
            records[target] = bytes(changed)
        reload_records(root, save.backup, records, 4 + write)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--skip-capped", action="store_true", help="expect profile only at 255")
    args = parser.parse_args()
    for link in args.links:
        table = overlays((link / "yugioh2011_eur.nds").read_bytes())
        for outcome in (1, 2, 3):
            check_result(link, table, outcome, 254, args.skip_capped, slot=189)
            check_result(link, table, outcome, 255, args.skip_capped, duplicate=True)
        check_result(link, table, 1, 254, args.skip_capped, duplicate=True)
        check_result(link, table, 1, 255, args.skip_capped, slot=189)
        check_result(link, table, 1, 255, args.skip_capped, duplicate=True, duel_dialog=True)
        print(f"{link} OK: selection, duel exit, notice 26, win/loss/draw at 254 and 255, "
              f"skip capped {args.skip_capped}, duplicate code and reload")
