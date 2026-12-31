"""Follow the saved race variable into Klaus's repeat conversation at home."""

import struct
from functools import partial
from itertools import pairwise, product

import rpg_text
from check_display_cells import expect
from check_rpg_paths import StoryReplay
from check_story_choice import RESUME, play_choice
from check_story_dialogue import check_dialogue
from check_story_lines import (
    HOME,
    conditional_reply,
    localized_reply,
    preview,
    render,
    save_preview,
)
from check_story_race import KEY, VALUE, edit_script, victory_write
from check_story_text import play_caption
from unicorn.arm_const import UC_ARM_REG_R0

CALL = HOME.call
BLOCK = HOME.block


def home_reply(files, rom=None):
    return conditional_reply(HOME, victory_write(files), 120, rom)


def home_followup(files, rom, table=None, message=HOME.first):
    append = partial(conditional_reply, append=True)
    if table is None:
        return append(HOME, files, 120, rom)
    return localized_reply(HOME, files, table, message, rom, edit=append)


def choice_reply(scene, files, replacement, rom=None, *, extra=None):
    expect("choice scene", scene.stem, HOME.stem)
    header = b"call,speaker,message,prompt,yes\n"
    row = f"0x3be5,0xc9,52,317,{replacement}\n".encode("ascii")
    changed, source, script = edit_script(files, rom, "message_choice.csv", header, header + row,
                                          script="hom01.lzws", extra=extra)
    expect("choice extension", (len(source.code), len(script.code)), (BLOCK, BLOCK + 48))
    expected = bytearray(source.code)
    struct.pack_into("<H", expected, CALL + 1, BLOCK - CALL - 3)
    expect("only the chosen call moved", script.code[:BLOCK] == expected, True)
    expect("same script data", script.data == source.data, True)
    return changed


def home_choice(files, rom, table=None, message=HOME.first):
    if table is None:
        return choice_reply(HOME, files, 120, rom)
    return localized_reply(HOME, files, table, message, rom, edit=choice_reply)


class Home(StoryReplay):
    def __init__(self, root, files, *, message=None, original_language=None, interval=None, followup=False,
                 insert_cap=None, b_advances=True, title_52=None, followup_language=None):
        super().__init__(root, files)
        self.message = message
        self.title_52 = title_52
        self.original_language = original_language
        self.interval = interval
        self.insert_cap = insert_cap
        self.b_advances = b_advances
        self.followup = followup
        self.followup_language = followup_language
        self.pages = {}

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        expect("interaction slots", [r.slot for r in rows if r.target == 0x5570], [12, 20])
        edited = len(script.code) == BLOCK + 32
        replacement = self.message if self.message is not None else 120
        cases = [(value, None) for value in (0, VALUE, VALUE - 1, VALUE + 1)]
        if self.followup:
            expect("Klaus follow-up block", edited, True)
            if self.followup_language:
                # The screen check only needs the second page for the selected language.
                cases = [(VALUE, rpg_text.LANGUAGES.index(self.followup_language))]
            else:
                languages = rpg_text.LANGUAGES if self.message is not None else ("e",)
                cases.extend((value, rpg_text.LANGUAGES.index(lang)) for lang in languages for value in (0, VALUE))
        elif self.original_language is not None:
            expect("original script", edited, False)
            cases = [(0, rpg_text.LANGUAGES.index(self.original_language))]
        elif self.message is not None:
            for language in range(len(rpg_text.LANGUAGES)):
                with self.maps.isolated(), b.case(f"unchanged 120 {language}", {}):
                    self.call("func_ov031_0216b044", self.state + 0x500)
                    b.expect(0x3DC6, 0x882, 201, 120, 0xFFFFFFFF, 0, 1, start=0x3DBB)
                    check_dialogue(b, language, caption=(stem, 201, 120))
                cases.extend([(0, language), (VALUE, language)])
        for value, language in cases:
            flags = {0x27F9: 0, 0x27DB: 0, 0x2838: 1, 0x283A: 0, KEY: value}
            with self.maps.isolated(), b.case(f"Klaus {value:#x}", flags):
                if language is not None:
                    self.call("func_ov031_0216b044", self.state + 0x500)
                before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
                self.open_conversation(b)
                alternate = edited and value == VALUE
                twice = self.followup and alternate
                args = (201, replacement if alternate and not twice else 52, 0xFFFFFFFF, 0, 1)
                if edited:
                    b.expect(BLOCK + (4 if self.followup else 7), 0x901, KEY)
                    expect("condition call", (CALL + 3, BLOCK) in pairwise(b.ips), True)
                    b.finish(value)
                    b.results = []
                    self.until(b.returned, b.dispatch)
                    end = BLOCK + (19 if twice else 25 if alternate else 32)
                    expect("selected exit", (end, 0x1AFD) in pairwise(b.ips), True)
                    b.pending(CALL, 0x882, *args, entry=BLOCK)
                else:
                    b.expect(CALL, 0x882, *args)
                if language is not None:
                    if self.interval is not None:
                        # Supply the default from 0x021742D8 before the VM opens the box.
                        self.cpu.mem_write(self.state + 0x3DC + 0x24, struct.pack("<I", 3))
                    text = check_dialogue(b, language, caption=(stem, 201, args[1]),
                                          title_id=self.title_52 if args[1] == 52 else None)
                    lang = rpg_text.LANGUAGES[language]
                    if self.followup:
                        if twice:
                            play_caption(b, lang, text, profile_bit=0,
                                         continuation=(BLOCK + 19, 0x882, 0x1AF0, (201, replacement, 0xFFFFFFFF, 0, 1)))
                            text = check_dialogue(b, language, caption=(stem, 201, replacement),
                                                  return_pc=self.addr["func_ov031_0216bd60"] + 0x258)
                        if twice and self.message is not None:
                            self.render_line(b, lang, text, replacement)
                        else:
                            play_caption(b, lang, text, profile_bit=0, continuation=(CALL + 3, *HOME.continuation))
                        self.close_conversation(b, before, rendered=True)
                    elif self.insert_cap is not None:
                        # Keep the real box, font and continuation. Replace only the in-memory line.
                        text = b"A\\Na0001BC"
                        self.cpu.mem_write(self.addr["gCaptionBodyText"], text.ljust(rpg_text.BUFFER_SIZE, b"\0"))
                        play_caption(b, lang, text, profile_bit=0, interval=3, insert_cap=self.insert_cap,
                                     expected_updates=19 if self.insert_cap else 25, b_advances=self.b_advances,
                                     continuation=(CALL + 3, *HOME.continuation))
                    elif self.interval is not None:
                        expect("Klaus default interval", self.word(self.state + 0x3DC + 0x28), 3)
                        # English line 52 has 93 glyphs, two line feeds and a terminator.
                        play_caption(b, lang, text, profile_bit=0, interval=self.interval,
                                     expected_updates=94 * self.interval + 2, b_advances=self.b_advances,
                                     continuation=(CALL + 3, *HOME.continuation))
                    elif alternate or self.original_language is not None:
                        self.render_line(b, lang, text, args[1])
                    elif lang == "s":
                        play_caption(b, lang, text, profile_bit=0, continuation=(CALL + 3, *HOME.continuation))
                    continue
                if twice:
                    self.acknowledge(b)
                    b.ips, b.results = [], []
                    self.until(b.returned, b.dispatch)
                    expect("first return", (0x1B15, BLOCK + 19) in pairwise(b.ips), True)
                    b.pending(BLOCK + 25, 0x882, 201, replacement, 0xFFFFFFFF, 0, 1)
                self.close_conversation(b, before)

    def render_line(self, branch, lang, text, message):
        render(branch, HOME, lang, text, self.pages, message)

    def open_conversation(self, b):
        b.expect(0x55B3, 0x901, 0x27F9, start=0x5570, argument=2)
        b.finish(0)
        b.read(0x55CA, 0x27DB, 0)
        b.read(0x55E1, 0x2838, 1)
        b.read(0x55EB, 0x283A, 0)
        self.presentation(b, (0x550, 0x552, 0x554, 0xA01))

    def close_conversation(self, b, before, *, rendered=False):
        self.acknowledge(b)
        # render() already verified the return to the portrait command.
        self.presentation(b, (0xA01,) if rendered else (0x554, 0xA01), check_return=not rendered)
        b.expect(0x3BF2, 0x888, 0)
        expect("unchanged story", bytes(self.cpu.mem_read(b.story_save, 0x4AC)) == before, True)

    def acknowledge(self, b):
        self.cpu.mem_write(b.data + 0x104, bytes(4))
        self.cpu.reg_write(UC_ARM_REG_R0, 0)

    def presentation(self, b, sequence, *, check_return=False):
        for i, expected in enumerate(sequence):
            b.results, b.ips = [], []
            self.until(b.returned, b.dispatch)
            command, _ = self.command(b.label, b.script.code, b.vm, b.data)
            expect("portrait or wait", command, expected)
            if check_return and i == 0:
                expect("original return", (0x1B15, CALL + 3) in pairwise(b.ips), True)
            self.acknowledge(b)


class HomeChoice(Home):
    def __init__(self, root, files, *, message=None, caption_language=None):
        super().__init__(root, files, message=message)
        self.caption_language = caption_language

    def check_entries(self, stem, script, rows):
        self.cpu.mem_map(0x06000000, 0x20000)
        b = self.branches
        b.bind(script)
        expect("interaction slots", [r.slot for r in rows if r.target == 0x5570], [12, 20])
        flags = {0x27F9: 0, 0x27DB: 0, 0x2838: 1, 0x283A: 0, KEY: 0}
        cases = product(rpg_text.LANGUAGES, (0, 1, 10))
        if self.caption_language:
            cases = [(self.caption_language, 0)]
        for lang, answer in cases:
            with self.maps.isolated(), b.case(f"Klaus choice {lang} {answer}", flags):
                before = bytes(self.cpu.mem_read(b.story_save, 0x4AC))
                added = self.message is not None and answer == 0
                if added:
                    self.call("func_ov031_0216b044", self.state + 0x500)
                self.open_conversation(b)
                play_choice(self, lang, answer, call=BLOCK + 25, entries=(317, 350, 351), flags=32)
                # One allocation from menu setup remains live when the dialogue starts.
                menu_buffer = self.word(self.state + 0x5A8)
                expect("retained menu buffer", self.maps.heap_blocks() - self.maps.baseline, {menu_buffer})
                self.maps.baseline = self.maps.baseline | {menu_buffer}
                self.maps.script_count += 1
                expect("redirected call", (CALL + 3, BLOCK) in pairwise(b.ips), True)
                reply = self.message if added else 120 if answer == 0 else HOME.original
                b.expect(BLOCK + 45, 0x882, 201, reply, 0xFFFFFFFF, 0, 1, resume=RESUME)
                if added:
                    text = check_dialogue(b, rpg_text.LANGUAGES.index(lang), caption=(stem, 201, reply))
                    render(b, HOME, lang, text, self.pages, reply)
                self.close_conversation(b, before, rendered=added)


def control(args, files):
    if args.choice_rom:
        message = HOME.first if args.message is None else args.message
        try:
            changed = home_choice(files, args.choice_rom.read_bytes(), args.table, message)
        except (ValueError, OSError) as error:
            raise SystemExit(str(error)) from error
        story = HomeChoice(args.link, changed, message=message if args.table else None)
        story.story_requests("hom01", False)
        if args.table:
            save_preview(HOME, story, message, args.preview)
        print(f"{args.link} OK: Klaus hint in seven languages, Yes {message if args.table else 120}, "
              "No and Cancel 52, original return and story bytes")
        return
    if args.followup_rom:
        message = HOME.first if args.message is None else args.message
        try:
            changed = home_followup(files, args.followup_rom.read_bytes(), args.table, message)
        except (ValueError, OSError) as error:
            raise SystemExit(str(error)) from error
        story = Home(args.link, changed, followup=True, message=message if args.table else None)
        story.story_requests(HOME.stem, False)
        if args.table:
            save_preview(HOME, story, message, args.preview)
        print(f"{args.link} OK: Klaus line 52, then {message if args.table else 120} only on equality, "
              "original return and story bytes")
        return
    changed = home_reply(files, args.reply_rom.read_bytes() if args.reply_rom else None)
    for data in (files, changed):
        Home(args.link, data).story_requests("hom01", False)
    print(f"{args.link} OK: Klaus line 52 or 120, variable 79 and neighbors, same return and story bytes")


if __name__ == "__main__":
    preview(HOME, Home, __doc__, control=control)
