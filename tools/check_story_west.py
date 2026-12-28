"""Preview West's new victory line and check the other post-race paths."""

from itertools import pairwise

import rpg_text
from check_display_cells import expect
from check_story_dialogue import check_dialogue
from check_story_lines import WEST, preview, render
from check_story_race import KEY, Race
from check_story_text import play_caption


class West(Race):
    def __init__(self, root, files, *, message):
        super().__init__(root, files)
        self.message = message
        self.pages = {}
        self.write = False
        self.prepare_events()

    def select(self, b, result, *, start=None):
        b.expect(WEST.block + 7, 0x901, WEST.variable, start=start)
        expect("condition call", (WEST.call + 3, WEST.block) in pairwise(b.ips), True)
        b.finish(result)
        b.results = []
        self.until(b.returned, b.dispatch)
        win = result == WEST.equals
        end = WEST.block + (25 if win else 32)
        expect("condition exit", (end, 0x1AFD) in pairwise(b.ips), True)
        line = self.message if win else WEST.original
        b.pending(WEST.call, 0x882, WEST.speaker, line, 0xFFFFFFFF, 0, 1, entry=WEST.block)
        return line

    def message_call(self, b, call, args):
        if call == WEST.call:
            self.select(b, 1)
        else:
            super().message_call(b, call, args)

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        # Start before the result switch. A timeout uses 104 and 105, bypassing the edit.
        for result in (1, 2, 0):
            flags = {8: result, KEY: 123, 0x2737: 1, 0x2C0F: 0}
            with self.maps.isolated(), b.case(f"race result {result}", flags):
                self.dialogue(b, script, result)

        # Exercise the fallback directly. It is unreachable after a normal win.
        for language, lang in enumerate(rpg_text.LANGUAGES):
            for result in (2, 1):
                with self.maps.isolated(), b.case(f"West {lang} {result}", {8: result}):
                    self.call("func_ov031_0216b044", self.state + 0x500)
                    line = self.select(b, result, start=0x4C31)
                    text = check_dialogue(b, language, caption=(stem, WEST.speaker, line))
                    if result == 1:
                        render(b, WEST, lang, text, self.pages, line)
                    elif lang == "s":
                        play_caption(b, lang, text, profile_bit=0, continuation=(WEST.call + 3, *WEST.continuation))


if __name__ == "__main__":
    preview(WEST, West, __doc__)
