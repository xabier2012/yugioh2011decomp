"""Follow the two shop duels through their result and back to the counter.

Use the original decks for setup. Empty one or both before the opening draw
to make the linked engine report a win, loss or draw. Presentation, the
replay prompt and cleanup are skipped. --prizes plays a controlled pair.
"""

import argparse
import struct
from dataclasses import replace
from pathlib import Path

import pac
import rpg_ws
from check_deck_redirect import (
    NARUMI,
    SALIDA,
    SEED,
    StoryDuel,
    StoryOpening,
    record_encounter,
)
from check_display_cells import ARGS, expect
from check_duel_opening import MODE
from check_memory_prizes import check_board, prize_files
from check_rpg_paths import RETURN, STACK, StoryReplay
from check_shift import overlays
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R7, UC_ARM_REG_R8, UC_ARM_REG_SP

ARCHIVE = "Data_arc_pac/RPG_SCRIPT_J.pac"


def return_files(files, route, rom):
    """Check the exact NitroFS changes independently of the CSV builder."""
    if route == "memory":
        if rom is not None:
            raise ValueError("the memory route uses the original ROM")
        return files
    if route not in ("shop", "reply") or rom is None:
        raise ValueError("shop and reply require --rom with the edited PAC")
    members = dict(pac.parse_pac(files[ARCHIVE]))
    duel = rpg_ws.parse(members["duel01.lzws"])
    offset = SALIDA.record - 8 + 0x2E
    expect("Salida memory selector", duel.data[offset:offset + 2], b"\x0b\0")
    data = duel.data[:offset] + bytes(2) + duel.data[offset + 2:]
    members["duel01.lzws"] = replace(duel, data=data).pack()
    if route == "reply":
        shop = rpg_ws.parse(members["car01.lzws"])
        expect("line 51", shop.code[0x435C:0x435F], b"\xbb\x33\x00")
        code = shop.code[:0x435D] + b"\x35" + shop.code[0x435E:]
        members["car01.lzws"] = replace(shop, code=code).pack()
    actual = pac.nitrofs_files(rom.read_bytes())
    expect("only selected shop edits in NitroFS", actual == {**files, ARCHIVE: pac.pack_pac(list(members.items()))}, True)
    return actual


class Encounter(StoryDuel):
    def load_decks(self, b, e):
        super().load_decks(b, e)
        self.return_save = bytes(self.cpu.mem_read(b.story_save, 0x4AC))


def finish(root, recorder, decks, result):
    duel = StoryOpening(root, recorder.cards, recorder)
    empty = {1: (1,), 2: (0,), 3: (0, 1)}
    for side in empty[result]:
        duel.cpu.mem_write(duel.setup + 0x2C + 192 * side, bytes(192))
    duel.start_deal(decks, 0, 0, SEED, False, MODE)
    duel.events.clear()
    total = 10 if result == 3 else 20
    for tick in range(total):
        duel.run_arm(duel.frame + 0xE8, duel.frame + 0x114, limit=2000000)
        expect("opening return", duel.cpu.reg_read(ARGS[0]), int(tick == total - 1))
    expect("failed draw", duel.events[-2:], [(2, result, 2, 0), (54, 12, 0, 0)])
    duel.call("func_ov003_0214358c", *duel.events[-2][1:3], thumb=False)
    duel.call("func_ov003_02146240", thumb=False)
    fields = {i: duel.word(duel.addr["gDuelSetup"] + i) for i in (0xA4, 0x790, 0x794)}
    expect("exported results", list(fields.values()), [result] * 3)
    return fields


def transition(story, fields, memory, bonus, prizes, multiplier, clear_pairs, fixed, hint, double_factor):
    cpu, addr = story.cpu, story.addr
    state = addr["gOverlayState"]
    setup = addr["gDuelSetup"]

    def put(site, value):
        cpu.mem_write(site, struct.pack("<I", value))

    def request():
        return tuple(story.word(state + i) for i in (0, 4, 0x20, 0x24))

    cpu.mem_write(addr["gStorySave"], story.return_save)
    put(addr["gOverlayContext"], 0x02240000)
    cpu.mem_write(state, bytes(0x28))
    for offset, value in fields.items():
        put(setup + offset, value)
    put(setup + 0xA8, 3)  # Resume after the result screen, without saving a replay.
    expect("post-duel update", story.call("DuelSetup_Update", thumb=True, limit=200000), 0)
    if memory:
        expect("memory game request", request(), (7, 42, 1, addr["func_ov042_0215cfbc"]))
        start, image = bonus
        cpu.mem_write(start, image)
        cpu.ctl_remove_cache(start, start + len(image))
        if prizes is not None:
            check_board(story, prizes, multiplier, clear_pairs, fixed, hint, double_factor)
        cpu.mem_write(state + 0x20, bytes(8))
        # Resume at the transition decision after the memory game's cleanup.
        cpu.reg_write(UC_ARM_REG_R7, 0)
        cpu.reg_write(UC_ARM_REG_R8, 1)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        end = addr["func_ov042_0215ce30"]
        story.run(end + 0xC4, end + 0x114)
    expect("story request", request(), (31, 28, 1, addr["func_ov031_0215f568"]))
    save = bytes(cpu.mem_read(addr["gStorySave"], 0x4AC))
    path = f"data/{story.field_script}.ws\0".encode("ascii")
    expect("return destination", save[4:4 + len(path)], path)
    return save


class Counter(StoryReplay):
    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        slots = {r.slot: r.target for r in rows}
        expect("return entry", slots[3], 0x4812)
        for result, save in self.outcomes.items():
            with self.maps.isolated(), b.case(f"{self.opponent.name!r} result {result}", {}):
                self.cpu.mem_write(b.story_save, save)
                b.expect(0x4815, 0x901, 0x27ED, start=slots[3])
                b.finish(0)
                b.read(0x482C, 3, self.opponent.event)
                b.read(0x4854, 3, self.opponent.event)
                if self.opponent == SALIDA:
                    b.read(0x487C, 3, 770)
                    self.reply(b, result, 0x4887, 0x430D, 152, 50)
                else:
                    self.reply(b, result, 0x485F, 0x4169, 31, 40)
                    b.read(0x487C, 3, 0)
                b.read(0x48A4, 0x2797, 0)
                self.until(b.returned, RETURN)
                expect("cleared event", self.call("Save_GetVariable", 3, thumb=True), 0)
                expect("cleared return flag", self.call("Save_GetVariable", 0x2728, thumb=True), 0)

    def reply(self, b, result, gate, read, speaker, first):
        b.read(gate, 0x2728, 1)
        for offset, key in ((12, 3), (20, 0x2728)):
            b.expect(gate + offset, 0x900, key, 0)
            b.finish()
        b.read(read, 4, result)
        line = 53 if self.changed and result == 1 else first + result
        movement = () if result == 3 else (0x31C, 0x318, 0xA01, 0x318)
        for expected in (*movement, 0x550, 0x552, 0x554, 0xA01, 0x882, 0x554, 0xA01, 0x888):
            self.until(b.returned, b.dispatch)
            command, _ = self.command(b.label, b.script.code, b.vm, b.data)
            expect("post-duel presentation", command, expected)
            if command == 0x882:
                expect("return message", (self.word(b.data + 4), self.word(b.data + 8)), (speaker, line))
            self.cpu.mem_write(b.data + 0x104, bytes(4))
            self.cpu.reg_write(UC_ARM_REG_R0, 0)



def check(root, files, opponent, route, bonus, prizes=None, multiplier=1, clear_pairs=None, fixed=False, hint=None, double_factor=None):
    story = Encounter(root, files, extra_archives=("deck",))
    decks = story.select(opponent, opponent.stem)
    _, recorder, decks = record_encounter(root, story, decks, 0, SEED)
    direct = opponent == SALIDA and route != "memory"
    selector = 0 if direct else 10 if opponent == NARUMI else 11
    expect("memory selector", story.word(story.addr["data_020b910c"] + 0x44), selector)
    counter = Counter(root, files)
    counter.opponent = opponent
    counter.changed = direct and route == "reply"
    check_results(root, story, recorder, decks, counter, direct, bonus, prizes, multiplier, clear_pairs,
                  fixed, hint, double_factor)


def check_results(root, story, recorder, decks, counter, direct, bonus, prizes=None, multiplier=1,
                  clear_pairs=None, fixed=False, hint=None, double_factor=None):
    """Apply all three results, then resume the originating field with each saved outcome."""
    counter.outcomes = {}
    # Load overlay 42 last because its code replaces the field overlays.
    effects = story.addr["data_020b910c"]
    saved = bytes(story.cpu.mem_read(effects, 0x60))
    for result in (2, 3, 1):
        story.cpu.mem_write(effects, saved)
        story.cpu.mem_write(story.addr["gDuelSetup"], story.config)
        fields = finish(root, recorder, decks, result)
        counter.outcomes[result] = transition(story, fields, not direct and result == 1, bonus, prizes,
                                              multiplier, clear_pairs, fixed, hint, double_factor)
    counter.story_requests(story.field_script, False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--route", choices=("memory", "shop", "reply"), default="memory")
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--prizes", action="store_true", help="play a pair, expecting Blue-Eyes for Salida with --rom")
    parser.add_argument("--multiplier", type=int, choices=range(1, 10), help="expected base reward with --prizes")
    parser.add_argument("--double-factor", type=int, choices=range(1, 10), help="test the Present 2x Card after a pair with --prizes")
    parser.add_argument("--clear-pairs", type=int, choices=(2, 3), help="check the payout and next deal after N pairs")
    parser.add_argument("--fixed-surrender", action="store_true", help="expect the top-left surrender edit on a new sheet")
    parser.add_argument("--hint-ticks", type=int, help="check the new hint after resuming the second sheet")
    parser.add_argument("--hint-count", type=int, choices=(1, 3), help="expected hint size with --hint-ticks (default 3)")
    args = parser.parse_args()
    if args.double_factor and not args.prizes:
        parser.error("--double-factor requires --prizes")
    if args.hint_count and not args.hint_ticks:
        parser.error("--hint-count requires --hint-ticks")
    if args.hint_ticks is not None and (not args.clear_pairs or args.hint_ticks < 1):
        parser.error("--hint-ticks requires --clear-pairs and a positive duration")
    hint = (args.hint_count or 3, args.hint_ticks) if args.hint_ticks else None
    if args.fixed_surrender and not args.clear_pairs:
        parser.error("--fixed-surrender requires --clear-pairs")
    if args.clear_pairs:
        args.prizes = True
    if args.multiplier is not None and not args.prizes:
        parser.error("--multiplier requires --prizes")
    if args.prizes and args.route != "memory":
        parser.error("--prizes requires the memory route")
    rom = (args.link / "yugioh2011_eur.nds").read_bytes()
    base = pac.nitrofs_files(rom)
    files = prize_files(base, args.rom, rom) if args.prizes else return_files(base, args.route, args.rom)
    start, size, bss = overlays(rom)["ov042"][1:4]
    image = (args.link / "build/arm9_ov042.bin").read_bytes()
    expect("memory overlay size", len(image), size)
    for opponent in (NARUMI, SALIDA):
        check(args.link, files, opponent, args.route, (start, image + bytes(bss)),
              args.rom is not None if args.prizes else None, args.multiplier or 1, args.clear_pairs, args.fixed_surrender,
              hint, args.double_factor)
    if args.double_factor:
        print(f"Memory OK: pair with and without type 7, factor {args.double_factor}, surrender and resume")
    if hint:
        print(f"Memory OK: {hint[0]} hinted tile(s), {hint[1]} ticks each and return to hidden cards")
    if args.clear_pairs:
        print(f"Memory OK: both opponents, {args.clear_pairs} pairs, single payout, clear 100 and second sheet resume")
    if args.prizes:
        print(f"Memory OK: both deals, resume, pair, discovery and inventory, Salida {4007 if args.rom else 5389}, "
              f"multiplier {args.multiplier or 1}, double tile and both caps")
    print(f"{args.link} OK: 2 shop opponents, 6 results and replies, Salida route {args.route}")


if __name__ == "__main__":
    main()
