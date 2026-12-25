"""Compare linked story price captions with their DP comparisons and deductions.

    python tools/check_story_prices.py build/eur build/eur/shift-ov031
    python tools/check_story_prices.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import re
import struct
import unicodedata
from itertools import product
from pathlib import Path

import pac
from check_rpg_paths import StoryReplay
from check_shift import check
from check_story_dialogue import check_dialogue
from check_story_dp import MASK, PAYMENTS, balance, payment, script_price, transaction
from check_story_text import play_caption
from message_text import CODECS, LANGUAGES
from unicorn.arm_const import UC_ARM_REG_R0

# Speaker, local message and dialogue call, menu call and alternate path in PAYMENTS order.
OFFERS = {
    "bar01": (22, 178, ((0x3E92, 0x3EBB, 0x3F34), (0x3F71, 0x3F9A, 0x4013),
                        (0x4050, 0x4079, 0x4100), (0x414B, 0x4174, 0x422B),
                        (0x4284, 0x42AD, 0x4381))),
    "bik01": (156, 35, ((0x3859, 0x388A, 0x3EC8),)),
    "bik02": (158, 35, ((0x3841, 0x3872, 0x3EB0),)),
    "car01": (152, 55, ((0x37A2, 0x37D3, 0x3E11),)),
    "car02": (154, 40, ((0x39C8, 0x39F9, 0x4037),)),
}


def check_amount(label, stem, lang, body, price):
    """Match one literal DP amount, including full-width digits and letters."""
    if stem == "bar01" and lang == "k" and not body:
        return False  # The unedited Korean entry has no text.
    text = unicodedata.normalize("NFKC", body.decode(CODECS[lang]))
    amounts = re.findall(r"(?<![\d+\-\u2212])(?<!\d[., ])([0-9]+) *DP", text)
    if amounts != [str(price)]:
        raise SystemExit(f"{label}: found DP amounts {amounts}, expected {price}")
    return True


def menu_result(branch, stem, menu, result, *, start=None):
    """Verify all eight arguments and supply the word read by the menu wrapper."""
    options = (317, 350, 351) if stem == "bar01" else (301, 371, 356)
    branch.expect(menu, 0x886, 0, *options, MASK, MASK, MASK, 32, start=start)
    branch.cpu.mem_write(branch.data + 0x104, struct.pack("<I", result))
    branch.cpu.reg_write(UC_ARM_REG_R0, 0)


def accept_offer(branch, stem, call, menu):
    """Follow the script from the first request after confirmation up to the menu return."""
    branch.results = []
    if stem != "bar01":
        # Supply zero for the actor query and skip the 20-tick wait.
        branch.cpu.reg_write(UC_ARM_REG_R0, 0)
        branch.expect(0x32F6, 0xA01, 20)
        branch.cpu.reg_write(UC_ARM_REG_R0, 0)
        branch.expect(call + 13, 0x888, 0)
    branch.finish()
    branch.expect(menu - 30, 0x600, 2)
    branch.cpu.reg_write(UC_ARM_REG_R0, 0)
    menu_result(branch, stem, menu, 0)


class PriceReplay(StoryReplay):
    """Run only the offer windows after the normal script load and registration."""

    def check_entries(self, stem, script, rows):
        branch = self.branches
        branch.bind(script)
        speaker, index, calls = OFFERS[stem]
        after = (0x888, 0x1D36, (0,)) if stem == "bar01" else (0x554, 0x182E, (1, 3))
        with self.maps.isolated():
            for (call, menu, alternate), site in zip(calls, PAYMENTS[stem], strict=True):
                price = script_price(branch, stem, site[0])
                # Enter at the first push argument setup with enough DP to pay.
                for answer in (1, 10):
                    label = f"{stem} menu {menu:#x} result {answer}"
                    with branch.case(label, {}), balance(branch, price), transaction(branch, price):
                        menu_result(branch, stem, menu, answer, start=menu - 27)
                        branch.expect(alternate + 3, 0x600, 3)
                        if alternate not in branch.ips or site[0] in branch.ips or site[0] - 6 in branch.ips:
                            raise SystemExit(f"{label}: expected the exit at {alternate:#x} without a price check")
                        self.exits += 1
                for lang, profile, initial in product(LANGUAGES, (0, 1), (price, price - 1)):
                    label = f"{stem} {call:#x} {lang} profile {profile} balance {initial}"
                    with branch.case(label, {}), balance(branch, initial):
                        self.call("func_ov031_0216b044", self.state + 0x500)
                        branch.expect(call, 0x882, speaker, index, MASK, 0, 1, start=call - 11)
                        body = check_dialogue(branch, LANGUAGES.index(lang), caption=(stem, speaker, index))
                        if check_amount(label, stem, lang, body, price):
                            self.quoted += 1
                        play_caption(branch, lang, body, profile_bit=profile, continuation=(call + 3, *after))
                        with transaction(branch, initial):
                            accept_offer(branch, stem, call, menu)
                        payment(branch, stem, site, price, initial)

    def verify(self, root):
        self.quoted = self.exits = 0
        for stem in PAYMENTS:
            self.story_requests(stem, False)
        branch = self.branches
        check("offer script returns", branch.local_captions, 252)
        check("offer payments", branch.dp_paid, 126)
        check("offer refusals", branch.dp_refused, 126)
        check("alternate menu returns", self.exits, 18)
        print(f"{root} DP offers OK: {self.quoted} prices, {branch.local_captions - self.quoted} blank, "
              f"{branch.dp_paid} payments, {branch.dp_refused} refusals, {self.exits} menu exits")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked builds to check")
    parser.add_argument("--rom", type=Path, help="script and text source, defaults to the first build")
    args = parser.parse_args()
    rom = args.rom or args.roots[0] / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(rom.read_bytes())
    for root in args.roots:
        PriceReplay(root, files).verify(root)


if __name__ == "__main__":
    main()
