"""Follow linked story price captions and menu input through DP comparisons and deductions.

    python tools/check_story_prices.py build/eur build/eur/shift-ov031
    python tools/check_story_prices.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import re
import unicodedata
from itertools import product
from pathlib import Path

import pac
from check_rpg_paths import StoryReplay
from check_shift import check
from check_story_choice import RESUME, play_choice
from check_story_dialogue import check_dialogue
from check_story_dp import (
    DUEL_POINTS,
    MASK,
    MAX_DP,
    PAYMENTS,
    balance,
    payment,
    script_price,
    transaction,
)
from check_story_text import play_caption
from message_text import CODECS, LANGUAGES
from unicorn import UC_HOOK_MEM_WRITE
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


def play_offer(branch, stem, menu, lang, answer, *, start=None, save=None, from_frame=False):
    options = (317, 350, 351) if stem == "bar01" else (301, 371, 356)
    initial = int(stem != "bar01" and branch.story.back_first)
    play_choice(branch.story, lang, answer, call=menu, entries=options, flags=32, initial=initial,
                start=start, save=save, from_frame=from_frame)


def accept_offer(branch, stem, call, menu, lang):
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
    play_offer(branch, stem, menu, lang, 0, from_frame=True)


class PriceReplay(StoryReplay):
    """Run only the offer windows after the normal script load and registration."""

    back_first = False

    def check_entries(self, stem, script, rows):
        branch = self.branches
        branch.bind(script)
        speaker, index, calls = OFFERS[stem]
        after = (0x888, 0x1D36, (0,)) if stem == "bar01" else (0x554, 0x182E, (1, 3))
        with self.maps.isolated():
            for (call, menu, alternate), site in zip(calls, PAYMENTS[stem], strict=True):
                price = script_price(branch, stem, site[0])
                # Enter at the first push argument setup with enough DP to pay.
                for lang, answer in product(LANGUAGES, (1, 10)):
                    label = f"{stem} {lang} menu {menu:#x} result {answer}"
                    with branch.case(label, {}), balance(branch, price), transaction(branch, price):
                        play_offer(branch, stem, menu, lang, answer, start=menu - 27)
                        branch.expect(alternate + 3, 0x600, 3, resume=RESUME)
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
                            accept_offer(branch, stem, call, menu, lang)
                        payment(branch, stem, site, price, initial, resume=RESUME)

    def verify(self, root, stems=PAYMENTS):
        self.cpu.mem_map(0x06000000, 0x20000)
        self.quoted = self.exits = 0
        for stem in stems:
            self.story_requests(stem, False)
        branch = self.branches
        cases = sum(len(PAYMENTS[stem]) for stem in stems) * len(LANGUAGES) * 2
        check("offer script returns", branch.local_captions, cases * 2)
        check("offer payments", branch.dp_paid, cases)
        check("offer refusals", branch.dp_refused, cases)
        check("alternate menu returns", self.exits, cases)
        print(f"{root} DP offers OK: {self.quoted} prices, {branch.local_captions - self.quoted} blank, "
              f"{branch.dp_paid} payments, {branch.dp_refused} refusals, {self.exits} menu exits, "
              f"{branch.local_captions + self.exits} rendered choices")


class FortuneBalanceReplay(StoryReplay):
    """Follow one English bik01 price comparison with a specified balance."""

    def check_entries(self, stem, script, rows):
        branch = self.branches
        branch.bind(script)
        site, = PAYMENTS[stem]
        price = script_price(branch, stem, site[0])
        initial = self.initial
        label = f"{stem} price {price} balance {initial}"
        with self.maps.isolated(), branch.case(label, {}), balance(branch, initial):
            self.call("func_ov031_0216b044", self.state + 0x500)
            payment(branch, stem, site, price, initial, start=site[0] - 6)
            if initial < price:
                # Supply zero for the scene helper results and skip the 20-tick wait.
                with transaction(branch, initial):
                    for request in (
                        (0x3240, 0x552, 1, 0, MASK, MASK, MASK),
                        (0x3265, 0x554, 1, 2),
                        (0x326B, 0xA01, 20),
                        (0x3EB0, 0x882, 156, 43, MASK, 0, 1),
                    ):
                        branch.cpu.mem_write(branch.data + 0x104, bytes(4))
                        branch.cpu.reg_write(UC_ARM_REG_R0, 0)
                        branch.expect(*request)
                # Caption updates advance the play clock, but cannot spend any DP.
                dp = self.addr["gSaveProfile"] + DUEL_POINTS
                writes = []
                hook = self.cpu.hook_add(UC_HOOK_MEM_WRITE, lambda uc, access, addr, size, value, data: writes.append(value),
                                         begin=dp, end=dp + 3)
                try:
                    body = check_dialogue(branch, LANGUAGES.index("e"), caption=(stem, 156, 43))
                    play_caption(branch, "e", body, profile_bit=0, continuation=(0x3EB3, 0x554, 0x182E, (1, 3)))
                finally:
                    self.cpu.hook_del(hook)
                check("DP stores during refusal", len(writes), 0)
                print(f"{label} refused, message 43: {body.decode(CODECS['e'])!r}")
            remaining = initial - price if initial >= price else initial
            check("final balance", self.word(self.addr["gSaveProfile"] + DUEL_POINTS), remaining)
            print(f"{label} OK: {remaining} DP left")

    def verify(self, initial):
        self.initial = initial
        self.cpu.mem_map(0x06000000, 0x20000)
        self.story_requests("bik01", False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked builds to check")
    parser.add_argument("--rom", type=Path, help="script and text source, defaults to the first build")
    parser.add_argument("--script", choices=PAYMENTS, help="check only one offer script")
    parser.add_argument("--back-first", action="store_true", help="expect Back selected for fortunes only")
    parser.add_argument("--balance", type=int, help="check the bik01 price gate and English refusal with this many DP")
    args = parser.parse_args()
    if args.balance is not None and (args.script != "bik01" or args.back_first or not 0 <= args.balance <= MAX_DP):
        parser.error("--balance requires --script bik01, no cursor edit and 0 to 9999999 DP")
    rom = args.rom or args.roots[0] / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(rom.read_bytes())
    for root in args.roots:
        if args.balance is not None:
            FortuneBalanceReplay(root, files).verify(args.balance)
            continue
        replay = PriceReplay(root, files)
        replay.back_first = args.back_first
        replay.verify(root, [args.script] if args.script else PAYMENTS)


if __name__ == "__main__":
    main()
