"""Exercise both kch01 returns and the optional reward on a draw with West.

Run tools/check_campaign_return.py build/eur build/eur/pac [--melonds C:/tools/melonDS.exe].
Use --without-west-stamp instead of --melonds for the C edit with unchanged scripts.
The linked duel engine runs out of cards on demand. The replay prompt,
presentation and cleanup are skipped. The screen test stages the return.
"""

import argparse
import struct
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path

import pac
import rpg_ws
from check_campaign_duels import NICO, WEST, Campaign, prepare
from check_deck_redirect import SEED, record_encounter
from check_display_cells import expect
from check_exchange_menu import COLLECTION, COLLECTION_SIZE, FLAGS
from check_melonds_shop import CAPTION, duel_session, play
from check_rpg_paths import Replay
from check_shop_return import ARCHIVE, finish, transition
from check_starter_profile import ROM
from check_story_milestones import Milestones
from check_story_rewards import card_tables
from check_story_save import LOCK, StorySave
from unicorn.arm_const import UC_ARM_REG_R0

# CID, internal index, once-only flag, first lines for win, loss and draw.
REWARDS = {
    WEST: (0x225B, 3819, 0x4EE8, (15, 18, 70)),
    NICO: (0x1E24, 2857, 0x4EE9, (28, 30, 72)),
}


def edited_files(files, edited):
    members = dict(pac.parse_pac(files[ARCHIVE]))
    script = rpg_ws.parse(members["kch01.lzws"])
    code = bytearray(script.code)
    expect("West draw jump", code[0x387E:0x3881], b"\xe9\xe2\x01")
    struct.pack_into("<h", code, 0x387F, 0x3891 - 0x3881)
    members["kch01.lzws"] = replace(script, code=bytes(code)).pack()
    actual = pac.nitrofs_files((edited / ROM).read_bytes())
    expect("only West's draw jump changed", actual == {**files, ARCHIVE: pac.pack_pac(list(members.items()))}, True)
    return actual


class NextInvitation(Campaign):
    """Try Nico's menu using the story bytes produced by West's return."""

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        self.encounter = NICO
        slots = {row.slot: row.target for row in rows}
        for label, saved in self.unlocked.items():
            with self.maps.isolated(), b.case(label, {}):
                self.cpu.mem_write(b.story_save, saved)
                self.menu(slots, cancel=True)


class Results(Milestones):
    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        slot = next(row.target for row in rows if row.slot == 3)
        expect("return slot", slot, 0x8C5B)
        for result, save in self.outcomes.items():
            victory = result == 1 or (self.edited and self.invitation == WEST and result == 3)
            for repeat in (0, 1) if victory else (0,):
                label = f"{self.invitation.name!r} result {result}, repeat {repeat}"
                with self.maps.isolated(), self.event_case(label, {REWARDS[self.invitation][2]: repeat}):
                    self.cpu.mem_write(b.story_save, save)
                    self.cpu.mem_write(self.profile + 0x2438, struct.pack("<I", 1 << 8))
                    b.expect(0x8C5E, 0x901, 0x27EB, start=slot)
                    b.finish(0)
                    b.read(0x8C77, 0x2884, 0)
                    b.read(0x8C8E, 3, self.invitation.event)
                    self.reply(b, result, victory, repeat)
                    if self.invitation == WEST:
                        self.unlocked[label] = bytes(self.cpu.mem_read(b.story_save, 0x4AC))

    def reply(self, b, result, victory, repeat):
        west = self.invitation == WEST
        cid, index, flag, lines = REWARDS[self.invitation]
        if not west:
            b.read(0x8CB6, 3, 20)
        gate = 0x8C99 if west else 0x8CC1
        b.read(gate, 0x2728, 1)
        for offset, key in ((12, 3), (20, 0x2728)):
            b.expect(gate + offset, 0x900, key, 0)
            b.finish()
        if west:
            b.expect(0x3870, 0x900, 0x279B, 0)
            b.finish()
        b.read(0x3876 if west else 0x3C05, 4, result)

        # Both cards have odd indices. Preserve the neighboring low nibble.
        start = self.profile + COLLECTION
        expected = bytearray(COLLECTION_SIZE)
        expected[index // 2] = 0x05
        self.cpu.mem_write(start, bytes(expected))
        captions, rewards = [], []
        for _ in range(100):
            b.ips, b.results = [], []
            self.until(b.returned, b.dispatch)
            command, _ = self.command(b.label, b.script.code, b.vm, b.data)
            a, value = struct.unpack("<2I", self.cpu.mem_read(b.data + 4, 8))
            if command == 0x901:
                expect("once-only key", a, flag)
                b.finish(repeat)
            elif command in (0x900, 0x902):
                b.finish()
                if a in (0x27E9, 0x27EA):
                    expect("progress command", (command, a, value),
                           (0x902, 0x27E9, 1) if west else (0x900, 0x27EA, 1))
                    break
                expect("result write", (a, value), (flag if victory else 0x29EA + int(not west), 1))
            elif command == 0x557:
                expect("card grant", (a, value), (cid, 1))
                with card_tables(self, "e", cid, index, grant=True):
                    b.finish()
                rewards.append(command)
            else:
                if command == 0x882:
                    captions.append((a, value))
                elif command == 0x556:
                    expect("card display", (a, value), (0, cid))
                    rewards.append(command)
                elif command == 0x889:
                    expect("name insertion", a, cid)
                    rewards.append(command)
                elif command not in (0x312, 0x318, 0x31C, 0x550, 0x552, 0x554, 0x888, 0x980, 0xA01):
                    raise SystemExit(f"unexpected scene command {command:#x}")
                self.cpu.mem_write(b.data + 0x104, bytes(4))
                self.cpu.reg_write(UC_ARM_REG_R0, 0)
        else:
            raise SystemExit("missing campaign milestone")
        grant = victory and not repeat
        expect("first reply", captions[0], (self.invitation.participant, lines[0 if victory else result - 1]))
        expect("reward sequence", rewards, [0x556, 0x557, 0x889] if grant else [])
        expect("reward message", captions.count((0xFFFF812C, 505)), int(grant))
        if grant:
            expected[index // 2] |= 0x10
            expected[FLAGS + index] = 9
        expect("inventory after grant", self.cpu.mem_read(start, len(expected)) == expected, True)
        self.variables({3: 0, 4: result, 0x2728: 0, 0x27E9: 1, 0x27EA: int(not west),
                        flag: int(victory), 0x29EA + int(not west): int(not victory)})
        self.events((266,) if west and self.stamp_west else ())


def check(link, files, invitation, opponent, edited, *, stamp_west=True):
    story, decks = prepare(link, files, invitation, opponent)
    _, recorder, decks = record_encounter(link, story, decks, 0, SEED)
    counter = Results(link, files)
    counter.prepare_events(stamp_west=stamp_west)
    counter.outcomes = {}
    counter.unlocked = {}
    counter.invitation = invitation
    counter.edited = edited
    effects = story.addr["data_020b910c"]
    saved = bytes(story.cpu.mem_read(effects, 0x60))
    for result in (2, 3, 1):
        story.cpu.mem_write(effects, saved)
        story.cpu.mem_write(story.addr["gDuelSetup"], story.config)
        fields = finish(link, recorder, decks, result)
        counter.outcomes[result] = transition(story, fields, False, None, None, 1, None, False, None, None)
    counter.story_requests("kch01", False)
    if counter.unlocked:
        next_visit = NextInvitation(link, files)
        next_visit.unlocked = counter.unlocked
        next_visit.story_requests("kch01", False)
    print(f"ARM OK: event {invitation.event}, {opponent.name.decode()}, draw reward={edited}, stamp West={stamp_west}, "
          "loss, draw, win, once-only reward and progress", flush=True)


def draw_save(link):
    """Resume in kch01 with the event and result of a drawn duel against West."""
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        cart.call("Save_InitAppearance")
        cart.call("func_0202df98")
        cart.cpu.mem_write(cart.profile + 0x0C, b"\x01Test\0")
        cart.cpu.mem_write(cart.story + 4, b"data/kch01.ws\0")
        flags = ((3, 10), (4, 3), (0x2728, 1), (0x279B, 1))
        for key, value in flags:
            cart.call("Save_SetVariable", key, value)
        before = cart.backup.copy()
        expect("commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, 0, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, 0, False, language=1)
        for key, value in flags:
            expect("return flags", cart.call("Save_GetVariable", key), value)
        return bytes(cart.backup)


def draw_scene(edited):
    """Match complete English captions before advancing the return scene."""
    first = {False: 0x392E1DCB, True: 0x968F8BCF}
    step = 0

    def inspect(crc, advance):
        nonlocal step
        caption = crc(CAPTION)
        if step == 0 and caption in first.values():
            expect("West reply", caption, first[edited])
            expect("West speaker", crc((6, 114, 42, 130)), 0x5DA9D701)
            advance(0.6)
            step = 1
        elif step == 1 and not edited and caption == 0x49F33471:
            expect("Nico speaker", crc((6, 114, 42, 130)), 0x17410E56)
            return True
        elif step == 1 and edited and caption == 0x82F65EC8:
            advance(0.6)
            step = 2
        elif step == 2 and caption == 0x37D2D1A4:
            expect("Spore picture", crc((97, 58, 158, 121)), 0x58D27977)
            return True

    return inspect


def run(link, edited, emulator, *, without_west_stamp=False):
    files = pac.nitrofs_files((link / ROM).read_bytes())
    if without_west_stamp:
        changed = pac.nitrofs_files((edited / ROM).read_bytes())
        expect("unchanged NitroFS", changed == files, True)
        for invitation in (WEST, NICO):
            check(link, files, invitation, invitation, False)
            check(edited, changed, invitation, invitation, False, stamp_west=False)
        return
    changed = edited_files(files, edited)
    for invitation in (WEST, NICO):
        check(link, files, invitation, invitation, False)
        check(link, changed, invitation, invitation, True)
    if emulator:
        save = draw_save(link)
        for folder, changed_route in ((link, False), (edited, True)):
            with duel_session(emulator, folder / ROM, save) as root:
                play(root, None, None, campaign=draw_scene(changed_route))
            print(f"{folder} melonDS OK: West draw, Spore reward={changed_route}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("edited", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--melonds", type=Path)
    mode.add_argument("--without-west-stamp", action="store_true", help="expect no event 266 on the kch01 return")
    args = parser.parse_args()
    run(args.reference, args.edited, args.melonds, without_west_stamp=args.without_west_stamp)
