"""Replay the route to flag 0x27E0 and all direct milestone calls in the linked story VM.

Run with Unicorn 2.1.4, for example
    python tools/check_story_milestones.py build/eur build/eur/shift-ov031
"""

import argparse
import struct
from collections import Counter
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pac
import rpg_ws
from check_display_cells import expect
from check_rpg_paths import Replay, StoryReplay
from check_story_save import DUEL_POINTS, LOCK, PROFILE_SIZE, STORY_SIZE, StorySave
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
)

# Script, slot 3, prerequisite read, scene call and target, final write, next script argument.
STAGES = (
    ("std04", 0x9399, 0x9607, 0x9618, 0x6A41, 0x6AB2, 0x33B0),
    ("dae05", 0xB8D8, 0xBA91, 0xBAA2, 0x7773, 0x77CA, 0x2B8E),
    ("sta01", 0x61F5, 0x6243, 0x6254, 0x4017, 0x4465, 0x2560),
    ("std03", 0x5E84, 0x615B, 0x616C, 0x47CA, 0x488B, 0x27F4),
    ("pit01", 0x92AF, 0x94CD, 0x94DE, 0x5341, 0x5507, 0x29A8),
    ("std03", 0x5E84, 0x6174, 0x6185, 0x489A, 0x4A42, 0x291C),
    ("pit01", 0x92AF, 0x94E6, 0x94F7, 0x5516, 0x561A, None),
)

WEST_FLAG = 0x27E9
GATE = 0x27E0
COUNT = 46
FLAGS = (
    0x27E9, 0x27EC, 0x27F2, 0x27FA, 0x2817, 0x281C, 0x281F, 0x2837, 0x2840, 0x2846,
    0x2860, 0x2867, 0x2868, 0x286D, 0x2870, 0x2888, 0x288D, 0x2896, 0x289A, 0x28B0,
    0x28B5, 0x28C0, 0x28C8, 0x28CB, 0x28EF, 0x2901, 0x291A, 0x292A, 0x293A, 0x2954, GATE,
)
EMPTY = b"\x00\xc0\xff" * 0x299


def fixed_date(cpu, pc, size, user):
    # Sunday, January 2, 2000. Keep the linked date conversion and event ordering.
    cpu.mem_write(cpu.reg_read(UC_ARM_REG_R0), struct.pack("<4I", 0, 1, 2, 0))
    cpu.reg_write(UC_ARM_REG_R0, 0)
    cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))


class Milestones(StoryReplay):
    def prepare_events(self, *, stamp_west=True):
        self.stamp_west = stamp_west
        self.profile = self.addr["gSaveProfile"]
        self.stamps = self.profile + 0x2ACC
        date = self.addr["RTC_GetDate"]
        self.cpu.hook_add(UC_HOOK_CODE, fixed_date, begin=date, end=date)
        # The local initializer has an anonymous @number in the map.
        # Follow the ARM literal load that supplies the stack copy.
        load = self.addr["StoryCmd_SetMilestone"] + 8
        insn = self.word(load)
        expect("milestone table LDR", insn & 0xFFFF0000, 0xE59F0000)
        table = self.cpu.mem_read(self.word(load + 8 + (insn & 0xFFF)), 128)
        expect("command 0x902 keys", struct.unpack("<32I", table), (*FLAGS, COUNT))
        expect("unset stamp", self.call("SaveEvent_OnDay", 1023, 0xFFFFFFFF, thumb=True) & 0xFFFFFF, 0xFFC000)

    def verify(self, root, sites, *, stamp_west=True, skip_kch01=False):
        self.prepare_events()
        self.root = root
        self.sites = sites
        for stem in sorted(set(sites) | {stage[0] for stage in STAGES}):
            self.stamp_west = stamp_west and not (skip_kch01 and stem == "kch01")
            self.story_requests(stem, False)

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        with self.maps.isolated():
            for i, stage in enumerate(STAGES):
                if stage[0] == stem:
                    expect(f"{stem} slot 3", [row.target for row in rows if row.slot == 3], [stage[1]])
                    self.select(i)
                    self.ending(i)
            for site in self.sites.get(stem, ()):
                self.milestone(stem, site)
                if site.key == WEST_FLAG:
                    self.west_history(stem, site)
            if stem == "pit01":
                self.boundaries()

    def gate_tests(self, index):
        stem, slot, read, _, _, _, _ = STAGES[index]
        key = 0x295A + index
        b = self.branches
        tests = [r for r in rpg_ws.variable_calls(b.script.code) if slot <= r.call <= read + 10]
        expect(f"{stem} gate", [(r.call, r.key) for r in tests[-2:]], [(read, key - 1), (read + 10, key)])
        return tests

    def enter(self, index, tests, flags, *, pending=False):
        """Start at slot 3 and stop at the first command on the selected path."""
        _, slot, _, call, scene, _, _ = STAGES[index]
        key = 0x295A + index
        b = self.branches
        # Each earlier pair tests its completion bit only if the prerequisite is set.
        for i, test in enumerate(tests):
            if i % 2 and not flags.get(tests[i - 1].key):
                continue
            if pending and not i:
                # The map loader already started slot 3. Preserve the live VM frame.
                b.results = []
                b.pending(test.call, 0x901, test.key)
            else:
                b.expect(test.call, 0x901, test.key, start=slot if not i else None)
            b.finish(flags.get(test.key, 0))
        self.until(b.returned, b.dispatch)
        taken = (call + 3, scene) in zip(b.ips, b.ips[1:])
        expect(b.label + " scene", taken, flags[key - 1] == 1 and flags[key] == 0)
        return taken

    def select(self, index):
        stem, _, read, call, _, _, _ = STAGES[index]
        key = 0x295A + index
        b = self.branches
        tests = self.gate_tests(index)
        for previous, done in ((0, 0), (1, 0), (1, 1), (0, 1)):
            flags = dict.fromkeys(range(0x2959, key - 1), 1)
            flags.update({key - 1: previous, key: done})
            with b.case(f"{stem} {key:#x} gate {previous}/{done}", flags):
                if not self.enter(index, tests, flags):
                    # Intermediate branches also skip a short jump after the call.
                    skip = call + (5 if key in (0x295B, 0x295D, 0x295E) else 3)
                    source = call if previous else read + 7
                    expect(b.label + " skip", (source, skip) in zip(b.ips, b.ips[1:]), True)

    def ending(self, index):
        """Restart after the cutscene, keeping the final write and next map request together."""
        stem, _, _, _, _, call, _ = STAGES[index]
        key = 0x295A + index
        b = self.branches
        flags = dict.fromkeys(range(0x271F, 0x2726), 1)
        flags.update({key - 1: 1, key: 0, GATE: 0, COUNT: 0})
        with self.event_case(f"{stem} {key:#x} ending", flags):
            b.ips, b.results = [], []
            self.start_map_window(call - 6, b.data)
            self.complete(index, flags)

    def complete(self, index, flags):
        """The first completion write must already be pending at the dispatcher."""
        _, _, _, _, _, call, path = STAGES[index]
        key = 0x295A + index
        b = self.branches
        b.pending(call, 0x900, key, 1)
        b.finish()
        if path is not None:
            name = f"data/{STAGES[index + 1][0]}.ws\0".encode("ascii")
            expect("script path", self.cpu.mem_read(b.base + path, len(name)), name)
            b.expect(call + 9, 0x280, path, 1)
            b.finish()
            expect("requested path", self.cpu.mem_read(b.story_save + 4, len(name)), name)
            expect("map request", self.word(self.state + 0x77C), 1)
            self.variables({**flags, **dict.fromkeys(range(0x2720, 0x2725), 0), key: 1})
            self.events(())
        else:
            b.expect(0x5623, 0x902, GATE, 1)
            b.finish()
            writes = {0x2C0F: 1, 0x4E83: 1, 0x4E7D: 1, 0x4E2F: 1, 0x4E70: 1, 13: 51}
            for i, (dest, value) in enumerate(writes.items()):
                b.expect(0x562C + 9 * i, 0x900, dest, value)
                b.finish()
            self.post_duel()
            self.variables({**flags, key: 1, GATE: 1, **writes})
            self.events((296, 318))

    def suspend(self):
        """Follow the last pit01 request through the mode 11 setter and VM suspension."""
        b = self.branches
        mode = self.addr["data_020b910c"] + 0x2C
        signal = self.addr["data_ov031_021bca0c"]
        path = self.cpu.mem_read(b.story_save + 4, 32)
        expect("initial transition signal", self.word(signal), 0)
        b.expect(0x5660, 0xA8B, 0, 0)
        b.finish()
        self.until(b.returned, b.maps.return_pc)
        expect("post-duel mode and alternate overlay", self.word(mode), 0x1000B)
        expect("transition signal", self.word(signal), 1)
        expect("unchanged story path", self.cpu.mem_read(b.story_save + 4, 32), path)
        expect("VM suspended", self.word(b.vm + 0x14), 2)
        expect("paused IP", self.word(b.vm + 0x48) & 0xFFFF, 0x21DA)
        expect("cleared command", self.word(b.data), 0)

    def post_duel(self):
        mode = self.addr["data_020b910c"] + 0x2C
        saved = bytes(self.cpu.mem_read(mode, 4))
        try:
            self.cpu.mem_write(mode, b"\xA5" * 4)
            self.suspend()

            # Reuse the live selector at the field dispatcher's exit switch.
            # Skip field teardown and stop before the transition touches the overlay queue.
            field = self.addr["func_ov031_0215f568"]
            self.until(field + 0x78, self.addr["Overlay_RequestTransition"])
            args = tuple(self.cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            expect("field exit caller", self.cpu.reg_read(UC_ARM_REG_LR), field + 0x188)
            expect("field exit destination", args, (31, 28, self.addr["func_ov031_0217e474"]))
        finally:
            self.cpu.mem_write(mode, saved)

    def variables(self, values):
        for key, value in values.items():
            expect(f"{self.branches.label} variable {key:#x}", self.call("Save_GetVariable", key, thumb=True), value)

    @contextmanager
    def event_case(self, label, flags, *, unlocked=False):
        # The standard branch fixture restores variable flags but not event history.
        with self.branches.case(label, flags):
            saved = bytes(self.cpu.mem_read(self.profile, 0x3338))
            try:
                self.cpu.mem_write(self.stamps, EMPTY)
                self.cpu.mem_write(self.profile + 0xDD, bytes((0xB2, 0xEE, 0xA7 if unlocked else 0xA3)))
                yield
            finally:
                self.cpu.mem_write(self.profile, saved)

    def events(self, indices, *, unlocked=False):
        want = bytearray(EMPTY)
        for order, event in enumerate(indices):
            want[event * 3:event * 3 + 3] = (1 | order << 14).to_bytes(3, "little")
        bits = bytes((0xB2 | (318 in indices), 0xEE, 0xA7 if unlocked or 336 in indices else 0xA3))
        expect(self.branches.label + " profile bits", self.cpu.mem_read(self.profile + 0xDD, 3), bits)
        expect(self.branches.label + " stamps", self.cpu.mem_read(self.stamps, len(want)) == want, True)

    def milestone(self, stem, site):
        b = self.branches
        key = site.key
        flags = {GATE: 0, COUNT: 21, 0x27E1: 1}
        if key != COUNT:
            flags[key] = 0
        with self.event_case(f"{stem} {site.call:#x}", flags):
            if site.value is None:
                expect("counter", key, COUNT)
                b.expect(site.call - 7, 0x901, COUNT, start=site.key_offset)
                b.finish(21)
                b.expect(site.call, 0x902, COUNT, 22)
                value, events = 22, (297, 336)
            else:
                value = 5 if key == COUNT else 1
                b.expect(site.call, 0x902, key, value, start=site.key_offset)
                skip = key == COUNT or (key == WEST_FLAG and not self.stamp_west)
                events = () if skip else (266 + FLAGS.index(key),)
                if key == GATE:
                    events += (318,)
            b.finish()
            self.variables({**flags, key: value})
            self.events(events)
            if key == WEST_FLAG:
                self.reload_west(stem)

    def reload_west(self, stem):
        # Copy the VM result into a separate CPU so cartridge I/O cannot disturb the suspended map.
        with ExitStack() as hooks:
            cart = StorySave(Replay(self.root), hooks)
            cart.store(cart.addr["gSaveLockId"], LOCK)
            cart.call("Save_ResetDirectory")
            cart.cpu.mem_write(cart.profile, bytes(self.cpu.mem_read(self.profile, PROFILE_SIZE)))
            cart.cpu.mem_write(cart.story, bytes(self.cpu.mem_read(self.branches.story_save, STORY_SIZE)))
            before = cart.backup.copy()
            amount = cart.word(cart.profile + DUEL_POINTS)
            expect(f"{stem} commit", cart.call("Save_CommitStory"), 0)
            cart.check_commit(0, amount, before)
            expect(f"{stem} signature", cart.call("Save_WriteSignature"), 0)
            cart.cpu.mem_write(cart.story, bytes(STORY_SIZE))
            cart.load_copy(1, amount, False)
            expect(f"{stem} West flag after load", cart.call("Save_GetVariable", WEST_FLAG), 1)
            expect(f"{stem} counter after load", cart.call("Save_GetVariable", COUNT), 21)
            expect(f"{stem} event history after load",
                   cart.cpu.mem_read(cart.profile + 0x2ACC, len(EMPTY)) == self.cpu.mem_read(self.stamps, len(EMPTY)), True)

    def west_history(self, stem, site):
        b = self.branches
        expect(f"{stem} script source", b.script.source, f"src\\{stem}.ws".encode("ascii"))
        for done, count in ((0, 22), (0, 21), (1, 21), (1, 22)):
            flags = {WEST_FLAG: done, COUNT: count}
            with self.event_case(f"{stem} West done={done}, count={count}", flags):
                # An existing pair reveals a refresh even with a fixed date.
                prior = (266, 267) if count == 21 else ()
                if prior:
                    self.cpu.mem_write(self.stamps + 266 * 3, b"\x01\x00\x00\x01\x40\x00")
                b.expect(site.call, 0x902, WEST_FLAG, 1, start=site.key_offset)
                b.finish()
                self.variables({WEST_FLAG: 1, COUNT: count})
                if not done and self.stamp_west:
                    prior = (267, 266) if prior else (266,)
                self.events(prior + ((297, 336) if count == 22 else ()))

    def west_boundaries(self, code):
        # The threshold must still fire after the first flag. With an existing
        # date, a normal update moves 266 behind 267. Skipping it keeps both.
        b = self.branches
        for prior in (False, True):
            count = 21 if prior else 22
            flags = {WEST_FLAG: 0, COUNT: count}
            with self.event_case(f"West, existing date={prior}", flags):
                if prior:
                    self.cpu.mem_write(self.stamps + 266 * 3, b"\x01\x00\x00\x01\x40\x00")
                self.cpu.mem_write(code + 0x561E, struct.pack("<H", WEST_FLAG))
                self.cpu.mem_write(code + 0x5621, struct.pack("<H", 1))
                b.expect(0x5623, 0x902, WEST_FLAG, 1, start=0x561D)
                b.finish()
                self.variables({WEST_FLAG: 1, COUNT: count})
                if prior:
                    self.events((267, 266) if self.stamp_west else (266, 267))
                else:
                    self.events((266, 297, 336) if self.stamp_west else (297, 336))

    def boundaries(self):
        # Change only the two literal operands in the loaded pit01 code buffer.
        # An unknown key still tests the counter. A set flag ignores even a clear.
        b = self.branches
        code = self.word(b.vm + 0x30)
        self.west_boundaries(code)
        for key, value, gate, count, unlocked, events in (
            (GATE, 0, 1, 21, False, ()),
            (GATE, 1, 1, 22, False, (297, 336)),
            (GATE, 1, 0, 22, False, (296, 318, 297, 336)),
            (0x27E1, 1, 0, 21, False, ()),
            (0x27E1, 1, 0, 22, False, (297, 336)),
            (COUNT, 21, 0, 20, False, ()),
            (COUNT, 23, 0, 22, True, ()),
        ):
            flags = {GATE: gate, COUNT: count, 0x27E1: 0}
            label = f"pit01 {key:#x}={value}, gate {gate}, count {count}"
            with self.event_case(label, flags, unlocked=unlocked):
                self.cpu.mem_write(code + 0x561E, struct.pack("<H", key))
                self.cpu.mem_write(code + 0x5621, struct.pack("<H", value))
                b.expect(0x5623, 0x902, key, value, start=0x561D)
                b.finish()
                if key in (GATE, COUNT):
                    flags[key] = value if key == COUNT else 1
                self.variables(flags)
                self.events(events, unlocked=unlocked)


def find_sites(files):
    sites = {}
    counts = Counter()
    for name, blob in pac.parse_pac(files["Data_arc_pac/RPG_SCRIPT_J.pac"]):
        if not name.endswith(".lzws"):
            continue
        calls = [r for r in rpg_ws.variable_calls(rpg_ws.parse(blob).code) if r.milestone]
        if calls:
            sites[name[:-5]] = calls
            counts.update((r.key, r.value) for r in calls)
    expected = Counter({(flag, 1): 2 for flag in FLAGS})
    expected.update({(GATE, 1): 1, (COUNT, 5): 1, (COUNT, None): 23})
    west = {(stem, r.call) for stem, calls in sites.items() for r in calls if r.key == WEST_FLAG}
    expect("West milestone sites", west, {("kch01", 0x3B57), ("s_0010", 0x4C0D)})
    expect("milestone scripts", len(sites), 31)
    expect("milestone operands", counts, expected)
    return sites


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--without-west-stamp", action="store_true", help="expect STAMP_WEST set to FALSE")
    mode.add_argument("--without-kch01-stamp", action="store_true", help="skip West's stamp only in kch01")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    sites = find_sites(files)
    for root in args.links:
        Milestones(root, files).verify(root, sites, stamp_west=not args.without_west_stamp,
                                       skip_kch01=args.without_kch01_stamp)
        print(f"{root} OK: 28 slot 3 branches, 7 scene endings, mode 11, 87 milestones in 31 scripts, "
              "17 boundary cases and both West saves")


if __name__ == "__main__":
    main()
