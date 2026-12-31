"""Follow the purchases, rendered choices and saves in five linked story scripts.

Run tools/check_story_save_menu.py build/eur build/eur/shift-handoff.
The only cartridge writes are to a fresh in-memory buffer per case.
"""

import argparse
import struct
from contextlib import ExitStack
from itertools import product
from pathlib import Path

import pac
from check_display_cells import expect
from check_rpg_paths import RETURN, StoryReplay
from check_shift import check
from check_story_choice import RESUME, MenuSave, play_choice
from check_story_dp import DUEL_POINTS, MASK, PAYMENTS, balance, payment, script_price
from check_story_prices import OFFERS, play_offer
from check_story_save import LOCK, STORY_SIZE
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1

# Registered target for slots 12 and 20, save action, flag read for the preceding action.
ACTIONS = {
    "bar01": (0x608C, 4, None),
    "bik01": (0x49F7, 6, 0x4A33),
    "bik02": (0x49ED, 6, 0x4A24),
    "car01": (0x4933, 5, 0x497E),
    "car02": (0x48EF, 5, 0x4923),
}
# Requests on the paid route with variable 13 and flag 0x27E0 clear.
INTRO = (0x550, 0x552, 0x554, 0xA01, 0x882, 0x554, 0xA01, 0x888)


def seed_actors(save, original):
    """Distinguish all 20 positions and angles, including their high bits."""
    story = original.copy()
    for i in range(20):
        data = struct.pack("<iiiH", -0x12000 - i, 0x1000 * (i + 1), 0x56000 + i, ((i % 4) << 14) | (i & 15))
        save.cpu.mem_write(save.addr["data_ov031_021bd348"] + i * 0x3F4, data)
        pos, angle = 0x390 + i * 12, 0x480 + i * 2
        story[pos:pos + 12] = data[:12]
        story[angle:angle + 2] = data[12:]
    return story


def watch_save(save, hooks):
    """Bypass scene and resource work but execute actor capture, both setters and the writer."""
    events = []
    skipped = (
        "func_ov031_02176570", "Card_InitFiles", "Card_LoadAll", "GameText_Load",
        "func_02051aac", "GameText_Free", "Card_FreeAll",
    )

    def observe(cpu, pc, size, name):
        if name in skipped:
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
        elif name == "Save_SetVariable":
            events.append((name, cpu.reg_read(UC_ARM_REG_R0), cpu.reg_read(UC_ARM_REG_R1), len(save.transfers)))
        else:
            events.append(name)

    for name in (*skipped, "func_ov031_021644d8", "Save_SetVariable", "Save_CommitStory"):
        pc = save.addr[name]
        hook = save.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
        hooks.callback(save.cpu.hook_del, hook)
    return events


def restore_actors(save, live, events, player_turn, *, player_facing=None):
    """Run the gated restore twice. Bind four dummy models outside the story heap."""
    backup = save.backup.copy()
    base = save.addr["data_ov031_021bd348"]
    # Leave an extra record untouched to detect an off-by-one iteration.
    actors = bytearray(21 * 0x3F4)
    actors[20 * 0x3F4:20 * 0x3F4 + 14] = b"\xCC" * 14
    models = bytearray([0xA5]) * 0x200
    buffers = 0x02381000  # Below the Latin menu font at 0x02390000.
    attached = {0: 0, 1: 1, 2: 2, 19: 3}
    for i, index in attached.items():
        struct.pack_into("<I", actors, i * 0x3F4 + 0x98, buffers + index * 0x80)
    save.cpu.mem_write(base, bytes(actors))
    save.cpu.mem_write(buffers, bytes(models))
    for i in range(20):
        pos, angle = 0x390 + i * 12, 0x480 + i * 2
        offset = i * 0x3F4
        actors[offset:offset + 14] = live[pos:pos + 12] + live[angle:angle + 2]
        if i == 0 and player_facing is not None:
            struct.pack_into("<H", actors, offset + 12, player_facing << 14)
        elif i == 0 and player_turn:
            angle_bits = struct.unpack_from("<H", live, angle)[0]
            struct.pack_into("<H", actors, offset + 12, (angle_bits + (player_turn << 14)) & 0xFFFF)
        if i in attached:
            model = attached[i] * 0x80
            models[model + 0x24:model + 0x30] = live[pos:pos + 12]
            # The low four bits are dropped before the sine/cosine lookup.
            angle_bits = struct.unpack_from("<H", actors, offset + 12)[0]
            expect("quarter-turn fixture", angle_bits & 0x3FF0, 0)
            sine, cosine = ((0, 4096), (4096, 0), (0, -4096), (-4096, 0))[angle_bits >> 14]
            struct.pack_into("<9i", models, model + 0x30, cosine, 0, -sine, 0, 4096, 0, sine, 0, cosine)
    actors[0x100:0x10C] = actors[:12]
    for attempt in range(2):
        events.clear()
        if attempt:
            # With variable 1 cleared, even stale coordinates must survive.
            actors[0:4] = b"\xCC" * 4
            save.cpu.mem_write(base, bytes(actors[:4]))
        save.call("Story_RestoreActorModels", thumb=False)
        expect("restore variable", events, [] if attempt else [("Save_SetVariable", 1, 0, 0)] * 2)
        expect("no restore transfers", save.transfers, [])
        if save.backup != backup:
            raise SystemExit("restore changed the cartridge")
        if save.cpu.mem_read(save.story, STORY_SIZE) != live:
            raise SystemExit("restore did not clear just variable 1")
        if save.cpu.mem_read(base, len(actors)) != actors or save.cpu.mem_read(buffers, len(models)) != models:
            raise SystemExit("actor positions, angles or model matrices differ after restore")


class SaveMenu(StoryReplay):
    back_first = False
    player_turn = 0

    def answer(self, result=0):
        self.cpu.mem_write(self.branches.data + 0x104, struct.pack("<I", result))
        self.cpu.reg_write(UC_ARM_REG_R0, 0)

    def __init__(self, root, files, languages=("e",)):
        super().__init__(root, files)
        self.cpu.mem_map(0x06000000, 0x20000)
        self.languages = languages

    def returned(self, ip, resume=None):
        b = self.branches
        b.ips.clear()

        # A refusal or a finished scene must return without issuing another request.
        def unexpected(cpu, pc, size, user):
            raise SystemExit(f"{b.label}: unexpected command {cpu.reg_read(UC_ARM_REG_R0):#x} before RET")

        hook = self.cpu.hook_add(UC_HOOK_CODE, unexpected, begin=b.dispatch, end=b.dispatch)
        try:
            self.until(self.addr[resume] if resume else b.returned, RETURN)
        finally:
            self.cpu.hook_del(hook)
        check("last script IP", b.ips[-1], ip)
        check("stopped VM", self.word(b.vm + 0x14), 0)
        check("no pending request", self.word(b.data), 0)

    def scene(self, *commands):
        b = self.branches
        for expected in commands:
            self.until(b.returned, b.dispatch)
            actual, _ = self.command(b.label, b.script.code, b.vm, b.data)
            check(b.label + " scene command", actual, expected)
            self.answer()

    def purchase(self, stem, target, key, read, initial, price, save, language):
        """Run to RET without jumping past any command. Supply zero for scene results."""
        b = self.branches
        site, = PAYMENTS[stem]
        _, debit, failure = site
        (_, menu, _), = OFFERS[stem][2]
        b.expect(read, 0x901, 0x27E0, start=target, argument=key)
        b.finish(0)
        self.scene(*INTRO, 0x600)
        play_offer(b, stem, menu, language, 0, save=save)
        payment(b, stem, site, price, initial, resume=RESUME)
        self.answer()  # The first wait after the debit.
        self.scene(0x600, 0xA01, *INTRO, 0x980, 0x501, 0xA01, 0x983, 0x500, 0xA01, 0x980, *INTRO[:5])
        b.read(debit + 0x8E, 13, 0)
        self.scene(0x882, 0x882)
        b.read(failure - 0x24, 0x27E0, 0)
        self.scene(0x882, 0x554, 0xA01, 0x888)
        self.returned(failure + 0x5F)
        return initial - price

    def prompt(self, save, target, key, language, answer):
        b = self.branches
        play_choice(self, language, answer, call=0x33B2, entries=(302, 350, 351), flags=16,
                    start=target, argument=key, save=save)
        if answer == 0:
            b.expect(0x33C1, 0x800, resume=RESUME)
            b.finish(limit=2000000)
            b.expect(0x33C7, 0x980, 92)
            self.answer()
            b.expect(0x33D4, 0x882, 0xFFFF812C, 635, MASK, 0, 0)
            self.answer()
        self.returned(0x33DA, RESUME if answer else None)

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        target, key, read = ACTIONS[stem]
        slots = {row.slot: row.target for row in rows}
        expect(stem + " action slots", (slots[12], slots[20]), (target, target))
        price = 0 if read is None else script_price(b, stem, PAYMENTS[stem][0][0])
        initial = max(100, price)
        for language, answer in product(self.languages, (1, 10, 0)):
            label = f"{stem} {language} save result {answer}"
            with self.maps.isolated(), b.case(label, {13: 0, 0x27E0: 0}), balance(b, initial), ExitStack() as hooks:
                save = MenuSave(self, hooks)
                save.store(self.addr["gSaveLockId"], LOCK)
                save.call("Save_ResetDirectory")
                save.mark(0)
                events = watch_save(save, hooks)
                before = save.backup.copy()
                amount = initial if read is None else self.purchase(
                    stem, target, key - 1, read, initial, price, save, language,
                )
                check("DP before save prompt", self.word(save.profile + DUEL_POINTS), amount)
                expect("no automatic save", (events, save.transfers), ([], []))
                story_before = self.cpu.mem_read(save.story, STORY_SIZE)
                story = seed_actors(save, story_before)
                self.prompt(save, target, key, language, answer)
                save.check_io(label)
                check("DP after save prompt", self.word(save.profile + DUEL_POINTS), amount)
                if answer:
                    expect("declined save", (events, save.transfers), ([], []))
                    if save.backup != before or self.cpu.mem_read(save.story, STORY_SIZE) != story_before:
                        raise SystemExit(f"{label}: modified story or backup")
                    continue
                expect("save sequence", events, [
                    "func_ov031_021644d8", ("Save_SetVariable", 1, 1, 0),
                    "Save_CommitStory", ("Save_SetVariable", 1, 0, 4),
                ])
                live = self.cpu.mem_read(save.story, STORY_SIZE)
                if live[4:-4] != story[4:-4]:
                    raise SystemExit(f"{label}: unexpected actor or variable data")
                # The wrapper clears variable 1 in RAM after writing the CRC.
                saved = live.copy()
                struct.pack_into("<H", saved, 0x26, 1)
                save.check_commit(0, amount, before, saved_story=saved)
                self.cpu.mem_write(save.story, bytes(STORY_SIZE))
                save.load(0, amount, False, variable1=1)
                if self.cpu.mem_read(save.story, STORY_SIZE) != saved:
                    raise SystemExit(f"{label}: saved story did not survive load")
                restore_actors(save, live, events, self.player_turn)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="script source, defaults to the first build")
    parser.add_argument("--all-languages", action="store_true", help="repeat the save actions in all seven languages")
    parser.add_argument("--script", choices=ACTIONS, help="check only one save prompt and its purchases")
    parser.add_argument("--back-first", action="store_true", help="expect Back selected for fortunes only")
    parser.add_argument("--player-turn", type=int, choices=range(4), default=0,
                        help="expect this many extra quarter turns for actor 0 on restore")
    args = parser.parse_args()
    stems = [args.script] if args.script else ACTIONS
    languages = LANGUAGES if args.all_languages else ("e",)
    rom = args.rom or args.links[0] / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(rom.read_bytes())
    for link in args.links:
        replay = SaveMenu(link, files, languages)
        replay.back_first = args.back_first
        replay.player_turn = args.player_turn
        for stem in stems:
            replay.story_requests(stem, False)
        n = len(languages) * len(stems)
        purchases = 3 * len(languages) * sum(ACTIONS[stem][2] is not None for stem in stems)
        print(f"{link} save menus OK: {purchases} purchases, {2 * n} exits, {n} saves and normal loads, "
              f"{3 * n} save prompts, 20 actors and 4 model matrices per save, player turn {args.player_turn}")


if __name__ == "__main__":
    main()
