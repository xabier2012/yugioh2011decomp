"""Resume the linked VM after the initial maps in crs01 and dae05.

Run through check_rpg_paths.py build/eur --trace-story crs01 --trace-story dae05.
"""

import struct
from contextlib import contextmanager
from dataclasses import replace
from itertools import product

import rpg_ws
from check_shift import check
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP

# Wrapper entry and IP at the low halfword store that triggers dispatch.
WRAPPERS = {
    5: (0x10A, 0x110), 6: (0x11E, 0x124), 0x80: (0x132, 0x1B7),
    0x81: (0x1C4, 0x1D3), 0x84: (0x264, 0x289), 0x308: (0xABF, 0xB01),
    0x400: (0x1686, 0x1695), 0x900: (0x1D41, 0x1D5A), 0x901: (0x1D65, 0x1D74),
}

# The English fallback has its own string in both branches.
GATE_CALLS = (
    (0x6B04, 0x6B2D, 0x6B56, 0x6B7F, 0x6BA8, 0x6BD1, 0x6BFA, 0x6C23),
    (0x6CA4, 0x6CCD, 0x6CF6, 0x6D1F, 0x6D48, 0x6D70, 0x6D98, 0x6DC0),
)


class StoryBranches:
    def __init__(self, story):
        self.story = story
        self.cpu, self.maps = story.cpu, story.maps
        addr = story.addr
        self.vm = addr["data_ov031_02198304"]
        self.dispatch = addr["func_ov031_02165678"]
        self.returned = addr["func_ov031_02162b4c"] + 0x48
        self.story_save = addr["gStorySave"]
        self.settings = addr["gSaveProfile"] + 0x2438
        self.region = addr["gGameState"] + 0x30
        self.gates = self.regions = self.releases = 0
        self.missing = []

    def report(self, root):
        if self.gates or self.missing:
            print(f"{root} crs01: {self.gates} gate loads, {len(self.missing)} missing paths")
            for path in self.missing:
                print(f"  gate lookup failed before decompression: {path}")
        if self.regions:
            print(f"{root} dae05: {self.regions} region reads, {self.releases} scripted slot releases")

    def check(self, stem, script):
        if stem not in ("crs01", "dae05"):
            return
        self.script = script
        self.base = self.story.word(self.vm + 0x28)
        self.data = self.story.word(self.vm + 0x24)
        check("last map return", self.cpu.reg_read(UC_ARM_REG_PC), self.returned)
        if stem == "crs01":
            with self.case("crs01 direct map commands", {}):
                self.map_transforms()
            for flag, language in product(range(2), range(8)):
                with self.case(f"crs01 gate {'AB'[flag]} language {language}", {0x2898: flag}):
                    self.gate(flag, language)
        else:
            writes = [row for row in rpg_ws.variable_calls(script.code) if row.call == 0x9A11]
            if len(writes) != 1 or writes[0].key != 0 or writes[0].value is None:
                raise SystemExit("dae05: expected a literal write to variable 0 at 0x9a11")
            self.assignment = writes[0].value
            for first, second in product(range(2), repeat=2):
                for region, value, left, right in (
                    (0, 0, 0, 0), (1, 19, 0, 0), (2, -1, 1, 0), (0x12340003, 32767, 1, 1),
                ):
                    flags = {0x28B9: first, 0x28C0: second, 0: value, 0x295A: left, 0x295B: right}
                    with self.case(f"dae05 flags {first}/{second} region {region:#x}", flags):
                        self.read_region(first, second, region, value, left, right)

    @contextmanager
    def case(self, label, variables):
        # The setter reuses the suspended interpreter's stack. Restore both the
        # active frame and registers before continuing the original instruction.
        self.label = label
        cpu = self.cpu
        context = cpu.context_save()
        sp = cpu.reg_read(UC_ARM_REG_SP)
        stack = bytes(cpu.mem_read(sp, self.maps.stack - sp))
        saved = bytes(cpu.mem_read(self.story_save, 0x4AC))
        settings = bytes(cpu.mem_read(self.settings, 4))
        hooks = []

        def resume():
            cpu.mem_write(sp, stack)
            cpu.context_restore(context)

        def observe(uc, access, site, size, value, user):
            if site == self.vm + 0x48:
                self.ips.append(value & 0xFFFF)
            else:
                self.results.append((site, size, value & 0xFFFFFFFF))

        with self.maps.saved_allocations():
            try:
                for key, value in variables.items():
                    self.story.call("Save_SetVariable", key, value & 0xFFFFFFFF, thumb=True)
                resume()
                for site, length in ((self.vm + 0x48, 2), (self.data + 0x104, 4)):
                    hooks.append(cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=site, end=site + length - 1))
                yield
                if self.maps.release_calls:
                    raise SystemExit(f"{label}: unexpected release {self.maps.release_calls}")
                if self.story.trace:
                    print(f"{label} OK, {self.story.word(self.story.local + 4)} overlay allocations")
            finally:
                for hook in hooks:
                    cpu.hook_del(hook)
                cpu.mem_write(self.story_save, saved)
                cpu.mem_write(self.settings, settings)
                resume()

    def expect(self, call, command, *args):
        self.ips, self.results = [], []
        self.story.until(self.returned, self.dispatch)
        actual, ip = self.story.command(self.label, self.script.code, self.vm, self.data)
        wrapper, expected_ip = WRAPPERS[command]
        check(self.label + " command", actual, command)
        check(self.label + " IP", ip, expected_ip)
        # A jump also advances past its displacement. Require the actual CALL
        # return address immediately before the wrapper, not just a visit to it.
        if (call + 3, wrapper) not in zip(self.ips, self.ips[1:]):
            raise SystemExit(f"{self.label}: missing call from {call:#x} to {wrapper:#x}")
        for i, value in enumerate(args, 1):
            check(f"{self.label} argument {i}", self.story.word(self.data + 4 * i), value)

    def finish(self, result=None):
        self.story.until(self.dispatch, self.returned)
        expected = [] if result is None else [(self.data + 0x104, 4, result & 0xFFFFFFFF)]
        if self.results != expected:
            raise SystemExit(f"{self.label}: result stores {self.results}, expected {expected}")

    def read(self, call, key, value):
        self.expect(call, 0x901, key)
        self.finish(value)

    def gate(self, flag, language):
        # Nonzero neighboring bits catch a wider shift or an unmasked read.
        self.cpu.mem_write(self.settings, struct.pack("<I", 0xA5A5F85A | language << 8))
        self.read(0x6A82, 0x2898, flag)
        self.expect(0x6C2C if flag else 0x6A8C, 5)
        self.finish(language)
        path = 0x2C00 + 0x1C * (8 * flag + language)
        self.expect(GATE_CALLS[flag][language], 0x80, 3, path, *([0] * 8))
        missing = self.story.check_model(self.label, self.script, self.dispatch, self.base, self.data,
                                         expected_slot=3, kind="gate")
        if missing:
            if language != 6 or missing != f"/RPG3D_MAP/crs01_gate_{'AB'[flag]}_KR.LZnsbmd":
                raise SystemExit(f"{self.label}: unexpected missing gate {missing}")
            self.missing.append(missing)
            return
        self.story.until(self.story.addr["func_ov031_02162c88"] + 0x10C, self.returned)
        self.gates += 1
        for layer, call in enumerate((0x6DCB, 0x6DD3, 0x6DDB), 1):
            self.expect(call, 0x84, 0, layer, 1)
            self.finish()
            # Only the selected layer of slot zero changes. Copy the reference
            # record so later cases start with the original objects.
            item = self.maps.live[0]
            slot = self.story.addr["data_ov031_021c7ac8"]
            obj = self.story.word(slot + 4 + 4 * layer)
            record = bytearray(item.records[obj])
            struct.pack_into("<II", record, 0x2A0, 1, 0)
            self.maps.live[0] = replace(item, records={**item.records, obj: bytes(record)})
            self.maps.check_live(self.maps.live)
        self.expect(0x6DE0, 0x901, 0)

    def map_transforms(self):
        # These dispatcher calls are independent of the two script continuations.
        # Slot zero has a main object and three layers. Slot one has two objects.
        story, cpu = self.story, self.cpu
        args = self.data + 4
        slots = story.addr["data_ov031_021c7ac8"]

        def send(command, *values):
            cpu.mem_write(args, struct.pack(f"<{len(values)}I", *values))
            story.call("func_ov031_02165678", command, args)

        def update(slot, offset, expected):
            item = self.maps.live[slot]
            records = item.records.copy()
            for layer in (0, 1):
                obj = story.word(slots + slot * 0x130 + 4 + layer * 4)
                record = bytearray(records[obj])
                record[offset:offset + len(expected)] = expected
                records[obj] = bytes(record)
            self.maps.live[slot] = replace(item, records=records)
            self.maps.check_live(self.maps.live)

        for slot, angle, sine in ((0, 0xABCD400F, 4096), (1, 0xC000, -4096)):
            send(0x82, slot, angle)
            update(slot, 0x30, struct.pack("<9i", 0, 0, -sine, 0, 4096, 0, sine, 0, 0))
            position = (0x1234 + slot, 0xFFFFE000, 0x34567890)
            send(0x83, slot, *position)
            update(slot, 0x18, struct.pack("<3I", *position))
        send(0x85, 0x10203040, 0x87654321)
        check("map state +0x790", story.word(story.state + 0x790), 0x10203040)
        check("map state +0x794", story.word(story.state + 0x794), 0x87654321)
        self.maps.check_live(self.maps.live)

    def read_region(self, first, second, region, value, left, right):
        self.cpu.mem_write(self.region, struct.pack("<I", region))
        self.read(0x99A9, 0x28B9, first)
        if first:
            self.read(0x99B3, 0x28C0, second)
            if not second:
                self.expect(0x99BD, 0x81, 1)
                self.finish()
                self.maps.check_single_release(1)
                self.releases += 1
        self.expect(0x99C0, 6)
        self.finish(region)
        self.regions += 1
        self.read(0x99C8, 0, value)
        stored, = struct.unpack("<H", self.cpu.mem_read(self.base + 0x37D2, 2))
        check(self.label + " saved region", stored, region & 0xFFFF)
        expected = value
        if value == 19:
            self.expect(0x99E8, 0x308, 0, 0xFFFF0000, 0, 0x14000)
        else:
            self.expect(0x9A11, 0x900, 0, self.assignment & 0xFFFFFFFF)
            self.finish()
            # Save_SetVariable deliberately excludes the most negative halfword.
            if self.assignment != -32768:
                expected = self.assignment
            self.read(0x9A17, 0x295A, left)
            if left:
                self.read(0x9A21, 0x295B, right)
            if left and not right:
                self.expect(0x9A2B, 0x400, 0x36F4)
            else:
                self.expect(0x9A50, 0x400, 0x36FA)
        current, = struct.unpack("<h", self.cpu.mem_read(self.story_save + 0x24, 2))
        check(self.label + " variable 0", current, expected)
        if self.story.trace:
            print(f"{self.label} variable 0: {value} -> {current}")
        self.maps.check_live(self.maps.live)
