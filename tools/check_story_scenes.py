"""Follow the seven slot 3 scenes through dialogue, waits and the pit01 handoff.

Run with Unicorn 2.1.4, for example
    python tools/check_story_scenes.py build/eur build/eur/shift-ov031
"""

import argparse
import csv
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import rpg_ws
from check_display_cells import expect
from check_story_branches import WRAPPERS
from check_story_dialogue import check_dialogue, play_lookup
from check_story_milestones import COUNT, GATE, STAGES, Milestones
from check_story_text import JAPANESE, LATIN, play_caption
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_SP


def wait(ticks):
    return 0xA01, ticks


def line(speaker, message):
    return 0x882, speaker, message, 0xFFFFFFFF, 0, 1


def face(slot, expression):
    return 0x552, slot, expression, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF


def show(offset, slot, expression):
    return (0x550, offset, slot), face(slot, expression), (0x554, slot, 2)


def hide(*slots):
    return tuple((0x554, slot, 3) for slot in slots) + (wait(20),)


def move(actor, kind, x, z):
    return 0x320, actor, kind, x * 4096 & 0xFFFFFFFF, 0, z * 4096 & 0xFFFFFFFF, {1: 0x999, 2: 0x599}[kind]


CLOSE = (0x888, 0)

# Expected requests between the slot 3 tests and the completion write.
# These describe the dispatches, never the addresses to execute next.
SCENES = (
    (  # std04 -> 0x295A
        *show(0x339E, 1, 0), wait(20), line(34, 343), line(34, 344), line(34, 345), line(34, 346), *hide(1),
        CLOSE, (0x983, 276, 45), (0x983, 264, 45), (0x989, 45),
    ),
    (  # dae05 -> 0x295B
        *show(0x2B66, 1, 2), wait(20), line(202, 480), *show(0x2B7A, 0, 0), wait(20), line(203, 481),
        line(202, 482), *hide(0, 1), CLOSE,
    ),
    (  # sta01 -> 0x295C
        move(5, 2, 11, 68), move(6, 2, 1, 90), move(0, 2, -7, 75), wait(120), (0x312, 6, 5), (0x312, 6, 0),
        *show(0x2498, 1, 0), wait(20), line(202, 100), *show(0x24AC, 0, 0), wait(20), line(203, 101),
        face(1, 2), line(202, 102), face(0, 8), line(203, 103), line(202, 104), line(203, 105),
        line(202, 106), *hide(1), face(0, 0), line(203, 107), line(203, 108), face(0, 3), line(203, 109),
        *hide(0), *show(0x24C0, 1, 6), wait(20), line(202, 110), *hide(1), CLOSE, move(5, 2, 7, 82), wait(45),
        (0x312, 6, 5), *show(0x24D4, 0, 3), wait(20), line(203, 111), *show(0x24E8, 1, 8), wait(20),
        line(202, 112), *hide(0, 1), CLOSE, move(0, 2, -6, 83), wait(35), (0x312, 6, 0), *show(0x24FC, 1, 3),
        wait(20), line(202, 113), *show(0x2510, 0, 3), wait(20), line(203, 114), *hide(0, 1), CLOSE,
        move(6, 1, 2, 40), wait(60), (0x312, 6, 5), (0x312, 6, 0), wait(120), (0x312, 0, 5), (0x312, 5, 0),
        *show(0x2524, 1, 8), wait(20), line(202, 115), *hide(1), CLOSE, move(6, 2, 2, 63), wait(90),
        (0x312, 6, 5), (0x312, 6, 0), *show(0x2538, 0, 0), wait(20), line(203, 116), *hide(0), CLOSE,
        move(6, 2, 2, 40), wait(105), *show(0x254C, 1, 8), wait(20), line(202, 117), (0x312, 0, 5),
        (0x312, 5, 0), face(1, 2), line(202, 118), *hide(1), CLOSE, move(5, 2, 7, 40), move(0, 2, -6, 40),
        wait(150),
    ),
    (  # std03 -> 0x295D
        *show(0x27CC, 0, 2), wait(20), line(207, 120), *show(0x27E0, 1, 2), wait(20), line(202, 121),
        line(202, 122), line(207, 123), (0x901, 14), (0x889, 169), line(202, 124), *hide(0, 1), CLOSE,
    ),
    (  # pit01 -> 0x295E
        (0x104,), (0x103, 1), (0x105, 0x9000, 0x2A000, 0xFFFF1000, 0x3C000), (0x104,), (0x103, 3),
        (0x106, 0x9000, 0x9000, 0xFFFAD000, 0x3C000), move(5, 2, 25, -90), move(6, 2, 18, -75), wait(90),
        (0x30C, 3, 0, 0x4000, 0), (0x30C, 0, 0, 0x4000, 0), *show(0x2980, 1, 2), wait(20), line(205, 270),
        *show(0x2994, 0, 2), wait(20), line(206, 271), line(206, 272), *hide(0, 1), CLOSE,
        (0x30C, 5, 0, 0x8000, 0), (0x30C, 6, 0, 0x8000, 0), (0x30C, 3, 0, 0x8000, 0),
        (0x30C, 0, 0, 0x8000, 0), wait(30),
    ),
    (  # std03 -> 0x295F
        *show(0x2802, 0, 2), wait(20), line(207, 130), *show(0x2816, 1, 0), wait(20), line(202, 131),
        face(1, 2), line(202, 132), *hide(0, 1), CLOSE, (0x308, 3, 0, 0, 0), (0x308, 16, 0, 0, 0),
        (0x102, 0x282A, 1), (0x31C, 3, 4, 0x2846), (0x318, 3, 4, 0), (0x31C, 16, 4, 0x2864),
        (0x318, 16, 4, 0), wait(600), *show(0x2882, 0, 0), *show(0x2896, 1, 0), wait(20), line(195, 133),
        *hide(0, 1), CLOSE, (0x180, 1, 0, 0x28AA), (0x102, 0x28C4, 1), (0x33A, 3, 262, 0),
        (0x33A, 16, 262, 0), (0x31C, 3, 4, 0x28E0), (0x318, 3, 4, 0), (0x31C, 16, 4, 0x28FE),
        (0x318, 16, 4, 0), wait(161), (0x980, 348), wait(34), (0x980, 349), wait(120), (0x983, 262, 45),
        (0x983, 262, 45), wait(360),
    ),
    (  # pit01 -> 0x2960
        wait(60), (0x312, 0, 3), *show(0x29B6, 1, 0), wait(20), line(203, 280), *hide(1), CLOSE,
        (0x312, 3, 0), wait(60), (0x501, 2, 7, 30), wait(30), (0x400, 0x29CA), (0x104,), (0x103, 1),
        (0x105, 0, 0xFFFEE000, 0xFFB76000, 0x1000), (0x104,), (0x103, 3),
        (0x106, 0, 0x34000, 0xFFB56000, 0x1000), (0x500, 1, 7, 30), wait(30), wait(90), line(203, 281),
        line(203, 282), CLOSE, wait(90), (0x989, 60), wait(30),
    ),
)

# IP just after the low command halfword store, including the additional wrappers here.
IPS = {command: ip for command, (_, ip) in WRAPPERS.items()}
IPS.update({
    0x102: 0x356, 0x103: 0x371, 0x104: 0x382, 0x105: 0x3D8, 0x106: 0x431, 0x180: 0x5B3,
    0x312: 0xD17, 0x318: 0xEB1, 0x31C: 0xF57, 0x320: 0x1043, 0x33A: 0x1548,
    0x500: 0x16DD, 0x501: 0x170B, 0x983: 0x1E14, 0x989: 0x1EBA,
})


class Scenes(Milestones):
    def replay(self, languages, *, edited=False):
        self.languages = languages
        self.edited = edited
        self.cases = 0
        self.pages = 0
        self.ticks = 0
        self.verify({})
        expect("completed scenes", self.cases, len(languages) * (1 if edited else len(STAGES)))
        expect("map wait ticks", self.ticks, len(languages) * (371 if edited else 3230))
        expect("dialogue pages", self.pages, len(languages) * (3 if edited else 41))

    def check_entries(self, stem, script, rows):
        stages = [i for i, stage in enumerate(STAGES) if stage[0] == stem and (not self.edited or i == 6)]
        if stages:
            self.check_scenes(stem, script, rows, stages)

    def check_scenes(self, stem, script, rows, stages):
        self.branches.bind(script)
        calls = [ins for ins in rpg_ws.instructions(script.code).values()
                 if ins.text == "call target16" and ins.value == WRAPPERS[0x882][0]]
        for index in stages:
            _, slot, _, _, scene, last, _ = STAGES[index]
            expect(f"{stem} slot 3", [row.target for row in rows if row.slot == 3], [slot])
            tests = self.gate_tests(index)
            resumes = [ins.end for ins in calls if scene <= ins.offset < last]
            requests = list(SCENES[index])
            if self.edited:
                requests[0] = wait(1)
                requests[requests.index(line(203, 280))] = line(203, 281)
            expect("dialogue calls", len(resumes), sum(r[0] == 0x882 for r in requests))
            for lang in self.languages:
                key = 0x295A + index
                flags = dict.fromkeys(range(0x2959, key), 1)
                flags.update(dict.fromkeys(range(0x271F, 0x2726), 1))
                flags.update({key: 0, GATE: 0, COUNT: 0, 14: 0, 0x2711: 0, 0x2730: 0})
                label = f"{stem} {lang} {key:#x}"
                with self.maps.isolated(), self.event_case(label, flags):
                    self.play_scene(index, lang, flags, tests, requests, resumes)
                    self.cases += 1

    def play_scene(self, index, lang, flags, tests, requests, resumes):
        stem, label = STAGES[index][0], self.branches.label
        self.call("func_ov031_0216b044", self.state + 0x500)
        expect(label + " group", self.cpu.mem_read(self.state + 0x500, len(stem) + 1), stem.encode() + b"\0")
        self.enter(index, tests, flags)
        self.play(stem, lang, requests, iter(resumes))
        self.complete(index, flags)
        self.maps.check_live(self.maps.live)

    def play(self, stem, lang, requests, resumes):
        b = self.branches
        stop = self.maps.return_pc
        camera = 0
        for n, (command, *args) in enumerate(requests):
            label = f"{b.label} request {n}"
            actual = self.command(label, b.script.code, b.vm, b.data)
            expect(label, actual, (command, IPS[command]))
            expect(label + " arguments", [self.word(b.data + 4 + 4 * i) for i in range(len(args))], args)
            b.ips, b.results = [], []
            if command == 0x882:
                following, *values = requests[n + 1]
                continuation = next(resumes), following, IPS[following], values
                self.caption(stem, lang, args[0], args[1], stop, continuation)
                # The VM now returns to the BL in the frame update, not the initial slot caller.
                stop = self.addr["func_ov031_0216bd60"] + 0x258
                continue
            if command == 0xA01:
                self.until(b.dispatch, stop)
                expect(label + " cleared wait", self.word(b.data), 0)
                expect(label + " wait IP", self.word(b.vm + 0x48) & 0xFFFF, IPS[command])
                expect(label + " result stores", b.results, [])
                self.maps.check_wait(b.vm, args[0])
                self.ticks += args[0]
                stop = self.maps.return_pc
                self.cpu.reg_write(UC_ARM_REG_SP, self.maps.stack)
                self.cpu.reg_write(UC_ARM_REG_LR, stop)
                self.until(self.addr["func_ov031_02162bcc"], b.dispatch)
                continue
            if command == 0x104:
                b.finish(camera)
            elif command == 0x103:
                b.finish()
                camera = args[0]
                expect(label + " camera mask", self.word(self.state + 0x6E4), camera)
            elif command in (0x105, 0x106):
                b.finish()
                offset = 0x71C if command == 0x105 else 0x728
                vector = [self.word(self.state + offset + i) for i in (0, 4, 8)]
                up = [self.word(self.state + 0x734 + i) for i in (0, 4, 8)]
                expect(label + " camera vector", vector, args[:3])
                expect(label + " camera up", up, [0, 0x1000, 0])
            elif command == 0x901:
                b.finish(0)
            elif command in (0x888, 0x889):
                b.finish()
                if command == 0x889:
                    expect(label + " system selection", self.word(self.state + 0x4E8), args[0])
            else:
                # Acknowledge presentation calls without a live world, actors or sound driver.
                self.cpu.mem_write(b.data + 0x104, bytes(4))
                self.cpu.reg_write(UC_ARM_REG_R0, 0)
            self.until(b.returned, b.dispatch)

    def caption(self, stem, lang, speaker, message, stop, continuation):
        b = self.branches
        text = check_dialogue(b, LANGUAGES.index(lang), caption=(stem, speaker, message), return_pc=stop)
        if b"\\It" in text:
            self.pages += play_lookup(b, lang, text, 0, 169, continuation)
        else:
            self.pages += play_caption(b, lang, text, profile_bit=0, continuation=continuation)
        # Player name tags load a pair of LC sheets. The caption fixture restores
        # the previous sheet table but these allocations live until the scene ends.
        added = self.maps.heap_blocks() - self.maps.baseline
        for layer in self.maps.live:
            added.difference_update(layer.blocks)
        if added:
            expect("name tag", b"\\Na" in text, True)
            expect("caption font count", len(added), 2)
            for ptr, name in zip(sorted(added), (LATIN, JAPANESE)):
                sheet = self.caption_fonts[name]
                expect(name + " size", self.word(ptr - 12), len(sheet))
                expect(name + " pixels", self.cpu.mem_read(ptr, len(sheet)) == sheet, True)
            self.maps.baseline.update(added)
        self.maps.check_live(self.maps.live)


def edit_pit01(files):
    """Change two CSV operands, rebuild the archive, then undo both edits byte for byte."""
    archive = "Data_arc_pac/RPG_SCRIPT_J.pac"
    members = pac.parse_pac(files[archive])
    name = "pit01.lzws"
    original = dict(members)[name]

    def rebuild(blob):
        return pac.pack_pac([(key, blob if key == name else data) for key, data in members])

    with TemporaryDirectory() as temp:
        template = Path(temp) / name
        template.write_bytes(original)
        folder = Path(temp) / "source"
        output = Path(temp) / "out" / name
        rpg_ws.export(template, folder)
        listing = folder / "code.csv"
        saved = listing.read_bytes()
        with listing.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        for offset, register, before, after in (("0x5518", "ax", 60, 1), ("0x5535", "bx", 280, 281)):
            row, = [r for r in rows if r[0] == offset]
            expect(offset, row[1:], [f"mov {register}, imm16", hex(before)])
            row[2] = hex(after)
        with listing.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows(rows)
        rpg_ws.build(template, folder, output)
        edited = output.read_bytes()
        source = rpg_ws.parse(original)
        code = bytearray(source.code)
        code[0x5519], code[0x5536] = 1, 0x19
        expect("only two code bytes changed", rpg_ws.parse(edited) == replace(source, code=bytes(code)), True)
        packed = rebuild(edited)
        listing.write_bytes(saved)
        rpg_ws.build(template, folder, output)
        expect("restored pit01", output.read_bytes() == original, True)
        expect("restored script archive", rebuild(output.read_bytes()) == files[archive], True)
        return {**files, archive: packed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--all-languages", action="store_true", help="run all seven languages instead of English")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    edited = edit_pit01(files)
    languages = LANGUAGES if args.all_languages else ("e",)
    for root in args.links:
        original = Scenes(root, files)
        original.replay(languages)
        changed = Scenes(root, edited)
        changed.replay(languages, edited=True)
        print(f"{root} OK ({''.join(languages)}): {original.cases} scenes, {original.pages} pages, "
              f"{original.ticks} wait ticks, {changed.cases} edited pit01, mode 11, exact PAC restoration")


if __name__ == "__main__":
    main()
