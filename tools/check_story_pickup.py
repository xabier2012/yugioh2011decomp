"""Run both branches of the bar's Duel Point pickup with the linked story VM."""

import argparse
import shutil
from itertools import product
from pathlib import Path

import pac
from check_display_cells import expect
from check_melonds_exchange import field_session
from check_rpg_paths import StoryReplay
from check_story_dialogue import check_dialogue
from check_story_dp import MAX_DP, balance, transaction
from check_story_grant import check_save, play, prepare
from check_story_rewards import presentation
from check_story_text import play_caption
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_SP


def seed_for(bound, roll):
    """Choose the DP path on the first roll and an endpoint on the second."""
    for seed in range(1 << 20):
        first = seed * 0x41C64E6D + 12345
        second = first * 0x41C64E6D + 12345
        if first >> 16 & 1 and (second >> 16 & 0x7FFF) % bound == roll:
            return seed
    raise ValueError(f"no seed for {roll} modulo {bound}")


class Pickup(StoryReplay):
    def resume_wait(self, ticks):
        b = self.branches
        self.until(b.dispatch, self.maps.return_pc)
        self.maps.check_wait(b.vm, ticks)
        self.cpu.reg_write(UC_ARM_REG_SP, self.maps.stack)
        self.cpu.reg_write(UC_ARM_REG_LR, self.maps.return_pc)

    def activation(self, rows):
        """Take the first of the seven black01 calls into the shared update."""
        b = self.branches
        expect("black01 slot 3", [row.target for row in rows if row.slot == 3], [0x4807])
        for gate, previous in product(range(2), repeat=2):
            flags = {0x27D8: 1, 0x27D9: 0, 0x2C0F: gate, 0x29E8: previous}
            with self.maps.isolated(), b.case(f"black01 {gate}/{previous}", flags):
                b.expect(0x480A, 0xA01, 1, start=0x4807)
                self.resume_wait(1)
                b.expect(0x4810, 0x901, 0x27D8, resume="func_ov031_02162bcc")
                b.finish(1)
                b.read(0x481A, 0x27D9, 0)
                b.expect(0x34E8, 0xA01, 90)
                self.resume_wait(90)
                b.expect(0x34EE, 0x901, 0x2C0F, resume="func_ov031_02162bcc")
                b.finish(gate)
                if gate:
                    b.expect(0x34FB, 0x900, 0x29E8, 1)
                    b.finish()
                b.read(0x3501, 0x27D8, 1)
                expect("saved DP flag", self.call("Save_GetVariable", 0x29E8, thumb=True), gate or previous)

    def roll(self, seed, result):
        b = self.branches
        self.call("srand", seed, thumb=True)
        b.expect(0x33F4, 0x900, 0x4F18, 1, start=0x608C, argument=7)
        b.finish()
        presentation(b, (0x882, 0xFFFF812C, 540))
        b.expect(0x33DE, 0xA00, 2)
        b.finish(result)

    def check_entries(self, stem, script, rows):
        branch = self.branches
        branch.bind(script)
        if stem == "black01":
            self.activation(rows)
            return
        with self.maps.isolated(), branch.case("card draw", {0x29E8: 0, 0x27E0: 1}):
            self.roll(2, 0)
            self.until(branch.returned, branch.dispatch)
            expect("card draw", self.command(branch.label, script.code, branch.vm, branch.data), (0xB00, 0x223D))
        for flag, (start, end) in enumerate(self.ranges):
            site = 0x34C1 if flag else 0x34A2
            bound = end - start + 1
            for initial, roll in ((100, 0), (MAX_DP - 1, bound - 1)):
                seed = seed_for(bound, roll)
                amount = start + roll
                flags = {0x29E8: 1 - flag, 0x27E0: 1 - flag, self.key: flag}
                with self.maps.isolated(), branch.case("bar pickup", flags), balance(branch, initial):
                    self.roll(seed, 1)
                    presentation(branch, (0x882, 0xFFFF812C, 549))
                    branch.read(0x3489, self.key, flag)
                    branch.expect(0x33DE, 0xA00, bound)
                    branch.finish(roll)
                    branch.expect(site, 0x601, amount)
                    with transaction(branch, initial, amount):
                        branch.finish()
                    branch.expect(site + 8, 0x889, amount)
                    branch.finish()
                    expect("caption value", self.word(self.state + 0x4E8), amount)
                    presentation(branch, (0x980, 0x1AB))
                    branch.expect(0x34DC, 0x882, 0xFFFF812C, 550)
                    text = check_dialogue(branch, 1, caption=("system", 0x812C, 550))
                    expect("DP placeholder", b"\\Ig00" in text, True)
                    play_caption(branch, "e", text, profile_bit=0, number=amount,
                                 continuation=(0x34DF, 0x304, 0xA33, (7,)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--melonds", type=Path, help="check the controlled English DP pickup and save")
    parser.add_argument("--fixed", type=int, choices=(30, 60), help="expected fixed DP in melonDS")
    parser.add_argument("--milestone", action="store_true", help="expect flag_27e0 in the bar's DP table")
    parser.add_argument("--activation", action="store_true", help="also check how black01 sets flag 0x29E8")
    parser.add_argument("--clear", nargs=2, type=int, metavar=("MIN", "MAX"), default=(30, 50))
    parser.add_argument("--set", nargs=2, type=int, metavar=("MIN", "MAX"), default=(50, 100))
    args = parser.parse_args()
    rom = args.rom or args.link / "yugioh2011_eur.nds"
    if args.melonds or args.fixed is not None:
        if args.activation or args.milestone:
            parser.error("--activation and --milestone require the ARM check")
        if not args.melonds or args.fixed is None:
            parser.error("--melonds requires --fixed and vice versa")
        with field_session(args.melonds, args.link, prepare(args.link), trade=True, resume=True) as (cart, root, path):
            if args.rom:
                shutil.copyfile(rom, root / "test.nds")
            play(root, args.fixed)
            check_save(cart, path.read_bytes(), 0, dp=args.fixed)
        print(f"{rom} melonDS OK: {args.fixed} DP, balance {100 + args.fixed}, empty collection, field save reloaded")
        return
    replay = Pickup(args.link, pac.nitrofs_files(rom.read_bytes()))
    replay.ranges = (args.clear, args.set)
    for low, high in replay.ranges:
        if not 1 <= low <= 127 or not low <= high <= 9999:
            parser.error("expected a minimum in 1..127 and a maximum up to 9999")
    if args.activation:
        replay.story_requests("black01", False)
        print(f"{rom} OK: black01 sets 0x29E8 when 0x2C0F is set and preserves it otherwise")
    replay.key = 0x27E0 if args.milestone else 0x29E8
    replay.story_requests("bar01", False)
    print(f"{rom} OK: bar01 card draw and flag {replay.key:#x} awards "
          f"{args.clear[0]}..{args.clear[1]} and {args.set[0]}..{args.set[1]} DP, cap and caption")


if __name__ == "__main__":
    main()
