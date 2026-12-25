"""Trace overlay 8's card exchange and follow the reward scripts through scene cleanup."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import ARGS, Machine, expect
from check_rpg_paths import RETURN, STACK
from check_shift import overlays
from check_story_choice import RESUME
from check_story_dialogue import check_dialogue
from check_story_exit import NONE, REQUESTS, Exit
from check_story_rewards import CARDS, REWARDS, card_tables, presentation, select_reward
from check_story_text import play_caption
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_PC,
    UC_ARM_REG_R4,
    UC_ARM_REG_R6,
    UC_ARM_REG_R9,
    UC_ARM_REG_SP,
)

FILES = 0x02300000
WORK = 0x02340000
VARIABLE = 48
OFFSET = 0x84  # Halfword in gStorySave.
ENGLISH = 1


def exchange(root, cards):
    """Supply one selected card and run the actual random draws, rejections and save writes."""
    m = Machine(root, duel=False, hooks=[])
    cpu, addr = m.cpu, m.addr
    cpu.mem_write(addr["func_ov008_0214c840"], (root / "build/arm9_ov008.bin").read_bytes())
    m.call("Card_InitFiles", FILES)
    for field, base, name in ((0x38, FILES + 0x1000, "card_prop.bin"), (0x3C, FILES + 0x20000, "card_intid.bin")):
        cpu.mem_write(FILES + field, struct.pack("<I", base))
        cpu.mem_write(base, cards[name])
    expect("candidate count", cpu.mem_read(addr["gCardCount"], 4), struct.pack("<I", 4306))
    expect("first exclusion", cpu.mem_read(addr["data_ov008_02173188"], 4), struct.pack("<I", 3400))
    table = addr["data_ov008_021fe2c4"]
    # Select the second list. Its first record is read at +0x1B860 by 0x021527EC.
    cpu.mem_write(addr["data_ov008_0217c9b4"], struct.pack("<I", 1))
    start = addr["func_ov008_02158c70"] + 0x4F0
    variable = addr["gStorySave"] + OFFSET
    events = []

    def observe(uc, pc, size, name):
        args = ARGS[:1] if name == "Card_GetCid" else ARGS[:2]
        events.append((name, *(uc.reg_read(reg) for reg in args)))

    for name in ("Card_GetCid", "Card_RemoveCopies", "Save_SetVariable"):
        pc = addr[name]
        cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
    # Old CID, initial generator state, candidate indices in order, final CID.
    cases = (
        (0x2044, 6310, [3420], 0x2098),
        (0x2098, 2331, [3344], 0x2044),
        (0x2044, 2331, [3344, 1666], 0x1843),  # Same card.
        (0x2044, 5263, [1, 1790], 0x18DC),  # Excluded.
        (0x2044, 1307, [0, 1040], 0x150B),  # Zero CID.
        (0x2044, 6310, [], 0),  # Empty list.
    )
    results = {}
    for old, seed, indices, new in cases:
        cpu.mem_write(table + 0x12954, struct.pack("<H", int(bool(indices))))
        cpu.mem_write(table + 0x1B860, struct.pack("<H", old))
        cpu.mem_write(WORK + 0x6F0, struct.pack("<I", seed))
        m.call("Card_SetOwnedCount", old, 1)
        cpu.mem_write(variable - 2, struct.pack("<3H", 7, 123, 8))
        events.clear()
        for reg, value in ((UC_ARM_REG_R4, 1), (UC_ARM_REG_R6, 0), (UC_ARM_REG_R9, WORK), (UC_ARM_REG_SP, STACK)):
            cpu.reg_write(reg, value)
        cpu.emu_start(start, start + 0xD8, count=200000)
        expect("exchange return", cpu.reg_read(UC_ARM_REG_PC), start + 0xD8)
        expected = []
        if indices:
            expected.extend(("Card_GetCid", index) for index in (CARDS[old][0], *indices))
            expected.append(("Card_RemoveCopies", old, 1))
        expected.append(("Save_SetVariable", VARIABLE, new))
        expect("ordered exchange calls", events, expected)
        expect("remaining copies", m.call("Card_GetOwnedCount", old), int(not indices))
        expect("variable and neighbors", cpu.mem_read(variable - 2, 6), struct.pack("<3H", 7, new, 8))
        results[new] = bytes(cpu.mem_read(variable, 2))
    return results


class RewardExit(Exit):
    """Run the card and portrait commands, then request the field exit without a menu."""

    def verify_reward(self, root, table, stem, cid, value):
        self.table = table
        self.cid = cid
        self.owner = self.addr["data_ov031_021c9eac"]
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        self.cpu.mem_map(0x02FFF000, 0x1000)
        # Separate machines stand in for the overlay switch. Transfer just the two save bytes.
        self.cpu.mem_write(self.addr["gStorySave"] + OFFSET, value)
        self.story_requests(stem, False)
        return self.swept

    def portrait(self, sprites):
        """The NPC replaces the card in slot 1 while the previous controller remains live."""
        b = self.branches
        self.store(self.addr["gGxDmaChannel"], NONE)
        b.expect(0x322E, 0x550, 0x2326, 1, entry=0x1730)
        before = self.maps.heap_blocks()
        with self.packed("data/npc47_bu01_R", "RPG2D_BU") as members:
            b.finish(limit=5000000)
        self.portrait_objects(members, after_reward=True)
        banks = [self.word(sprites.field(i)) for i in (0x021C9970, 0x021C9980)]
        self.portrait_animator = self.word(sprites.field(0x021C989C))
        expect("different controller", self.portrait_animator != sprites.controller, True)
        expect("new bank and controller blocks", self.maps.heap_blocks() - before, {*banks, self.portrait_animator})
        expect("portrait controller size", self.word(self.portrait_animator - 12), 88)
        self.portrait_sequence(0x3240, 3, banks[1])
        self.portrait_slide(0x3265, 2, incoming=3)
        b.expect(0x38B0, 0x882, 47, 10, NONE, 0, 1, resume=RESUME)
        self.cpu.reg_write(ARGS[0], 0)  # Supply completion for the follow-up dialogue.
        self.portrait_slide(0x32E9, 3)
        b.expect(0x3300, 0x551, 1, resume=RESUME)
        start = len(self.releases)
        b.finish()
        expect("portrait bank releases", self.releases[start:], banks)
        expect("portrait draws", self.portrait_frames, 42)
        expect("retained portrait", self.maps.heap_blocks() - before, {self.portrait_animator})
        expect("card controller still live", sprites.controller in self.maps.heap_blocks(), True)

    def play_reward(self, stem):
        b, cid = self.branches, self.cid
        lang = LANGUAGES[ENGLISH]
        self.store(b.settings, 0xA5A5F85A | ENGLISH << 8)
        if not cid:
            b.expect(0x487D, 0x901, VARIABLE, start=0x487A)
            b.finish(0)
            self.until(b.returned, RETURN)
            expect("skipped reward", (0x37FE in b.ips, 0x4887 in b.ips), (False, True))
            return set()

        index = CARDS[cid][0]
        body, call, following = REWARDS[stem]
        sprites = select_reward(b, stem, cid, False, lang, index)
        b.expect(call, 0x882, 0xFFFF812C, body, NONE, 0, 1)
        text = check_dialogue(b, ENGLISH, caption=("system", 0x812C, body))
        with card_tables(self, lang, cid, index) as name:
            play_caption(b, lang, text, profile_bit=0, card=name, continuation=(call + 3, *following))
        sprites.dismiss()
        expect("card controller size", self.word(sprites.controller - 12), 88)
        expect("reward draws", b.reward_frames, 103)
        retained = {sprites.controller}
        if stem == "bad09":
            b.expect(0x3541, 0x888, 0)
            b.finish()
            presentation(b, (0x304, 12))
            b.expect(0x3550, 0x900, 0x4F02, 1)
            b.finish()
        else:
            b.expect(0x3895, 0x888, 0)
            b.finish()
            self.portrait(sprites)
            retained.add(self.portrait_animator)
            b.expect(0x38BD, 0x888, 0)
            b.finish()
            expect("CID before clear", self.cpu.mem_read(b.story_save + OFFSET, 2), struct.pack("<H", cid))
            for site, key in ((0x38C5, VARIABLE), (0x38CD, 0x272E), (0x38D5, 0x2730)):
                b.expect(site, 0x900, key, 0)
                b.finish()
        self.until(b.returned, RETURN)
        return retained

    def check_entries(self, stem, script, rows):
        b, addr = self.branches, self.addr
        b.bind(script)
        with self.maps.isolated(), b.case(f"{stem} reward exit", {0x272E: 1, 0x2730: 1}):
            self.prepare_scene()
            # Four allocations, three charged to the overlay counter.
            self.maps.baseline.update((*self.managers, self.word(self.scene + 4), self.step))
            self.maps.script_count += 3
            self.maps.check_live([])
            controllers = self.play_reward(stem)
            end = 0x3557 if stem == "bad09" else 0x19
            expect("script return", (b.ips[-1], self.word(b.vm + 0x14), self.word(b.data)), (end, 0, 0))
            values = [self.call("Save_GetVariable", key, thumb=True) for key in (VARIABLE, 0x272E, 0x2730)]
            if stem == "bad09":
                expect("unrelated variables", values, [123, 1, 1])
                expect("reward flag", self.call("Save_GetVariable", 0x4F02, thumb=True), 1)
            else:
                expect("exchange cleanup", values, [0, int(not self.cid), int(not self.cid)])

            self.observe_exit()
            self.retained = (self.maps.blocks - self.survivors) | {self.word(self.scene + 4), self.step} | controllers
            script_blocks = list(self.words(self.state, 0x6B4, 0x6B0))
            self.maps.check_heap(self.retained | self.survivors | set(self.managers) | set(script_blocks))
            self.call(REQUESTS[10])
            expect("field exit requested", (self.word(self.selector) & 0xFFFF, self.word(self.field + 4)), (10, 1))
            self.countdown(10)
            expect("released model slots", self.maps.release_calls,
                   [(i, addr["func_ov031_0217150c"] + 0x10) for i in range(25)])
            self.maps.release_calls.clear()
            target = 0x4CE0 if stem == "bad09" else 0x47DC
            expect("registered exit", next(row.target for row in rows if row.slot == 2), target)
            expect("slot 2 entry", self.entries_seen, [(target, 0, 0)])
            expect("exit command", self.commands, [1])
            expect("scene releases", self.releases[self.release_start:], script_blocks)
            self.maps.check_heap(self.retained | self.survivors | set(self.managers))
            self.frame_step(3)
            expect("manager releases", self.releases[self.release_start:], script_blocks + list(self.managers))
            self.swept = self.transition(10, menu=False)
            expect("group releases", self.swept, 7 + len(controllers))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path)
    args = parser.parse_args()
    files = pac.nitrofs_files((args.rom or args.links[0] / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        results = exchange(root, cards)
        swept = RewardExit(root, files).verify_reward(root, table, "bad09", 0x2098, struct.pack("<H", 123))
        for cid in (0, *CARDS):
            swept += RewardExit(root, files).verify_reward(root, table, "car02", cid, results[cid])
        print(f"{root} OK: 6 exchange cases, 4 exits, 3 cards, 2 portraits, {swept} group releases")


if __name__ == "__main__":
    main()
