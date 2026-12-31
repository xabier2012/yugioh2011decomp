"""Check actor 3's Talk reply at a DP threshold and preview its translations."""

import struct

import rpg_text
from check_display_cells import expect
from check_rpg_paths import RETURN, StoryReplay
from check_story_dialogue import check_dialogue
from check_story_dp import DUEL_POINTS, MAX_DP, balance, transaction
from check_story_lines import Scene, preview, render
from check_story_rewards import presentation
from check_story_text import play_caption
from unicorn.arm_const import UC_ARM_REG_R0

TALK = Scene("bik01", 0x3F58, 108, 5, 0x4AB8, (0x554, 0x182E, (1, 3)),
             """id,j,e,g,f,i,s,k
45,走る前にタイヤをチェック！,Check your tires before you ride!,Prüf vor der Fahrt die Reifen!,Vérifie tes pneus avant de partir !,Controlla le gomme prima di partire!,¡Revisa las ruedas antes de salir!,출발 전에 타이어를 확인해!
""", minimum_dp=100)


class Rider(StoryReplay):
    def __init__(self, root, files, *, message, append=False):
        super().__init__(root, files)
        self.message = message
        self.append = append
        self.pages = {}

    def menu(self, b, answer):
        self.call("func_ov031_0216b044", self.state + 0x500)
        b.expect(0x3F15, 0x886, 0, 301, 358, 359, 391, 0xFFFFFFFF, 0xFFFFFFFF, 32, start=0x49F7, argument=3)
        self.cpu.mem_write(b.data + 0x104, struct.pack("<I", answer))
        self.cpu.reg_write(UC_ARM_REG_R0, 0)
        if answer == 10:
            before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
            self.until(b.returned, RETURN)
            expect("cancelled story unchanged", self.cpu.mem_read(b.story_save, 0x4AC) == before, True)
            return
        if answer == 2:
            presentation(b, (0x883, 0x13F4, 0x138C, 47, 0xFFFFFFFF))
            return
        presentation(b, (0x550, 0x2310 if answer == 0 else 0x2324, 1))
        self.cpu.mem_write(b.data + 0x104, bytes(4))
        presentation(b, (0x552, 1, 0), (0x554, 1, 2), (0xA01, 20))
        if answer == 1:
            b.expect(0x3FB5, 0x882, 108, 1, 0xFFFFFFFF, 0, 1)
            self.cpu.reg_write(UC_ARM_REG_R0, 0)
            presentation(b, (0x554, 1, 3), (0xA01, 20), (0x888, 0))
            b.expect(0x3FCB, 0x900, 3, 0x30C)
            b.finish()
            b.expect(0x3FD4, 0x280, 0x2338, 1)

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        for language, lang in enumerate(rpg_text.LANGUAGES):
            for dp in (99, 100, MAX_DP):
                with self.maps.isolated(), b.case(f"Talk {lang} {dp}", {0x28CB: 0}), balance(b, dp):
                    self.menu(b, 0)
                    b.read(0x3F46, 0x28CB, 0)
                    b.expect(TALK.block + (8 if self.append else 10), 0x603, TALK.minimum_dp)
                    with transaction(b, dp):
                        b.finish(int(dp >= TALK.minimum_dp))
                    b.results = []
                    self.until(b.returned, b.dispatch)
                    eligible = dp >= TALK.minimum_dp
                    line = self.message if eligible and not self.append else TALK.original
                    b.pending(TALK.call, 0x882, TALK.speaker, line, 0xFFFFFFFF, 0, 1, entry=TALK.block)
                    text = check_dialogue(b, language, caption=(stem, TALK.speaker, line))
                    if self.append and eligible:
                        args = (TALK.speaker, self.message, 0xFFFFFFFF, 0, 1)
                        play_caption(b, lang, text, profile_bit=0, continuation=(TALK.block + 23, 0x882, 0x1AF0, args))
                        line = self.message
                        text = check_dialogue(b, language, caption=(stem, TALK.speaker, line),
                                              return_pc=self.addr["func_ov031_0216bd60"] + 0x258)
                    if dp == TALK.minimum_dp:
                        render(b, TALK, lang, text, self.pages, line)
                    else:
                        play_caption(b, lang, text, profile_bit=0, interval=3 if line == self.message else None,
                                     continuation=(TALK.call + 3, *TALK.continuation))
                    expect("DP after Talk", self.word(self.addr["gSaveProfile"] + DUEL_POINTS), dp)

        for flag, call, line in ((0, 0x3F7C, 10), (1, 0x3F8C, 9)):
            with self.maps.isolated(), b.case(f"later Talk {flag}", {0x28CB: 1, 0x2961: flag}):
                self.menu(b, 0)
                b.read(0x3F46, 0x28CB, 1)
                b.read(0x3F60, 0x28CB, 1)
                b.read(0x3F6A, 0x2961, flag)
                b.expect(call, 0x882, TALK.speaker, line, 0xFFFFFFFF, 0, 1)
        for answer in (1, 2, 10):
            with self.maps.isolated(), b.case(f"other menu result {answer}", {}):
                self.menu(b, answer)


if __name__ == "__main__":
    preview(TALK, Rider, __doc__)
