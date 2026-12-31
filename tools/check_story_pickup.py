"""Run both branches of the bar's Duel Point pickup with the linked story VM."""

import argparse
import shutil
import time
import zlib
from itertools import product
from pathlib import Path

import pac
import rpg_ws
from check_display_cells import expect
from check_melonds_exchange import STEPS, STORY, field_session, press
from check_melonds_menu_save import check_save as check_menu_save
from check_melonds_title import HEIGHT, WIDTH, run_window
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
        """Check each route, skipping earlier calls, and preserve an existing unlock."""
        b = self.branches
        expect("black01 slot 3", [row.target for row in rows if row.slot == 3], [0x4807])
        routes = (
            (0x4821, 0x27D8), (0x483B, 0x27FA), (0x4854, 0x281F), (0x486D, 0x2846),
            (0x4886, 0x2870), (0x489F, 0x289A), (0x48B8, 0x28CB),
        )
        for choice in range(len(routes) + 1):
            skipped = choice == len(routes)
            for gate, previous in product(range(2), repeat=2):
                # Opposite inputs detect a read from the wrong flag. For the two
                # bypass paths, either skip every first test or fail every second.
                enabled = int(not skipped or gate)
                flags = {0x2C0F: 1 - gate, 0x27E0: 1 - gate, self.requirement: gate,
                         0x29E8: previous, 0x2786: 0}
                for i, (_, key) in enumerate(routes):
                    flags[key] = enabled
                    flags[0x27D9 + i] = int(i < choice)
                with self.maps.isolated(), b.case(f"black01 {choice}/{gate}/{previous}", flags):
                    b.expect(0x480A, 0xA01, 1, start=0x4807)
                    self.resume_wait(1)
                    for i, (site, key) in enumerate(routes):
                        resume = "func_ov031_02162bcc" if i == 0 else None
                        b.expect(site - 0x11, 0x901, key, resume=resume)
                        b.finish(enabled)
                        if enabled:
                            b.read(site - 7, 0x27D9 + i, int(i < choice))
                        if i == choice:
                            break
                    if skipped:
                        b.read(0x48BE, 0x2786, 0)
                    else:
                        b.expect(0x34E8, 0xA01, 90)
                        expect("route to shared update", (site + 3, 0x34E3) in zip(b.ips, b.ips[1:]), True)
                        self.resume_wait(90)
                        b.expect(0x34EE, 0x901, self.requirement, resume="func_ov031_02162bcc")
                        b.finish(gate)
                        if gate:
                            b.expect(0x34FB, 0x900, 0x29E8, 1)
                            b.finish()
                        b.read(0x3501, 0x27D8, 1)
                    result = self.call("Save_GetVariable", 0x29E8, thumb=True)
                    expect("saved DP flag", result, previous if skipped else gate or previous)
                    if choice == 0 and not previous:
                        self.active[gate] = result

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
                # In activation mode, transfer the flag read back from black01 into the isolated bar case.
                flags = {0x29E8: 1 - flag, 0x27E0: 1 - flag, self.key: self.active[flag]}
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


def play_activation(root, requirement):
    """Stop at the first English message selected by the temporary flag probe."""
    steps = STEPS[:5]
    step = 0
    last = 0.0
    messages = {0x28428925: 0x41A, 0x347C1B28: 0x41B}

    def inspect(user, hwnd, image):
        nonlocal step, last
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        if step == len(steps):
            message = messages.get(crc((6, 136, 224, 166)))
            if message is not None:
                expect("black01 message", message, 0x41B if requirement == 0x27E0 else 0x41A)
                return True
        else:
            _, box, expected, _ = steps[step]
            if crc(box) == expected:
                if box == STORY and crc((55, 197, 196, 211)) != 0x515D3645:
                    return
                time.sleep(1.5 if step == 0 or box == STORY else 0.9)
                press(user, hwnd, "A", 0.13)
                last = time.monotonic()
                step += 1
                return
        if step and time.monotonic() - last > 3:
            _, box, previous, _ = steps[step - 1]
            if crc(box) == previous and (box != STORY or crc((55, 197, 196, 211)) == 0x515D3645):
                press(user, hwnd, "A", 0.13)
                last = time.monotonic()

    if not run_window(root, 110, inspect):
        raise SystemExit(f"timeout waiting for the black01 probe after {step} steps")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--melonds", type=Path, help="check the English DP pickup or black01 probe")
    parser.add_argument("--fixed", type=int, choices=(30, 60), help="expected fixed DP in melonDS")
    parser.add_argument("--milestone", action="store_true", help="expect flag_27e0 in the bar's DP table")
    activation = parser.add_mutually_exclusive_group()
    activation.add_argument("--activation", action="store_const", const=0x2C0F,
                            help="check the original black01 requirement on all seven routes")
    activation.add_argument("--activation-27e0", dest="activation", action="store_const", const=0x27E0,
                            help="check the edited black01 requirement on all seven routes")
    parser.add_argument("--clear", nargs=2, type=int, metavar=("MIN", "MAX"), default=(30, 50))
    parser.add_argument("--set", nargs=2, type=int, metavar=("MIN", "MAX"), default=(50, 100))
    args = parser.parse_args()
    rom = args.rom or args.link / "yugioh2011_eur.nds"
    if args.activation and (args.milestone or args.fixed is not None):
        parser.error("check the black01 requirement separately from --milestone and --fixed")
    if args.melonds and args.activation:
        files = pac.nitrofs_files(rom.read_bytes())
        scripts = dict(pac.parse_pac(files["Data_arc_pac/RPG_SCRIPT_J.pac"]))
        code = rpg_ws.instructions(rpg_ws.parse(scripts["black01.lzws"]).code)
        expect("black01 requirement", code[0x34EB].value, args.activation)
        expect("temporary flag probe", (code[0x3518].value, code[0x3522].value), (0x29E8, 0x3564))
        save = prepare(args.link, black=True)
        with field_session(args.melonds, args.link, save, trade=True, resume=True, rom=rom) as (cart, root, path):
            play_activation(root, args.activation)
            check_menu_save(cart.backup, path.read_bytes())
        print(f"{rom} melonDS OK: black01 probe with requirement {args.activation:#x}")
        return
    if args.melonds or args.fixed is not None:
        if args.milestone:
            parser.error("--milestone requires the ARM check")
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
    replay.active = [0, 1]
    if args.activation:
        replay.requirement = args.activation
        replay.active = [None, None]
        replay.story_requests("black01", False)
        print(f"{rom} OK: all seven black01 routes set 0x29E8 if {args.activation:#x} is set, two bypasses")
    replay.key = 0x27E0 if args.milestone else 0x29E8
    replay.story_requests("bar01", False)
    print(f"{rom} OK: bar01 card draw and flag {replay.key:#x} awards "
          f"{args.clear[0]}..{args.clear[1]} and {args.set[0]}..{args.set[1]} DP, cap and caption")


if __name__ == "__main__":
    main()
