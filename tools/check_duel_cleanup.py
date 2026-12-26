"""Run overlay 3 cleanup and the first callbacks after a missing notice reply."""

import argparse
from contextlib import ExitStack
from pathlib import Path

import pac
from check_card_tables import FILES, IDS, PROPS
from check_display_cells import ARGS, expect
from check_duel_notice_exit import DISPATCH, NoticeFrame
from check_duel_return import ReturnPath
from check_duel_timeout import read_notices
from check_lesson import overlay
from check_replay_choice import choose_replay
from check_replay_delete import DeleteReplay
from check_replay_list import ReplayList, direct_list
from check_replay_management import Management
from check_replay_prompt import edited_game, show_prompt
from check_shift import overlays
from check_story_save import StorySave
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

HEAP = 0x02378000
DISPLAYS = (0x04000000, 0x04001000)
ACTIVE = {1: "Link_IsAdHocConnected", 2: "func_0200fc48", 3: "func_02011b38"}
RETURN_TO = {1: "func_ov006_02151fb8", 2: "func_ov006_021a369c", 3: "func_ov006_02152150"}


class Cleanup(NoticeFrame):
    def __init__(self, root, cards, files, mode, count, phase, length=0, cursor=0x238, *, turn=99):
        super().__init__(root, cards, files, False)
        self.mode = mode
        self.phase = phase
        self.length = length
        self.cursor = cursor
        self.overlay = self.addr["gOverlayState"]
        self.config = self.addr["gDuelSetup"]
        self.resources = self.addr["data_ov003_022943e0"]
        self.slots_base = self.state + 0x1A4
        self.brightness = self.addr["data_020b9130"]
        self.stage3 = []
        self.network = []
        for name in (*ACTIVE.values(), "NNS_FndFreeToExpHeap", "Overlay_ClearVBlankCallback",
                     "Script_Exit", "Card_FreeAll", "Font_Reset", "Display_ClearTransfers",
                     "Heap_FreeTransitionGroups", "Overlay_SetCallback", "Overlay_RequestTransition"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe, name, begin=pc, end=pc)

        # The previous setup tick requested index 2 with no second overlay.
        self.store(self.overlay, 2)
        self.store(self.overlay + 4, -1)
        self.store(self.game, self.addr[DISPATCH])
        self.store(self.config + 0xA8, 3)
        self.store(self.addr["data_020b4bf0"], mode)
        expect("link mode", self.call("Link_GetMode"), mode)
        expect("duel mode", self.word(self.config + 0x80), 1)
        self.set_count(count)
        self.advance(count)
        queries = ["func_02010170", "Link_GetPlayerCount"]
        if mode == 3:
            queries.append(ACTIVE[mode])
        expect("stage 2 connection tests", self.network, queries)
        self.steps.clear()
        expect("before fade", self.stage3, [])

        self.cpu.mem_map(0x04001000, 0x1000)
        self.cpu.mem_map(0x02FFF000, 0x1000)
        for display in DISPLAYS:
            self.store(display, 0x1FF00)
            self.cpu.mem_write(display + 0x10, b"\xA7" * 16)
        self.cpu.mem_write(0x05000000, b"\x27" * 0x1000)
        self.store(0x04000210, 0x80)
        for i in range(3):
            self.store(self.game + 4 + 4 * i, 0x02000001 + 4 * i)
        for offset in range(0x64, 0x74, 4):
            self.store(self.config + offset, offset)
        self.store(self.config + 0x84, phase)
        self.store(self.game + 0x12A0, 0x21)
        # The manager clears the length through this symbol, while setup
        # follows the record pointer. They must refer to the same buffer.
        self.log = self.addr["data_020b6d90"]
        self.prepare_record()
        self.store(self.log, length)
        self.store(self.game + 0x1C78, self.log + cursor)
        self.turn = turn
        self.store(self.duel + 0x40, turn)
        self.store(self.setup + 0x28, 27)
        self.store(self.setup + 0x330, 9)
        self.allocate()

    def prepare_record(self):
        self.store(self.game + 0x1C74, self.log)

    def hook(self, cpu, pc, size, name):
        if hasattr(self, "network"):
            if name == "File_ReadPart" and self.word(self.game) in (
                self.addr[overlay(0x02148628)], self.addr["func_ov043_0214d814"],
                self.addr["ReplayList_Update"], self.addr["ReplayList_UpdateFromManager"],
            ):
                return  # Keep the linked readers in all replay screens.
            if name in ("Link_GetPlayerCount", "func_02010170"):
                self.network.append(name)
                if name == "Link_GetPlayerCount":
                    return  # Keep the linked count routine, including the slot scan.
            if name == "Heap_Free":
                pointer = cpu.reg_read(ARGS[0])
                if pointer not in (PROPS, IDS):
                    return  # Only the two fixture tables live outside the expandable heap.
                self.stage3.append(("table", pointer))
        super().hook(cpu, pc, size, name)

    def set_count(self, count):
        self.player_count = count
        for i in range(4):
            self.store(self.addr["data_020b69b0"] + 4 + i * 4, int(i in (1, 3, 2)[:count]))
        expect("reported players", self.call("Link_GetPlayerCount"), count)
        self.network.clear()

    def observe(self, cpu, pc, size, name):
        if name in ACTIVE.values():
            # Mode 3 uses the same predicate for connectivity and for its one/two count.
            self.network.append(name)
            cpu.reg_write(ARGS[0], int(self.mode != 3 or self.player_count == 2))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        elif name == "NNS_FndFreeToExpHeap":
            expect("heap handle", cpu.reg_read(ARGS[0]), HEAP)
            self.stage3.append(cpu.reg_read(ARGS[1]))
        else:
            self.stage3.append(name)

    def allocate(self):
        heap = self.call("NNS_FndCreateExpHeapEx", HEAP, 0x74000, 0)
        expect("new heap", heap, HEAP)
        self.store(self.overlay + 0x2C, heap)
        blocks = [self.call("Heap_Alloc", 32, 4, 0) for _ in range(4)]
        for offset, pointer in zip((0, 4, 8, 16), blocks):
            self.store(self.resources + offset, pointer)
        sparse = [self.call("Heap_Alloc", 44, 4, 0) for _ in range(3)]
        for index, pointer in zip((0, 2, 4), sparse):
            self.store(self.slots_base + index * 4, pointer)
        group0, group1, group2, self.held = [self.call("Heap_Alloc", 24, 4, i) for i in range(4)]
        expect("allocations", self.word(self.overlay + 0x28), 11)
        expect("fixture tables", (self.word(FILES + 0x38), self.word(FILES + 0x3C)), (PROPS, IDS))
        self.cleanup_order = [
            "Overlay_ClearVBlankCallback", blocks[2], blocks[1], blocks[0], blocks[3], *sparse,
            "Script_Exit", "Card_FreeAll", ("table", PROPS), ("table", IDS), "Font_Reset", group2,
            "Display_ClearTransfers", "Heap_FreeTransitionGroups", group0, group1, "Overlay_SetCallback",
        ]

    def run_cleanup(self):
        for tick in range(1, 17):
            entry = self.word(self.game)
            expect("dispatcher", entry, self.addr[DISPATCH])
            expect("frame result", self.call_entry(entry, limit=3000000), 0)
            expect("stage and timer", (self.word(self.state), self.word(self.state + 4)), (3, tick))
            expect("stage returns", self.steps, [("stage", 0)] * tick)
            amount = tick % 16
            expect("brightness pair", self.word(self.brightness), (-amount & 0xFFFF) * 0x10001)
            for display in DISPLAYS:
                expect("master brightness", self.word(display + 0x6C), 0x8000 | amount if amount else 0)
            if tick < 16:
                expect("no early releases", self.stage3, [])
                expect("live blocks", self.word(self.overlay + 0x28), 11)
                expect("no early record", self.word(self.log + 0x234), 0)
                expect("VBlank still set", self.word(self.game + 4), 0x02000001)
        expect("cleanup order", self.stage3, self.cleanup_order)
        expect("cleared slots", self.cpu.mem_read(self.slots_base, 20), bytes(20))
        expect("live count", self.word(self.overlay + 0x28), 1)
        expect("group 3 alone", (self.word(HEAP + 0x2C), self.word(HEAP + 0x30)), (self.held - 16,) * 2)
        expect("VBlank slots", [self.word(self.game + i) for i in (4, 8, 12)], [0, 0x02000005, 0x02000009])
        expect("interrupt mask", self.word(0x04000210), 0x81)
        expect("palette clear", self.cpu.mem_read(0x05000000, 0x1000), bytes(0x800) + b"\x27" * 0x800)
        for i, display in enumerate(DISPLAYS):
            expect("display mode", self.word(display), (0x10008, 0x10000)[i])
            expect("scroll", self.cpu.mem_read(display + 0x10, 16), (b"\xA7" * 4 + bytes(12), bytes(16))[i])
            expect("blend", (self.word(display + 0x50) & 0xFFFF, self.word(display + 0x54)), (0xFF, 16))

        expect("setup tick", self.word(self.game), self.addr["DuelSetup_Update"] | 1)
        expect("overlay counters", self.cpu.mem_read(self.config + 0x64, 16), bytes(16))
        expect("result fields", [self.word(self.game + i) for i in (0xF88, 0x1290, 0x1294, 0x12A0)],
               [27, 9, 9, 0])
        expect("log tail", self.word(self.log + 0x234), 0 if self.phase == 17 else self.turn)
        expect("result flag", self.word(self.game + 0x34), int(self.phase not in (17, 19)))
        expect("setup stage", self.word(self.config + 0xA8), 3)
        expect("no pending request", self.word(self.overlay + 0x20), 0)

    def resume(self, count):
        self.set_count(count)
        self.stage3.clear()
        expect("first callback", self.call_entry(self.word(self.game)), 0)
        queries = [ACTIVE[self.mode]]
        if self.mode != 3 or count == 2:
            queries.extend(["func_02010170", "Link_GetPlayerCount"])
            if self.mode == 3:
                queries.append(ACTIVE[self.mode])
        expect("connection tests", self.network, queries)
        state = [self.word(self.overlay + i) for i in (0, 4, 0x20, 0x24)]
        setup = (self.word(self.config + 0x84), self.word(self.config + 0xA8))
        if (count == 2 and self.phase == 0) or (self.phase == 18 and self.length):
            expect("finish log", self.stage3, ["Overlay_SetCallback"])
            expect("log length", self.word(self.log), self.cursor if self.cursor < 0xEFC else 0)
            timer = (10800, 1 << 16) if self.phase == 0 else (0, 0)
            expect("log timer", (self.word(self.game + 0x1C68), self.word(self.game + 0x1C6C)), timer)
            expect("next log phase", setup, (18, 3))
            expect("log callback", self.word(self.game), self.addr[overlay(0x02148628)])
            expect("no transition", state, [2, 0xFFFFFFFF, 0, 0])
        else:
            expect("request", self.stage3, ["Overlay_RequestTransition"])
            expect("previous index", self.word(self.addr["gOverlayContext"] + 4), 2)
            expect("no log length", self.word(self.log), 0)
            if count != 2:
                expect("restart", setup, (self.phase, 0))
                expect("link return", state, [6, 1, 1, self.addr[RETURN_TO[self.mode]]])
            else:
                expect("reset phase", setup, (0, 3))
                expect("special return", state, [7, 46, 1, self.addr["ReplayList_Update"]])


def replay(path, root, table, choice, *, edited=False, resume=None):
    path.start_log()
    show_prompt(path, path.m.word(path.m.log), edited=edited)
    with ExitStack() as hooks:
        save = StorySave(path.m, hooks, cartridge_only=True)
        pending = choose_replay(path, choice, save, seed_story=resume is not None)
        if pending is None:
            return 0
        path.install(root, table, 43)
        manager = Management(path, pending.data)
        manager.check_request()
        path.load_text(manager)
        if path.m.mode == 1:
            path.transition(46, (1, 43))
            if resume is None:
                path.load_text(ReplayList(path, save, pending.records, manager))
            else:
                path.load_text(DeleteReplay(path, save, pending.records, manager))
                DeleteReplay.resume(manager, pending, resume)
        return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path)
    args = parser.parse_args()
    source = args.rom or args.links[0] / "yugioh2011_eur.nds"
    cards, _, files = read_notices(source)
    archives = pac.nitrofs_files(source.read_bytes())
    edited = edited_game(archives)
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        cases = [(mode, count, after, 0, 0) for mode, count in ((1, 1), (1, 3), (2, 1), (2, 3), (3, 1))
                 for after in (count, 2)]
        cases.extend([(2, 3, 2, 17, 0), (1, 1, 2, 19, 0)])
        cases.extend((mode, 1, 1, 18, length) for mode in (2, 3) for length in (0, 0x238))
        # Reuse the seven languages and both timer modes for distinct decisions.
        choices = ("save", "no", "back", "timeout", "manage", "touch-save", "touch-no")
        links = logs = special = managed = 0
        for mode, count, after, phase, length in cases:
            machine = Cleanup(root, cards, files, mode, count, phase, length)
            # Cover all seven profile languages on both the link and log paths.
            recorded = (after == 2 and phase == 0) or (phase == 18 and length != 0)
            language = (logs if recorded else links) % len(LANGUAGES)
            if phase in (17, 19):
                language = LANGUAGES.index("s")  # Keep both direct list checks in Spanish.
            machine.store(machine.addr["gSaveProfile"] + 0x2438, language << 8)
            machine.run_cleanup()
            machine.resume(after)
            path = ReturnPath(machine, archives, language)
            if recorded:
                managed += replay(path, root, table, choices[logs])
                logs += 1
            else:
                if phase in (17, 19):
                    direct_list(path, root, table)
                    special += 1
                else:
                    path.install(root, table, 0)
                    path.load_text()
                    links += 1
        # The last aligned cursor below 0xEFC keeps the log. At 0xEFC it is discarded.
        extra = (
            (1, 0, 0xEF8, 1, archives, "append"),
            (1, 0, 0xEFC, 1, archives, "ok"),
            (1, 0, 0x238, 6, edited, "decline"),
            # Supplement the short timed request in mode 3.
            (1, 0, 0xEF8, 1, archives, "manage"),
            (2, 18, 0x238, 1, archives, "manage"),
        )
        for mode, phase, cursor, language, source, choice in extra:
            machine = Cleanup(root, cards, files, mode, 1, phase, cursor if phase else 0, cursor=cursor)
            machine.store(machine.addr["gSaveProfile"] + 0x2438, language << 8)
            machine.run_cleanup()
            machine.resume(1 if phase else 2)
            path = ReturnPath(machine, source, language)
            managed += replay(path, root, table, choice, edited=source is edited)
            logs += 1
        expect("return paths", (links, logs, special, managed), (7, 12, 2, 3))
        # Add separate cartridges so all three read-only list exits stay covered.
        for phase, answer in ((19, None), (0, "back"), (0, "save")):
            language = LANGUAGES.index("s" if phase else "e")
            machine = Cleanup(root, cards, files, 1, 1, phase, cursor=0x238 if phase else 0xEF8)
            machine.store(machine.addr["gSaveProfile"] + 0x2438, language << 8)
            machine.run_cleanup()
            machine.resume(2)
            path = ReturnPath(machine, archives, language)
            if phase:
                direct_list(path, root, table, deletion=DeleteReplay)
            else:
                expect("managed deletion", replay(path, root, table, "manage", resume=answer), 1)
        exits = len(cases) + len(extra)
        returns = links + special + managed + 1  # The manager also reloads overlay 1 with 46.
        print(f"{root} OK: {exits} exits, {16 * exits} cleanup frames, "
              f"{10 * exits} heap releases, {links} link returns, {logs} logs, {special} special returns, "
              f"{2 * returns} loaded overlays, {8 * returns} card buffers, {2 * returns} GAME buffers, "
              f"{logs} LC08 prefixes, {10 * logs} graphics loads, {17 * logs} fade ticks, 1 edited prompt, "
              "12 decisions, 3 replay writes, 16 record reads, 4 space warnings, 1 timeout, 204 exit ticks, "
              "3 management returns, 38 FW sheets, 18 usage queries, 11 menu graphics, "
              "1 replay list request, 2 returns to setup, 3 lists, 13 list records, 236 backup reads, "
              "18 labels, 1 scroll, 3 list exits, plus 3 deletion cases, 3 refusals, 3 deletions, "
              "2 manager revisits, 1 rollback, 1 replacement, 5 normal loads")


if __name__ == "__main__":
    main()
