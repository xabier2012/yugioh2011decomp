"""Resume the linked VM after initial maps or at selected caption calls.

Run through check_rpg_paths.py build/eur --trace-story crs01 --trace-story dae05.
"""

import struct
from contextlib import contextmanager
from dataclasses import replace
from itertools import product

import lz
import nscr
import rader_map
import rpg_refs
import rpg_ws
from check_shift import check
from check_story_dialogue import CAPTIONS, caption_cases, dialogue_cases
from check_story_dp import PAYMENTS, check_bounds, check_payments
from check_story_rewards import REWARDS, reward_cases
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

# Wrapper entry and IP at the low halfword store that triggers dispatch.
WRAPPERS = {
    5: (0x10A, 0x110), 6: (0x11E, 0x124), 0x80: (0x132, 0x1B7),
    0x81: (0x1C4, 0x1D3), 0x84: (0x264, 0x289), 0x108: (0x48A, 0x4D6),
    0x280: (0x8A8, 0x8C3), 0x308: (0xABF, 0xB01),
    0x30C: (0xBE0, 0xC22), 0x326: (0x11FC, 0x1224), 0x340: (0xB0F, 0xB78),
    0x400: (0x1686, 0x1695), 0x480: (0x16A0, 0x16AF),
    0x550: (0x1763, 0x174B), 0x551: (0x1772, 0x1781),
    0x552: (0x178C, 0x17CA), 0x554: (0x1815, 0x182E),
    0x556: (0x1853, 0x186C), 0x557: (0x1877, 0x1890),
    0x600: (0x18B5, 0x18C4), 0x601: (0x18CF, 0x18EE), 0x603: (0x1913, 0x1932),
    0x800: (0x1A1A, 0x1A20), 0x882: (0x1AFD, 0x1AF0), 0x886: (0x1C18, 0x1C77),
    0x888: (0x1D27, 0x1D36), 0x889: (0x1B15, 0x1B24),
    0x900: (0x1D41, 0x1D5A), 0x901: (0x1D65, 0x1D74), 0x902: (0x1D7F, 0x1D98),
    0x980: (0x1DA3, 0x1DB2), 0x983: (0x1DFB, 0x1E14), 0x985: (0x1E43, 0x1E52),
    0xA00: (0x1F0D, 0x1F2C), 0xA01: (0x1F39, 0x1F48), 0xA8B: (0x21C2, 0x21DA),
}

# The English fallback has its own string in both branches.
GATE_CALLS = (
    (0x6B04, 0x6B2D, 0x6B56, 0x6B7F, 0x6BA8, 0x6BD1, 0x6BFA, 0x6C23),
    (0x6CA4, 0x6CCD, 0x6CF6, 0x6D1F, 0x6D48, 0x6D70, 0x6D98, 0x6DC0),
)


def background_payloads(path, members):
    """Check the three decoded RPG2D members and return the sub BG3 payloads."""
    keys = [req.lstrip("/").lower() for req in rpg_refs.background_requests(path, False)]
    for key in keys:
        if key not in members:
            raise ValueError(f"missing background member {key}")
    colors, tiles, screen = (members[key] for key in keys)
    layout = nscr.layout(screen, tiles, colors)
    if (layout.width, layout.height, len(colors)) != (32, 24, 0x23A) or not 0x30 < len(tiles) <= 0xC030:
        raise ValueError(f"unexpected sub BG3 layout for {path!r}")
    return colors[0x28:0x228], tiles[0x30:], screen[0x24:]


class StoryBranches:
    def __init__(self, story):
        self.story = story
        self.cpu, self.maps = story.cpu, story.maps
        addr = story.addr
        self.vm = addr["gStoryVmBase"]
        self.dispatch = addr["func_ov031_02165678"]
        self.returned = addr["func_ov031_02162b4c"] + 0x48
        self.story_save = addr["gStorySave"]
        self.settings = addr["gSaveProfile"] + 0x2438
        self.region = addr["gGameState"] + 0x30
        self.gates = self.regions = self.releases = 0
        self.missing = []
        self.loads = self.transforms = self.waits = 0
        self.minimaps = self.dialogues = self.resumed = 0
        self.local_captions = self.caption_ticks = 0
        self.displays = self.card_captions = self.repeat_rewards = 0
        self.reward_frames = self.reward_releases = 0
        self.dp_rewards = self.dp_limits = self.dp_paid = self.dp_refused = 0
        self.cpu.mem_map(0x07000000, 0x1000)
        self.cpu.mem_map(0x06600000, 0x20000)
        self.cpu.mem_map(0x068A0000, 0x4000)
        self.cpu.mem_map(0x04001000, 0x1000)
        self.cpu.mem_map(0x05000000, 0x1000)
        self.cpu.mem_map(0x06200000, 0x21000)

    def report(self, root):
        if self.card_captions:
            print(f"{root} rewards: {self.displays} card displays, {self.card_captions} card caption returns, "
                  f"{self.repeat_rewards} DP caption returns, {self.reward_frames} sprite frames, "
                  f"{self.reward_releases} sprite releases")
        if self.dp_rewards or self.dp_paid:
            print(f"{root} DP: {self.dp_rewards} rewards, {self.dp_limits} boundary cases, "
                  f"{self.dp_paid} payments, {self.dp_refused} refusals")
        if self.local_captions:
            print(f"{root} local captions: {self.local_captions} script returns, {self.caption_ticks} wait ticks")
        if self.gates or self.missing:
            print(f"{root} crs01: {self.gates} gate loads, {len(self.missing)} missing paths")
            for path in self.missing:
                print(f"  gate lookup failed before decompression: {path}")
        if self.regions:
            print(f"{root} dae05: {self.regions} region reads, {self.releases} scripted slot releases, "
                  f"{self.transforms} actor transforms, {self.loads} BG3 loads, {self.waits} background waits")
            print(f"{root} dae05 resources: {self.minimaps} minimaps, {self.dialogues} dialogues in 7 languages, "
                  f"{self.resumed} caption returns")

    def bind(self, script):
        self.script = script
        self.base = self.story.word(self.vm + 0x28)
        self.data = self.story.word(self.vm + 0x24)

    def captions(self, stem, script):
        if stem not in CAPTIONS and stem not in REWARDS and stem not in PAYMENTS:
            return
        self.bind(script)
        with self.maps.isolated():
            if stem in CAPTIONS:
                caption_cases(self, stem)
            if stem in REWARDS:
                reward_cases(self, stem)
            if stem == "dae05":
                check_bounds(self)
            if stem in PAYMENTS:
                check_payments(self, stem)

    def check(self, stem, script):
        if stem not in ("crs01", "dae05"):
            return
        self.bind(script)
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
            self.backgrounds = {row.call: row for row in rpg_ws.background_calls(script)}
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
        flags = self.story.addr["gSaveProfile"] + 0x288C
        profile_flags = bytes(cpu.mem_read(flags, 32))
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
                    print(f"{label} OK, overlay counter {self.story.word(self.story.local + 4)}")
            finally:
                for hook in hooks:
                    cpu.hook_del(hook)
                cpu.mem_write(self.story_save, saved)
                cpu.mem_write(self.settings, settings)
                cpu.mem_write(flags, profile_flags)
                resume()

    def expect(self, call, command, *args, resume=None, start=None, entry=None, argument=0):
        self.ips, self.results = [], []
        if start is not None:
            self.story.start_map_window(start, self.data, argument)
        else:
            self.story.until(self.story.addr[resume] if resume else self.returned, self.dispatch)
        self.pending(call, command, *args, entry=entry)

    def pending(self, call, command, *args, entry=None):
        actual, ip = self.story.command(self.label, self.script.code, self.vm, self.data)
        wrapper, expected_ip = WRAPPERS[command]
        if entry is not None:
            wrapper = entry
        check(self.label + " command", actual, command)
        check(self.label + " IP", ip, expected_ip)
        # A jump also advances past its displacement. Require the actual CALL
        # return address immediately before the wrapper, not just a visit to it.
        if (call + 3, wrapper) not in zip(self.ips, self.ips[1:]):
            raise SystemExit(f"{self.label}: missing call from {call:#x} to {wrapper:#x}")
        for i, value in enumerate(args, 1):
            check(f"{self.label} argument {i}", self.story.word(self.data + 4 * i), value)

    def finish(self, result=None, *, limit=500000):
        self.story.until(self.dispatch, self.returned, limit=limit)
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

    def transform(self):
        # The map-only setup has no actor model bound at +0x98. Both
        # commands still update the actor record and its secondary fields.
        actor = self.story.addr["data_ov031_021bd348"]
        expected = bytearray(self.cpu.mem_read(actor, 0x3F4))
        check("unbound actor", self.story.word(actor + 0x98), 0)
        self.expect(0x99E8, 0x308, 0, 0xFFFF0000, 0, 0x14000)
        self.finish()
        for offset in (0, 0x100):
            struct.pack_into("<iii", expected, offset, -0x10000, 0, 0x14000)
        if self.cpu.mem_read(actor, len(expected)) != expected:
            raise SystemExit(f"{self.label}: unexpected position after 0x308")
        self.expect(0x9A06, 0x30C, 0, 0, 0x8000, 0)
        self.finish()
        for offset in (0xC, 0x7C):
            struct.pack_into("<H", expected, offset, 0x8000)
        if self.cpu.mem_read(actor, len(expected)) != expected:
            raise SystemExit(f"{self.label}: unexpected angle after 0x30c")
        self.transforms += 1

    def background(self, call, pointer, *, resume=None):
        self.expect(call, 0x400, pointer, resume=resume)
        story, cpu = self.story, self.cpu
        if call not in self.backgrounds:
            raise ValueError(f"{self.label}: missing literal background call at {call:#x}")
        row = self.backgrounds[call]
        check("background offset", row.offset, pointer - (self.data - self.base))
        stem = row.stem.decode("ascii")
        paths = rpg_refs.background_requests(stem, False)
        sp = cpu.reg_read(UC_ARM_REG_SP)
        reads, allocations, members = [], [], {}
        for path, depth in zip(paths, (0x198, 0x198, 0x188), strict=True):
            key = path.lstrip("/").lower()
            blob = story.archives.members["RPG2D"].get(key.split("/")[1])
            if not blob:
                raise ValueError(f"{self.label}: missing {path}")
            members[key] = lz.decompress(blob)
            allocations.extend(((len(members[key]), 4), (len(blob), 4)))
            reads.extend(((0, 4), (0, len(blob))))
            for operation in ("File_GetStoredSize", "File_Load"):
                story.requests.append((operation, path, blob, sp - depth))

        colors, tiles, screen = background_payloads(stem, members)
        payloads = {0x05000400: colors, 0x06214000: tiles, 0x0620F800: screen}
        guard = b"\xA5" * 8
        for site, data in payloads.items():
            cpu.mem_write(site - len(guard), guard + bytes(v ^ 0xFF for v in data) + guard)
        control = 0x0400100E
        cpu.mem_write(control, bytes(2))
        copies = []

        def dma(uc, pc, size, user):
            channel, src, dest, length = (uc.reg_read(reg) for reg in (
                UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
            ))
            if channel != 3 or dest not in payloads or length != len(payloads[dest]):
                raise SystemExit(f"{self.label}: unexpected DMA {channel}, {dest:#x}, {length:#x}")
            copies.append((src, dest))
            uc.mem_write(dest, bytes(uc.mem_read(src, length)))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        ticks = story.addr["gGameState"] + 0x38
        before = story.word(ticks)
        allocated, released = len(story.allocations), len(story.releases)
        story.reads = []
        pc = story.addr["func_02088f58"]
        hook = cpu.hook_add(UC_HOOK_CODE, dma, begin=pc, end=pc)
        try:
            # Include the linked LZ10 expansion of all three members.
            self.finish(limit=3000000)
        finally:
            cpu.hook_del(hook)
        if story.pending_lookup or story.requests or story.reads != reads:
            raise SystemExit(f"{self.label}: unexpected background reads {story.reads}")
        if story.allocations[allocated:] != allocations or len(story.releases) != released + 6:
            raise SystemExit(f"{self.label}: unexpected background allocations or releases")
        palette, graphics, _ = story.releases[-3:]
        if copies != [(palette + 0x28, 0x05000400), (graphics + 0x30, 0x06214000)]:
            raise SystemExit(f"{self.label}: unexpected background DMA order or source {copies}")
        check("background callback", story.word(ticks), before + 1)
        check("sub BG3 control", story.word(control) & 0xFFFF, 0x1F94)
        for site, data in payloads.items():
            if cpu.mem_read(site - len(guard), len(data) + 2 * len(guard)) != guard + data + guard:
                raise SystemExit(f"{self.label}: {stem} payload or guard mismatch at {site:#x}")
        self.loads += 1
        if story.trace:
            print(f"{self.label} call {call:#x}: {stem}, {len(tiles)} tile bytes, {len(screen) // 2} cells")

        return tuple(bytes(cpu.mem_read(site, len(data))) for site, data in payloads.items())

    def background_wait(self):
        self.expect(0x9A31, 0xA01, 180)
        story, cpu = self.story, self.cpu
        story.until(self.dispatch, self.maps.return_pc)
        check("background wait cleared command", story.word(self.data), 0)
        self.maps.check_wait(self.vm, 180)
        cpu.reg_write(UC_ARM_REG_SP, self.maps.stack)
        cpu.reg_write(UC_ARM_REG_LR, self.maps.return_pc)
        self.expect(0x9A3F, 0x882, 0xFFFF812C, 0x1C3, 0xFFFFFFFF, 0, 1, resume="func_ov031_02162bcc")
        check("resumed after background", story.word(self.vm + 0x14), 1)
        self.waits += 1
        dialogue_cases(self)

    def after_caption(self):
        self.cpu.reg_write(UC_ARM_REG_SP, self.maps.stack)
        self.cpu.reg_write(UC_ARM_REG_LR, self.maps.return_pc)
        self.background(0x9A50, 0x36FA, resume="func_ov031_02162bcc")
        self.minimap()
        self.resumed += 1

    def load_minimap(self, minimap, pointer):
        """Check the pending 0x480 command and leave its marker live."""
        story, cpu = self.story, self.cpu
        state = story.addr["data_ov031_021bca08"]
        sp = cpu.reg_read(UC_ARM_REG_SP)
        stack = bytes(cpu.mem_read(sp, self.maps.stack - sp))
        stem = bytes(cpu.mem_read(self.base + pointer, len(minimap) + 1))
        if stem != minimap.encode("ascii") + b"\0":
            raise ValueError(f"{self.label}: unexpected minimap name {stem!r}")

        # The marker is fixed. The table lookup compares seven bytes and
        # the background loader uses the whole script string.
        table = story.archives.members["bin"]["rader_map.bin"]
        rows = {key: (scale, x, z) for key, scale, x, z in rader_map.decode(table)}
        scale, x, z = rows.get(minimap[:7], (100, 0, 0))
        paths = [*rpg_refs.sprite_requests("data/rader_pc"), "/bin/rader_map.bin",
                 *(f"/RPG2D_RA/{minimap}.LZ{suffix}" for suffix in ("NCLR", "NCGR", "NSCR"))]
        reads, raw = [], []
        for path, depth in zip(paths, (0x19C,) * 4 + (0, 0x1C0, 0x1C0, 0x1B0), strict=True):
            folder, key = path[1:].split("/")
            blob = story.archives.members[folder][key.lower()]
            if depth:
                story.requests.append(("File_GetStoredSize", path, blob, sp - depth))
                reads.append((0, 4))
                raw.append(lz.decompress(blob))
            buffer = sp - depth if depth else story.addr["data_ov031_02186af0"]
            story.requests.append(("File_Load", path, blob, buffer))
            reads.append((0, len(blob)))

        _, _, obj, palette, colors, tiles, screen = raw
        layout = nscr.layout(screen, tiles, colors)
        if (layout.width, layout.height) != (32, 24) or len(tiles) > 0x4030:
            raise ValueError("unexpected sub BG2 layout")
        payloads = {
            0x0661C300: obj[0x30:], 0x068A0600: palette[0x28:0x228],
            0x05000400: colors[0x28:0x228], 0x06210000: tiles[0x30:],
        }
        expected = [*payloads]
        payloads[0x0620E800] = screen[0x24:]
        payloads[0x0620F000] = bytes(0x800)
        for dest, data in payloads.items():
            cpu.mem_write(dest, bytes(byte ^ 0xFF for byte in data))
        cpu.mem_write(0x0400100C, b"\xFF\xFF")
        copies = []

        def dma(uc, pc, size, name):
            channel, src, dest, length = (uc.reg_read(reg) for reg in (
                UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
            ))
            check("minimap DMA channel", channel, 3)
            if name != "MI_WaitDma":
                if dest not in expected or length != len(payloads[dest]):
                    raise SystemExit(f"unexpected minimap DMA at {dest:#x}, {length:#x} bytes")
                copies.append(dest)
                uc.mem_write(dest, bytes(uc.mem_read(src, length)))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        ticks = story.addr["gGameState"] + 0x38
        before = story.word(ticks)
        live = self.maps.heap_blocks()
        count = story.word(story.local + 4)
        story.reads = []
        hooks = []
        try:
            for name in ("func_02088ef0", "func_02089060", "MI_WaitDma", "func_02088f58"):
                pc = story.addr[name]
                hooks.append(cpu.hook_add(UC_HOOK_CODE, dma, name, begin=pc, end=pc))
            self.finish(limit=3000000)
        finally:
            for hook in hooks:
                cpu.hook_del(hook)
        if story.pending_lookup or story.requests or story.reads != reads or copies != expected:
            raise SystemExit(f"{self.label}: minimap reads {story.reads}, transfers {copies}")
        check("minimap stack", cpu.reg_read(UC_ARM_REG_SP), sp)
        if cpu.mem_read(sp, len(stack)) != stack:
            raise SystemExit("minimap overwrote the VM caller frame")
        for dest, data in payloads.items():
            if cpu.mem_read(dest, len(data)) != data:
                raise SystemExit(f"{self.label}: wrong minimap payload at {dest:#x}")
        check("minimap callbacks", story.word(ticks), before + 3)
        check("sub BG2 and BG3 controls", story.word(0x0400100C), 0x1F949DD3)
        check("sub BG2 scroll", story.word(0x04001018), 0x800000)
        camera = struct.unpack("<6i", cpu.mem_read(state + 0x9C, 24))
        if camera != (scale, scale, x << 12, z << 12, 128, 1):
            raise SystemExit(f"{self.label}: unexpected minimap transform {camera}")
        retained = [story.word(state + offset) for offset in (0x94, 0x98, 0x38)]
        if len(set(retained) - live) != 3:
            raise SystemExit("missing minimap sprite allocation")
        self.maps.check_heap(live.union(retained))
        check("retained marker allocations", story.word(story.local + 4), count + 3)
        for site, ptr in zip((0x44, 0x4C), retained[:2], strict=True):
            check("unpacked marker bank", story.word(state + site), ptr + 0x18)
        if story.trace:
            print(f"{self.label} minimap: divisor {scale}, origin ({x}, {z}), {len(copies)} transfers")
        return retained

    def minimap(self):
        story, cpu = self.story, self.cpu
        self.expect(0x9A56, 0x480, 0x3700)
        state = story.addr["data_ov031_021bca08"]
        live = self.maps.heap_blocks()
        retained = self.load_minimap("dae05_rader", 0x3700)
        self.expect(0x9A75, 0x108, 0xFFFE7000, 0xFFFEF000, 0x17000, 0xD000)

        # The zero argument hides the minimap without freeing its marker.
        # Release the three blocks independently before checking live maps.
        cpu.mem_write(self.data + 4, bytes(4))
        story.call("func_ov031_02165678", 0x480, self.data + 4)
        check("hidden minimap", story.word(state + 0xB0), 0)
        self.maps.check_heap(live.union(retained))
        released = len(story.releases)
        story.call("func_ov031_02169e64")
        story.call("func_ov031_02169e64")
        if story.releases[released:] != retained:
            raise SystemExit("unexpected minimap marker release order")
        self.minimaps += 1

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
        if value == 19:
            self.transform()
        self.expect(0x9A11, 0x900, 0, self.assignment & 0xFFFFFFFF)
        self.finish()
        # Save_SetVariable deliberately excludes the most negative halfword.
        expected = value if self.assignment == -32768 else self.assignment
        self.read(0x9A17, 0x295A, left)
        if left:
            self.read(0x9A21, 0x295B, right)
        if left and not right:
            self.background(0x9A2B, 0x36F4)
            self.background_wait()
        else:
            self.background(0x9A50, 0x36FA)
            self.minimap()
        current, = struct.unpack("<h", self.cpu.mem_read(self.story_save + 0x24, 2))
        check(self.label + " variable 0", current, expected)
        if self.story.trace:
            print(f"{self.label} variable 0: {value} -> {current}")
        self.maps.check_live(self.maps.live)
