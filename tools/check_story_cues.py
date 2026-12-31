"""Check all field sound commands and the two requests at the end of the second std03 scene.

The linked ARM code stops at the sound library. No audio is played.
"""

import argparse
import struct
from dataclasses import replace
from pathlib import Path

import pac
import rpg_ws
from check_display_cells import ARGS, expect
from check_rpg_paths import SOURCE, StoryReplay
from check_story_dispatch import handlers
from check_story_sound import expected_cue
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

START = "func_02034b80"
TRACK = "func_02034df4"
STOP = "func_02033b5c"
LEVEL = "func_02035d38_unk"
PARAMETER = "func_02035fc0"
LIBRARY = {START: 4, TRACK: 4, STOP: 2, LEVEL: 3, PARAMETER: 3, "func_020360f0": 4, "func_020362e4": 2}


def cue_sites(code):
    """Report direct calls with an immediate MOV AX, checking the wrapper in each script."""
    signature = rpg_ws.ax_wrapper((len(code) + 1) & 14, 0x980)
    if code.count(signature) != 1:
        raise ValueError("expected one command 0x980 wrapper")
    target = code.index(signature)
    instructions = rpg_ws.instructions(code)
    for pc, ins in instructions.items():
        if ins.text == "call target16" and ins.value == target:
            if pc - 3 not in instructions or instructions[pc - 3].text != "mov ax, imm16":
                raise ValueError(f"expected a literal cue before {pc:#x}")
            yield pc, instructions[pc - 3].value


def check_sites(files):
    sites = []
    for name, blob in pac.parse_pac(files["Data_arc_pac/RPG_SCRIPT_J.pac"]):
        if name.endswith(".lzws"):
            sites.extend((name, pc, cue) for pc, cue in cue_sites(rpg_ws.parse(blob).code))
    expect("direct cue requests", len(sites), 1340)
    expect("std03 pair", [s for s in sites if s[2] in (348, 349)],
           [("std03.lzws", 0x4A0F, 348), ("std03.lzws", 0x4A1B, 349)])


def short_wait(code):
    """Replace only the immediate of the wait between cues 348 and 349."""
    expect("std03 wait operand and call", code[0x4A12:0x4A18], b"\xb8\x22\0\xe8\x21\xd5")
    return code[:0x4A13] + b"\x0c" + code[0x4A14:]


def check_short_wait(files, edited):
    archive = "Data_arc_pac/RPG_SCRIPT_J.pac"
    members = dict(pac.parse_pac(files[archive]))
    script = rpg_ws.parse(members["std03.lzws"])
    members["std03.lzws"] = replace(script, code=short_wait(script.code)).pack()
    actual = pac.nitrofs_files((edited / "yugioh2011_eur.nds").read_bytes())
    expect("only std03 wait changed", actual == {**files, archive: pac.pack_pac(list(members.items()))}, True)
    return actual


def cue_request(cue):
    return expected_cue(cue, enabled=False)


class SoundCommands(StoryReplay):
    def intercept_sound(self, cpu, pc, size, name):
        self.calls.append((name, *(cpu.reg_read(reg) for reg in ARGS[:LIBRARY[name]])))
        cpu.reg_write(ARGS[0], 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def verify(self, mapping, skip, *, ticks=34):
        self.ticks = ticks
        self.skip = skip
        self.calls = []
        for name in LIBRARY:
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.intercept_sound, name, begin=pc, end=pc)
        self.story_requests("std03", False)
        self.commands(mapping)

    def wait(self, site, ticks):
        b = self.branches
        b.expect(site, 0xA01, ticks)
        self.until(b.dispatch, self.maps.return_pc)
        expect("cleared wait", self.word(b.data), 0)
        self.maps.check_wait(b.vm, ticks)
        self.cpu.reg_write(UC_ARM_REG_SP, self.maps.stack)
        self.cpu.reg_write(UC_ARM_REG_LR, self.maps.return_pc)

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        with self.maps.isolated(), b.case("std03 cue pair", {0x295F: 0}):
            b.expect(0x4A0F, 0x980, 348, start=0x4A0C)
            self.calls.clear()
            b.finish()
            expect("first cue", self.calls, [] if self.skip else cue_request(348))
            self.calls.clear()
            self.wait(0x4A15, self.ticks)
            b.expect(0x4A1B, 0x980, 349, resume="func_ov031_02162bcc")
            b.finish()
            self.wait(0x4A21, 120)
            expect("next cue", self.calls, cue_request(349))
            self.calls.clear()
            b.expect(0x4A2A, 0x983, 262, 45, resume="func_ov031_02162bcc")
            b.finish()
            b.expect(0x4A33, 0x983, 262, 45)
            b.finish()
            self.wait(0x4A39, 360)
            expect("stop requests", self.calls, [(STOP, 262, 45)] * 2)
            b.expect(0x4A42, 0x900, 0x295F, 1, resume="func_ov031_02162bcc")
            b.finish()
            b.expect(0x4A4B, 0x280, 0x291C, 1)
            b.finish()
            expect("next map", self.cpu.mem_read(b.story_save + 4, 14), b"data/pit01.ws\0")
            expect("map requested", self.word(self.state + 0x77C), 1)
            expect("scene complete", self.call("Save_GetVariable", 0x295F, thumb=True), 1)

    def commands(self, mapping):
        track = self.state + 0x768
        flags = self.addr["data_ov031_021b89cc"] + 0x4D
        self.cpu.mem_write(track, struct.pack("<I", 39))

        def command(op, args, expected, current=39):
            self.calls.clear()
            self.cpu.mem_write(flags, b"\xA5" * 6)
            self.cpu.mem_write(SOURCE, struct.pack("<3I", *args, *([0xDEADBEEF] * (3 - len(args)))))
            self.call(mapping[op], SOURCE)
            expect(f"command {op:#x}", self.calls, expected)
            expect("track", self.word(track), current)
            want = b"\xA5\0\xA5\xA5\0\xA5" if op in (0x985, 0x986) else b"\xA5" * 6
            expect("track flags and neighbors", self.cpu.mem_read(flags, 6), want)

        command(0x980, (347,), cue_request(347))
        command(0x981, (348,), [(STOP, 0x08F00001, 0)])
        command(0x982, (348, 7), [(START, 348, 0xFFFFFFFF, 7, 1)])
        command(0x983, (262, 45), [(STOP, 262, 45)])
        command(0x984, (348, 36), [(LEVEL, 348, 36, 0)])
        command(0x985, (40,), [(TRACK, 40, 0x2001, 0, 0), *cue_request(40)[1:]], 40)
        command(0x986, (39, 7, 11), [(TRACK, 39, 0x2001, 7, 11), *cue_request(39)[1:]])
        command(0x987, (), [(STOP, 0x08F00000, 0)])
        command(0x988, (), [(STOP, 39, 60)])
        command(0x989, (45,), [(STOP, 39, 45)])
        command(0x98A, (39, 70), [(LEVEL, 39, 70, 0)])
        command(0x98B, (348, 0x1234), [(PARAMETER, 348, 0x34, 0)])
        command(0x985, (0x10000000,), [(STOP, 0x08F00000, 0)], 0xFFFFFFFF)
        command(0x986, (0xFFFFFFFF, 7, 11), [(STOP, 0x08F00000, 0)], 0xFFFFFFFF)
        self.calls.clear()
        self.call("Story_PlayCue", 348)
        expect("shared cue outside 0x980", self.calls, cue_request(348))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    edit = parser.add_mutually_exclusive_group()
    edit.add_argument("--short-wait", type=Path, metavar="PAC", help="compare a 12-tick std03 PAC to the first ROM")
    edit.add_argument("--skip-348", action="store_true", help="expect PLAY_CUE_348 set to FALSE")
    parser.add_argument("--inventory", action="store_true", help="also scan every script in the first ROM")
    args = parser.parse_args()
    mapping = handlers()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    if args.inventory:
        check_sites(files)
    ticks = 34
    if args.short_wait:
        files = check_short_wait(files, args.short_wait)
        ticks = 12
    for root in args.links:
        SoundCommands(root, files).verify(mapping, args.skip_348, ticks=ticks)
        print(f"{root} OK: 12 commands, cue 348={not args.skip_348}, {ticks}/120/360 ticks, cue 349 and pit01")


if __name__ == "__main__":
    main()
