"""Follow six BYYP map changes from the source scene to the next scene command.

Run with Unicorn 2.1.4 after building the requested links, for example
    python tools/check_story_maps.py build/eur build/eur/shift-ov031 --all-languages
"""

import argparse
import csv
import struct
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import rpg_ws
from check_display_cells import expect
from check_rpg_paths import RETURN, STACK
from check_story_entry import ENTRY, LOADER, MapEntry
from check_story_milestones import STAGES
from check_story_scenes import Scenes
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

# Slot zero call, loaded layers and heap blocks kept alive by each map.
LAYERS = {
    "std04": [(0x6B8B, 1, 1)],
    "dae05": [(0x9979, 4, 16), (0x99A0, 2, 6)],
    "sta01": [(0x590B, 4, 22), (0x5932, 2, 8), (0x5959, 2, 8), (0x5980, 2, 8)],
    "std03": [(0x4A80, 2, 6)],
    "pit01": [(0x70C7, 4, 24)],
}


# Background call, VM argument, original and replacement stem, next command and argument.
BACKGROUNDS = {
    "dae05": (0x9A2B, 0x36F4, b"bg00", b"bg72", 0xA01, 180),
    "sta01": (0x5AB0, 0x2BA4, b"bg38", b"bg16", 0x480, 0x2BAA),
    "std03": (0x4A91, 0x297E, b"bg16", b"bg38", 0x901, 0x27D8),
    "pit01": (0x7250, 0x3418, b"bg72", b"bg00", 0x480, 0x341E),
}


class MapChanges(Scenes):
    destination = None

    def replay_changes(self, languages, *, edited=False):
        self.resource_edits = edited
        self.cpu.mem_write(self.branches.region, struct.pack("<I", 2))
        # Keep the dialogue operands unchanged even on the edited archive.
        self.languages, self.edited = languages, False
        self.cases = self.pages = self.ticks = 0
        self.loaded = {}
        self.verify({})
        expect("completed changes", self.cases, (len(STAGES) - 1) * len(languages))
        expect("four distinct BG3 loads", len(set(self.loaded.values())), 4)
        return self.loaded

    def check_entries(self, stem, script, rows):
        if self.destination is None:
            self.slots = {row.slot: row.target for row in rows}
            indices = [i for i, stage in enumerate(STAGES[:-1]) if stage[0] == stem]
            self.check_scenes(stem, script, rows, indices)
            return
        expect("new script", stem, self.destination)
        expect("destination slot 3", [row.target for row in rows if row.slot == 3], [STAGES[self.index + 1][1]])
        cpu, addr = self.cpu, self.addr
        # The startup script returned to the file loader. Let it finish case 4.
        self.until(addr["func_ov031_0216ad84"] + 0x118, RETURN)
        expect("after load", self.word(self.state + 0x48), 5)
        expect("cleared request", self.word(self.state + 0x77C), 0)
        expect("restored stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        entry = addr[ENTRY]
        # All five scripts register slots 0 and 1 at the same address.
        # Check both sides of the selector before comparing the target IP.
        selector = self.word(self.state + 0x7A0)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.until(addr[LOADER], selector)
        expect("slot 0 selector", cpu.reg_read(UC_ARM_REG_R0), 0)
        self.until(selector, addr[LOADER] + 0x228)
        expect("slot 0 result", cpu.reg_read(UC_ARM_REG_R0), 0)
        self.until(addr[LOADER] + 0x228, entry)
        target = next(row.target for row in rows if row.slot == 0)
        expect("slot 0", cpu.reg_read(UC_ARM_REG_R0), target)
        expect("caller", cpu.reg_read(UC_ARM_REG_LR), addr[LOADER] + 0x24C)
        self.until(entry, self.branches.dispatch)
        # Take a snapshot before loading the new models. The outer reader
        # will verify and release the new script after the model check.
        with self.maps.isolated(retained=self.retained):
            self.layers(stem, script, target)
            self.background(stem, script)

    def layers(self, stem, script, target):
        b = self.branches
        ptr, base = self.word(b.vm + 0x24), self.word(b.vm + 0x28)
        expect("label", self.command(stem, script.code, b.vm, ptr), (3, 0xDD))
        self.until(b.dispatch, b.returned)
        loads = rpg_ws.map_loads(script.code, target)
        for row in loads:
            self.until(b.returned, b.dispatch)
            expect("load", self.command(stem, script.code, b.vm, ptr), (0x80, 0x1B7))
            expect("args", struct.unpack("<9I", self.cpu.mem_read(ptr + 8, 36)), row.arguments)
            self.check_model(stem, script, b.dispatch, base, ptr, expected_slot=row.slot, kind="scene")
            self.until(self.addr["func_ov031_02162c88"] + 0x10C, b.returned)
        self.maps.check_live(self.maps.live)
        actual = [(row.call, layer.count, len(layer.blocks)) for row, layer in zip(loads, self.maps.live, strict=True)]
        expect("layers for " + stem, actual, LAYERS[stem])

    def play_scene(self, index, lang, flags, tests, requests, resumes):
        self.index, self.language = index, lang
        # Keep the source models alive while playing the separate slot 3 scene.
        b = self.branches
        b.ips, b.results = [], []
        self.start_map_window(self.slots[0], b.data)
        self.layers(STAGES[index][0], b.script, self.slots[0])
        self.until(b.returned, self.addr[ENTRY] + 0x54)
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        super().play_scene(index, lang, flags, tests, requests, resumes)

    def start_map_window(self, ip, data, argument=0):
        if ip != self.slots[3]:
            return super().start_map_window(ip, data, argument)
        # Supply case 8, as the selector and loader normally clear the state
        # before running slot 3. Preserve the interpreter's actual call frame.
        cpu = self.cpu
        cpu.mem_write(self.state + 0x48, struct.pack("<I", 8))
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.until(self.addr[LOADER], self.addr[ENTRY])
        expect("slot 3", cpu.reg_read(UC_ARM_REG_R0), ip)
        expect("slot 3 caller", cpu.reg_read(UC_ARM_REG_LR), self.addr[LOADER] + 0x310)
        expect("idle slot", self.word(self.state + 0x48), 0)
        self.until(self.addr[ENTRY], self.branches.dispatch)

    def complete(self, index, flags):
        b, cpu = self.branches, self.cpu
        name = STAGES[index + 1][0]
        _, _, _, _, _, call, path = STAGES[index]
        b.pending(call, 0x900, 0x295A + index, 1)
        b.finish()
        b.expect(call + 9, 0x280, path, 1)
        expect("idle", self.word(self.state + 0x48), 0)
        b.finish()
        expect("requested", self.word(self.state + 0x77C), 1)
        expect("fade", self.word(self.state + 0x48), 1)
        self.until(b.returned, self.maps.return_pc)
        expect("stopped", self.word(b.vm + 0x14), 0)
        expect("exit", self.word(b.vm + 0x48) & 0xFFFF, 0x19)
        raw = f"data/{name}.ws\0".encode("ascii")
        expect("script path", cpu.mem_read(b.story_save + 4, len(raw)), raw)
        self.variables({**flags, **dict.fromkeys(range(0x2720, 0x2725), 0), 0x295A + index: 1})
        self.events(())
        self.exit_map()
        self.load_next(name)

    def exit_map(self):
        entered = []

        def observe(cpu, pc, size, data):
            entered.append(tuple(cpu.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_LR)))

        entry = self.addr[ENTRY]
        hook = self.cpu.hook_add(UC_HOOK_CODE, observe, begin=entry, end=entry)
        start = len(self.releases)
        live = set().union(*(item.blocks for item in self.maps.live))
        try:
            for tick in range(1, 23):
                self.call("func_ov031_0215cd7c")
                self.call("func_ov031_02169824", limit=500000)
                expect("step", self.word(self.state + 0x48), 2 if tick <= 20 else tick - 18)
                if tick < 22:
                    expect("no early release", self.releases[start:], [])
                    expect("no early slot", entered, [])
        finally:
            self.cpu.hook_del(hook)
        expect("exit slot", entered, [(self.slots[2], 0, 0, self.addr[LOADER] + 0x104)])
        expect("released once", sorted(self.releases[start:]), sorted(live))
        loop = self.addr["func_ov031_0217150c"]
        self.maps.check_released(None, [(i, loop + 0x10) for i in range(25)])

    def load_next(self, name):
        cpu = self.cpu
        old = [p for offset in (0x6B4, 0x6B8, 0x6B0) if (p := self.word(self.state + offset))]
        start = len(self.releases)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        reader = self.addr["func_ov031_0216ac20"]
        cpu.ctl_remove_cache(reader, reader + 4)
        self.run(self.addr[LOADER], reader)
        expect("old script releases", self.releases[start:], old)
        prefix = "/RPG_SCRIPT_J/" + name
        # Caption sheets outlive the old script. Keep them in the expected
        # heap baseline for both the new map and the script reader.
        self.retained = self.maps.baseline - set(old) - self.maps.blocks
        saved = self.releases, self.allocations, self.reads
        source = self.branches.script
        self.destination = name
        try:
            self.load_pair(name, reader, prefix + ".LZmes", prefix + ".LZws", retained=self.retained)
        finally:
            self.destination = None
            self.releases, self.allocations, self.reads = saved
            self.branches.script = source
        self.maps.baseline = self.maps.blocks | self.retained
        self.maps.script_count = 0

    def background(self, stem, script):
        b = self.branches
        old_data, old_base = b.data, b.base
        b.bind(script)

        # The outer scene watches the VM's IP throughout the map change.
        # Watch the new result word too if the replacement data moved.
        def observe(cpu, access, site, size, value, user):
            b.results.append((site, size, value & 0xFFFFFFFF))

        hook = None
        if b.data != old_data:
            hook = self.cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=b.data + 0x104, end=b.data + 0x107)
        try:
            self.before_background(stem)
            call, pointer, original, changed, following, argument = BACKGROUNDS[stem]
            b.backgrounds = {row.call: row for row in rpg_ws.background_calls(script)}
            name = changed if self.resource_edits else original
            expect("background", b.backgrounds[call].stem, name)
            payloads = b.background(call, pointer)
            self.until(b.returned, b.dispatch)
            expect("next", (self.word(b.data), self.word(b.data + 4)), (following, argument))
            self.maps.check_live(self.maps.live)
            if name in self.loaded:
                expect("repeat load of " + stem, self.loaded[name] == payloads, True)
            self.loaded[name] = payloads
            MapEntry(self, stem, self.index, self.language).run(argument)
        finally:
            b.data, b.base = old_data, old_base
            if hook is not None:
                self.cpu.hook_del(hook)

    def before_background(self, stem):
        b = self.branches
        if stem == "dae05":
            b.read(0x99A9, 0x28B9, 0)
            b.expect(0x99C0, 6)
            b.finish(2)
            b.read(0x99C8, 0, 0)
            b.expect(0x9A11, 0x900, 0, 21)
            b.finish()
            b.read(0x9A17, 0x295A, 1)
            b.read(0x9A21, 0x295B, 0)
        elif stem == "sta01":
            b.expect(0x5986, 6)
            b.finish(2)
            b.read(0x598E, 0, 0)
            b.expect(0x5AAA, 0x900, 0, 85)
            b.finish()
        elif stem == "std03":
            self.layer_state(0x4A8B, 2)
        elif stem == "pit01":
            for i, site in enumerate((0x70D2, 0x70DA, 0x70E2), 1):
                self.layer_state(site, i)
            b.read(0x70E7, 0, 0)
            b.expect(0x724A, 0x900, 0, 68)
            b.finish()
        else:
            raise ValueError(f"unknown map {stem}")

    def layer_state(self, call, index):
        cpu, b = self.cpu, self.branches
        b.expect(call, 0x84, 0, index, 1)
        obj = self.word(self.addr["data_ov031_021c7ac8"] + 4 + 4 * index)
        layer = self.maps.live[0]
        data = bytearray(layer.records[obj])
        expect("old", struct.unpack_from("<II", data, 0x2A0), (0, 2))
        trace = []

        def observe(uc, access, site, size, value, user):
            trace.append((uc.reg_read(UC_ARM_REG_PC), site - obj, size, value))

        watch = cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=obj, end=obj + len(data) - 1)
        try:
            b.finish()
        finally:
            cpu.hook_del(watch)
        base = self.addr["func_ov031_02172e90"]
        expect("layer writes", trace, [(base + 0x10, 0x2A0, 4, 1), (base + 0x18, 0x2A4, 4, 0)])
        struct.pack_into("<II", data, 0x2A0, 1, 0)
        layer.records[obj] = bytes(data)


# Data offsets in paths.csv, distinct from the VM's script-relative operands.
ACTOR_EDITS = {
    "sta01": [(0x2CFA, b"data/npc202.nsbmd", b"data/npc203.nsbmd"),
              (0x2D0C, b"data/npc203.nsbmd", b"data/npc202.nsbmd")],
    "pit01": [(0x1106, b"data/fA04.nsbca", b"data/fA03.nsbca"),
              (0x1116, b"data/fA03.nsbca", b"data/fA04.nsbca")],
}


def edit_rows(path, changes, data):
    saved = path.read_bytes()
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.reader(stream))
    for offset, before, after in changes:
        row, = [r for r in rows if r[0] == f"0x{offset:04x}"]
        expect("original row", row[1:], [str(len(before)), before.decode("ascii"), ""])
        row[3] = after.decode("ascii")
        data[offset:offset + len(before)] = after
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)
    return saved


def edit_maps(files):
    """Swap backgrounds and actor resources, then restore every edited CSV and the PAC."""
    archive = "Data_arc_pac/RPG_SCRIPT_J.pac"
    members = pac.parse_pac(files[archive])
    original = dict(members)
    edited, restored = {}, {}
    with TemporaryDirectory() as temp:
        for stem, (call, _, before, after, _, _) in BACKGROUNDS.items():
            name = stem + ".lzws"
            template = Path(temp) / name
            template.write_bytes(original[name])
            folder = Path(temp) / stem
            output = Path(temp) / "out" / name
            rpg_ws.export(template, folder)
            script = rpg_ws.parse(original[name])
            target, = [r for r in rpg_ws.background_calls(script) if r.call == call]
            data = bytearray(script.data)
            changes = {"backgrounds.csv": [(target.offset, before, after)]}
            if stem in ACTOR_EDITS:
                changes["paths.csv"] = ACTOR_EDITS[stem]
            saved = {folder / key: edit_rows(folder / key, rows, data) for key, rows in changes.items()}
            rpg_ws.build(template, folder, output)
            edited[name] = output.read_bytes()
            expected = replace(script, data=bytes(data))
            expect("only selected strings changed", rpg_ws.parse(edited[name]) == expected, True)
            for path, contents in saved.items():
                path.write_bytes(contents)
            rpg_ws.build(template, folder, output)
            restored[name] = output.read_bytes()
            expect("restored " + name, restored[name] == original[name], True)

    def pack(changes):
        return pac.pack_pac([(name, changes.get(name, data)) for name, data in members])

    expect("restored archive", pack(restored) == files[archive], True)
    return {**files, archive: pack(edited)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--all-languages", action="store_true", help="run all seven languages instead of English")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    changed = edit_maps(files)
    languages = LANGUAGES if args.all_languages else ("e",)
    for root in args.links:
        stock = MapChanges(root, files, extra_archives=("RPG3D",)).replay_changes(languages)
        swapped = MapChanges(root, changed, extra_archives=("RPG3D",)).replay_changes(languages, edited=True)
        expect("exchanged BG3 data", swapped == stock, True)
        print(f"{root} OK ({''.join(languages)}): {6 * len(languages)} original and "
              f"{6 * len(languages)} edited map changes through slot 3, "
              "4 backgrounds, 2 models and 2 animations exchanged, exact PAC restoration")


if __name__ == "__main__":
    main()
