"""Run both branches of the bar's Duel Point pickup with the linked story VM."""

import argparse
import shutil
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


def seed_for(bound, roll):
    """Choose the DP path on the first roll and an endpoint on the second."""
    for seed in range(1 << 20):
        first = seed * 0x41C64E6D + 12345
        second = first * 0x41C64E6D + 12345
        if first >> 16 & 1 and (second >> 16 & 0x7FFF) % bound == roll:
            return seed
    raise ValueError(f"no seed for {roll} modulo {bound}")


class Pickup(StoryReplay):
    def check_entries(self, stem, script, rows):
        branch = self.branches
        branch.bind(script)
        for flag, (start, end) in enumerate(self.ranges):
            site = 0x34C1 if flag else 0x34A2
            bound = end - start + 1
            for initial, roll in ((100, 0), (MAX_DP - 1, bound - 1)):
                seed = seed_for(bound, roll)
                amount = start + roll
                with self.maps.isolated(), branch.case("bar pickup", {0x29E8: flag}), balance(branch, initial):
                    self.call("srand", seed, thumb=True)
                    branch.expect(0x33F4, 0x900, 0x4F18, 1, start=0x608C, argument=7)
                    branch.finish()
                    presentation(branch, (0x882, 0xFFFF812C, 540))
                    branch.expect(0x33DE, 0xA00, 2)
                    branch.finish(1)
                    presentation(branch, (0x882, 0xFFFF812C, 549))
                    branch.read(0x3489, 0x29E8, flag)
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
    parser.add_argument("--clear", nargs=2, type=int, metavar=("MIN", "MAX"), default=(30, 50))
    parser.add_argument("--set", nargs=2, type=int, metavar=("MIN", "MAX"), default=(50, 100))
    args = parser.parse_args()
    rom = args.rom or args.link / "yugioh2011_eur.nds"
    if args.melonds or args.fixed is not None:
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
    replay.story_requests("bar01", False)
    print(f"{rom} OK: bar01 awards {args.clear[0]}..{args.clear[1]} and {args.set[0]}..{args.set[1]} DP, cap and caption")


if __name__ == "__main__":
    main()
