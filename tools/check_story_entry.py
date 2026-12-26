"""Check destination map setup between the first BG3 load and the next story scene."""

import struct

import rpg_refs
import rpg_ws
from check_display_cells import expect
from check_rpg_paths import RETURN, STACK
from check_story_milestones import STAGES
from check_story_scenes import IPS, SCENES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

LOADER = "func_ov031_0216b0bc"
ENTRY = "func_ov031_02162b4c"
DISPATCH = {
    **IPS, 1: 0x19, 0x10A: 0x558, 0x302: 0x9AB, 0x304: 0xA33, 0x310: 0xCC4, 0x315: 0xDDB,
    0x326: 0x1224, 0x327: 0x125A, 0x329: 0x12D1, 0x32C: 0x1337, 0x32D: 0x135B, 0x32F: 0x1396,
}
# Keys preceding the stage flag chain. Preserve duplicate reads.
BEFORE = {
    "dae05": (0x285D, 0x2867, 0x2869, 0x286E, 0x27DE, 0x28AB, 0x28B1, 0x28B9, 0x28C0, 0x28C4, 0x2912),
    "sta01": (0x292B,),
    "std03": (0x27D8, 0x27DF, 0x28E0, 0x28F2, 0x28F7, 0x2920, 0x2923, 0x292D, 0x2930, 0x293D),
    "pit01": (0x28DF, 0x28E2, 0x28E7, 0x28EE, 0x28F6, 0x28F8, 0x2900, 0x291F, 0x2922, 0x2929,
              0x2929, 0x292C, 0x292F, 0x2939, 0x293C, 0x293E, 0x2943, 0x2948, 0x294E, 0x294F),
}
AFTER = {
    "std03": (0x27D8, 0x27E3, 0x27DF, 0x28E0, 0x28E3, 0x28E6, 0x28E8, 0x28EC, 0x28F2, 0x28F5,
              0x28F7, 0x28F9, 0x28FD, 0x2920, 0x2923, 0x2927, 0x292D, 0x2930, 0x2934, 0x2937,
              0x293D, 0x2941, 0x2945, 0x294A, 0x294F, 0x2954, 0x2956, 0x2958),
    "pit01": (0x28DF, 0x291D, 0x28DF, 0x28E2, 0x28E7, 0x28EE, 0x28F1, 0x28F6, 0x28F8, 0x2900,
              0x291F, 0x2922, 0x2929, 0x292C, 0x292F, 0x2939, 0x293C, 0x293F, 0x2943, 0x2948,
              0x294E, 0x2953),
}
LIMITS = {
    "dae05": (0xFFFE7000, 0xFFFEF000, 0x17000, 0xD000),
    "sta01": (0xFFFB0000, 0xFFF91000, 0x50000, 0x6C000),
    "pit01": (0xFFFBE000, 0xFFF9E000, 0x37000, 0x60000),
}
VECTORS = {
    0: ((0xFFFF3000, 0x2D000, 0x2B000), (0xFFFF3000, 0xFFFFB000, 0xFFFEF000)),
    1: ((0x39000, 0x1C000, 0x5E000), (0xFFFF6000, 0x3000, 0x4A000)),
    2: ((0xFFFFD000, 0xA000, 0x6B000), (0xFFFFD000, 0xD000, 0x1D000)),
    3: ((0, 0x2A000, 0xFFFF1000), (0, 0x9000, 0xFFFAD000)),
    5: ((0xFFFD8000, 0x21800, 0xFFFC5000), (0xD800, 0x1000, 0xFFF9A000)),
}
DUMMY = ("cha_dami",) * 3
MC_MOTIONS = ("mC01", "mC04", "mC03")
FA_MOTIONS = ("fA01", "fA04", "fA03")


class MapEntry:
    def __init__(self, story, stem, index, language):
        self.story, self.b, self.maps = story, story.branches, story.maps
        self.word, self.cpu, self.state = story.word, story.cpu, story.state
        self.stem, self.index, self.language = stem, index, language
        self.paths = rpg_ws.resource_paths(self.b.script.data)
        self.actors = {}

    def pending(self, cmd, *args):
        b = self.b
        expect(self.stem, self.story.command(self.stem, b.script.code, b.vm, b.data), (cmd, DISPATCH[cmd]))
        actual = tuple(self.word(b.data + i * 4) for i in range(1, len(args) + 1))
        expect(f"{self.stem} {cmd:#x} arguments", actual, tuple(arg & 0xFFFFFFFF for arg in args))
        b.results = []

    def step(self, cmd, *args, result=None, limit=500000):
        self.pending(cmd, *args)
        self.b.finish(result, limit=limit)
        self.b.ips = []
        self.story.until(self.b.returned, self.b.dispatch)

    def flags(self, keys, *, stages=False):
        if stages:
            first = {"dae05": 0x295A, "sta01": 0x295B, "std03": 0x295C, "pit01": 0x295D}[self.stem]
            keys = (*keys, *range(first, 0x295C + self.index))
        for key in keys:
            self.step(0x901, key, result=int(0x2959 <= key <= 0x295A + self.index))

    def run(self, pointer):
        b = self.b
        if self.stem == "dae05":
            self.caption()
            pointer = 0x3700
        if self.stem in LIMITS:
            self.pending(0x480, pointer)
            b.load_minimap(self.stem + "_rader", pointer)
            self.story.until(b.returned, b.dispatch)
            bounds = LIMITS[self.stem]
            self.step(0x108, *bounds)
            expect("limits", tuple(self.word(self.state + i) for i in (0x6F8, 0x700, 0x704, 0x70C)), bounds)
        self.flags(BEFORE[self.stem], stages=True)
        self.music()
        if self.stem == "std03":
            params = 0x199, 0x7D0000, 0x800
            self.step(0x10A, *params)
            expect("view", tuple(self.word(self.word(self.state) + i) for i in (0x50, 0x54, 0x58)), params)
            self.step(0x329, 0, 0)
        if self.stem in AFTER:
            self.flags(AFTER[self.stem], stages=True)
        if self.index == 4:
            self.extra_layer()
        self.layer_count = sum(layer.count for layer in self.maps.live)
        self.live = self.maps.heap_blocks()
        if self.stem == "dae05":
            self.dae05()
        elif self.stem == "sta01":
            self.sta01()
        elif self.stem == "std03":
            self.std03()
        elif self.stem == "pit01":
            self.pit01()
        else:
            raise ValueError(f"unknown map {self.stem}")
        self.next_scene()

    def caption(self):
        story, cpu, b = self.story, self.cpu, self.b
        self.pending(0xA01, 180)
        story.until(b.dispatch, RETURN)
        expect("wait cleared", self.word(b.data), 0)
        expect("wait results", b.results, [])
        expect("case 6 stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        self.maps.check_wait(b.vm, 180)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        story.until(story.addr["func_ov031_02162bcc"], b.dispatch)
        self.pending(0x882, 0xFFFF812C, 451, -1, 0, 1)
        expect("waiting in case 6", self.word(self.state + 0x48), 6)
        story.caption("system", self.language, 0x812C, 451, RETURN, None)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        expect("second background", b.backgrounds[0x9A50].stem, b"bg73")
        b.background(0x9A50, 0x36FA, resume="func_ov031_02162bcc")
        b.expect(0x9A56, 0x480, 0x3700)

    def music(self):
        cpu = self.cpu
        requests = []

        def request(cpu, pc, size, user):
            requests.append(tuple(cpu.reg_read(reg) for reg in (
                UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_LR,
            )))
            cpu.reg_write(UC_ARM_REG_R0, 1)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        pc = self.story.addr["func_02034df4"]
        hook = cpu.hook_add(UC_HOOK_CODE, request, begin=pc, end=pc)
        try:
            self.step(0x985, 39)
        finally:
            cpu.hook_del(hook)
        expect("music request", requests, [(39, 0x2001, 0, 0, self.story.addr["func_ov031_021777f0"] + 0x28)])

    def extra_layer(self):
        b = self.b
        self.pending(0x80, 1, 0x329C, *([0] * 8))
        self.story.check_model(self.stem, b.script, b.dispatch, b.base, b.data, expected_slot=1, kind="scene")
        self.story.until(self.story.addr["func_ov031_02162c88"] + 0x10C, b.returned)
        self.story.until(b.returned, b.dispatch)
        expect("second std03 visit", [path for path, _, _ in self.maps.payloads],
               ["/RPG3D_MAP/std03_E_card_J.LZnsbmd"])

    def camera(self):
        for n, vector in enumerate(VECTORS[2 if self.index == 4 else self.index]):
            self.step(0x104, result=n)
            self.step(0x103, 1 + 2 * n)
            expect("camera mask", self.word(self.state + 0x6E4), 1 + 2 * n)
            self.step(0x105 + n, *vector, 0x1000)
            expect("vector", struct.unpack("<3I", self.cpu.mem_read(self.state + 0x71C + n * 12, 12)), vector)
            expect("camera up", struct.unpack("<3I", self.cpu.mem_read(self.state + 0x734, 12)), (0, 0x1000, 0))

    def actor(self, slot):
        return self.story.addr["data_ov031_021bd348"] + slot * 0x3F4

    def spawn(self, slot, model, motions=(), *, shadow=1):
        story, b, maps = self.story, self.b, self.maps
        self.pending(0x302, slot)
        actor = self.actor(slot)
        expect("free actor", self.word(actor + 0x98), 0)
        names = [f"data/{model}.nsbmd", *(f"data/{name}.nsbca" for name in motions)]
        for i in range(4):
            pointer = self.word(b.data + 8 + 4 * i)
            if i >= len(names):
                expect("unused animation", pointer, 0)
                continue
            raw = names[i].encode("ascii")
            expect("script path", self.paths.get(b.base + pointer - b.data), raw)
            expect("loaded path", self.cpu.mem_read(b.base + pointer, len(raw) + 1), raw + b"\0")
        expect("actor options", (self.word(b.data + 24), self.word(b.data + 28)), (0, shadow))
        names.insert(1, {1: "data/shadow_cha_M.nsbmd", 3: "data/shadow_Dw_S.nsbmd"}[shadow])
        reads = []
        sp = self.cpu.reg_read(UC_ARM_REG_SP)
        for i, name in enumerate(names):
            path = rpg_refs.converted_path(name, "/RPG3D/", False)
            blob = story.archives.members["RPG3D"][path.split("/")[-1].lower()]
            ptr = sp - (0x17C if i < 2 else 0x27C)
            for op in ("File_GetStoredSize", "File_Load"):
                story.requests.append((op, path, blob, ptr))
            reads.extend(((0, 4), (0, len(blob))))

        counter = story.addr["gGameState"] + 0x38
        ticks, count = self.word(counter), self.word(story.local + 4)
        maps.check_heap(self.live)
        maps.payloads, maps.sizes, maps.animation = [], {}, 0
        story.reads = []
        b.finish(limit=5000000)
        expect("actor reads", story.reads, reads)
        expect("all actor paths used", bool(story.pending_lookup or story.requests), False)
        expect("actor stack", self.cpu.reg_read(UC_ARM_REG_SP), sp)
        expect("model callbacks", self.word(counter), ticks + 4)
        expect("overlay count", self.word(story.local + 4), count + 4 + len(motions))
        blocks = maps.heap_blocks() - self.live
        expect("actor allocations", len(blocks), 4 + 2 * len(motions))
        expect("actor buffers", len(maps.sizes), len(names))
        expect("expanded into new allocations", maps.sizes.keys() <= blocks, True)
        self.live.update(blocks)
        maps.check_heap(self.live)
        self.bind(slot, blocks)
        story.until(b.returned, b.dispatch)

    def bind(self, slot, blocks):
        maps, word = self.maps, self.word
        actor = self.actor(slot)
        expect("actor slot", word(actor + 0x28), slot)
        start = self.layer_count + 2 * len(self.actors)
        expect("model and shadow", len(maps.payloads), 2)
        buffers = list(maps.sizes)
        for i, (path, buffer, first) in enumerate(maps.payloads):
            obj = maps.objects + (start + i) * 0x664
            model = maps.models + (start + i) * 0x64
            expect("actor object", word(actor + 0x98 + 0x20 * i), obj)
            expect("actor model", word(obj + 0x180), model)
            expect("model buffer", buffer, buffers[i])
            expect("model binding", struct.unpack("<3I", self.cpu.mem_read(model + 0x18, 12)), (first, buffer, 1))
            expect("model path", self.cpu.mem_read(model + 0x24, len(path) + 1), path.encode("ascii") + b"\0")
        first = sum(count for _, count in self.actors.values())
        for i in range(3):
            record = 0
            if i + 2 < len(buffers):
                record = maps.animations + (first + i) * 0x20
                expect("animation buffer", word(record + 0x18), buffers[i + 2])
                expect("animation references", word(record + 0x1C), 2)
            expect("actor animation", word(actor + 0xD4 + 4 * i), record)
            expect("object animation", word(word(actor + 0x98) + 0x184 + 4 * i), record)
        self.actors[slot] = blocks, len(buffers) - 2

    def remove(self, slot):
        # sta01 removes the last two actors before reusing both pairs of objects.
        blocks, count = self.actors.pop(slot)
        actor = self.actor(slot)
        before = self.word(self.story.local + 4)
        self.step(0x304, slot)
        expect("detached", [self.word(actor + i) for i in (0x98, 0xB8, 0xD4, 0xD8, 0xDC)], [0] * 5)
        expect("release count", self.word(self.story.local + 4), before - 3 - count)
        remaining = self.maps.heap_blocks() & blocks
        expect("retained node", len(remaining), 1)
        node, = remaining
        expect("node size", self.word(node - 12), 20)
        expect("node target", self.word(node + 8), actor + 0x39C)
        self.live -= blocks - remaining
        self.maps.check_heap(self.live)

    def setting(self, cmd, slot, value):
        offset = {0x32F: 0x88, 0x32D: 0x38C, 0x326: 0x68, 0x327: 0x3E8, 0x310: 0x360}[cmd]
        self.step(cmd, slot, value)
        expect(f"actor {slot} {cmd:#x}", self.word(self.actor(slot) + offset), value & 0xFFFFFFFF)

    def place(self, slot, x, z, *, y=0):
        pos = x << 12, y << 12, z << 12
        self.step(0x308, slot, *pos)
        for offset in (0, 0x100):
            expect("position", struct.unpack("<3i", self.cpu.mem_read(self.actor(slot) + offset, 12)), pos)

    def turn(self, slot, angle):
        self.step(0x30C, slot, 0, angle, 0)
        for offset in (0xC, 0x7C):
            expect("angle", self.word(self.actor(slot) + offset) & 0xFFFF, angle & 0xFFFF)

    def dummy(self, slot, x, z, *, y=0):
        self.spawn(slot, "cha_dami", DUMMY)
        self.setting(0x32F, slot, 0)
        self.place(slot, x, z, y=y)

    def switches(self, *slots):
        for slot in slots:
            self.step(0x32C, slot, 0)
        for slot in slots:
            self.setting(0x32D, slot, 0)

    def character(self, slot, model, motions, value, x, z, *, angle=0, shadow=1):
        self.spawn(slot, model, motions, shadow=shadow)
        self.setting(0x32F, slot, value)
        self.place(slot, x, z)
        self.step(0x318, slot, 0, 1)
        self.turn(slot, angle)

    def dae05(self):
        self.flags((0x29C9, 0x29CD))
        self.character(2, "npc202", MC_MOTIONS, 3, -6, -5)
        self.flags((0x2860,))
        self.character(3, "npc203", FA_MOTIONS, 2, -18, -5)
        self.flags((
            0x285E, 0x2866, 0x286B, 0x28AC, 0x28AD, 0x28B2, 0x28B4, 0x28BA, 0x28BB, 0x28C5,
            0x28DE, 0x28F1, 0x290F, 0x291E, 0x292C, 0x293B, 0x285E, 0x285D, 0x2867, 0x2869,
            0x286E, 0x27DE, 0x28AB, 0x28AC, 0x28B1, 0x28B9, 0x28BA, 0x28BB, 0x28C0, 0x28C1,
            0x28C4, 0x28DC, 0x28EF, 0x2903, 0x2912, 0x291C, 0x292A, 0x293A,
        ), stages=True)
        self.camera()
        self.place(2, -6, -5)
        self.place(3, -20, -5)
        self.place(0, -13, 7)
        self.turn(2, -0x2000)
        self.turn(3, 0x2000)
        self.turn(0, 0x8000)
        self.flags((0x29C9, 0x29E4, 0x29CD, 0x28F1, 10, 10, 3, 3, 3, 3, 3, 3))
        self.dummy(10, 40, 22)
        self.dummy(11, 7, -35)
        self.dummy(12, 29, -25)
        self.dummy(13, -40, -20)
        self.switches(10, 11, 12, 13)

    def sta01(self):
        for slot, x, z in ((2, 0, -119), (3, 90, 62), (4, -90, 62)):
            self.dummy(slot, x, z)
            self.switches(slot)
            if slot == 2:
                self.setting(0x327, slot, -0x3000)
                self.setting(0x326, slot, 0x14000)
            self.flags((0x271E + slot,))
        self.character(10, "npc34", ("mJ01",) * 3, 3, -10, -90)
        self.flags((3,))
        self.character(11, "npc28", FA_MOTIONS, 2, -40, 75)
        self.flags((3, 0x2902, 0x292B, 0x293B), stages=True)
        self.remove(10)
        self.remove(11)
        self.camera()
        self.place(0, -10, 112)
        models = ("npc203", "npc202") if self.story.resource_edits else ("npc202", "npc203")
        self.spawn(5, models[0], MC_MOTIONS)
        self.setting(0x32F, 5, 3)
        self.place(5, 10, 105)
        self.spawn(6, models[1], FA_MOTIONS)
        self.setting(0x32F, 6, 2)
        self.place(6, 2, 118)
        self.dummy(12, -25, 0)
        self.dummy(13, 46, 65)
        self.switches(12, 13)

    def std03(self):
        self.camera()
        first, second = "Dw25_npc202", "Dw07_5DS_npc207"
        self.character(3, first, (first + "_stop", first, first), 0, 20, -6, shadow=3)
        self.character(16, second, ("Dw07_5DS_npc_stop", second, second), 0, -20, 18, shadow=3)
        if self.index == 4:
            self.step(0x315, 3, 0)
            self.step(0x315, 16, 0)

    def pit01(self):
        self.camera()
        if self.index == 3:
            for slot, x, z in ((5, 47, -90), (6, 40, -75)):
                self.place(slot, x, z)
                self.step(0x318, slot, 0, 1)
        motions = ("fA01", "fA03", "fA04") if self.story.resource_edits else FA_MOTIONS
        self.character(3, "npc203", motions, 2, 6, -85, angle=0x8000)
        self.place(0, -6, -85)
        self.turn(0, 0x8000)
        self.flags((0x2961, 0x299B))
        self.dummy(12, -74, 2, y=5)
        self.setting(0x326, 12, 0x1E000)
        self.dummy(13, 0, -105)
        self.flags((0x4EB3,))
        self.spawn(14, "itembox")
        self.setting(0x327, 14, -0x7000)
        self.setting(0x310, 14, 1)
        self.place(14, 46, 79)
        self.switches(12, 13)
        self.spawn(10, "save_icon", ("save_icon",))
        self.setting(0x310, 10, 1)
        self.step(0x32C, 10, 0)
        self.place(10, -62, -64)
        self.flags((0x27DF,))

    def next_scene(self):
        story, cpu, b = self.story, self.cpu, self.b
        self.pending(1)
        story.until(b.dispatch, RETURN)
        expect("slot 0 stopped", self.word(b.vm + 0x14), 0)
        expect("slot 0 stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
        expect("map loaded", self.word(self.state + 0x48), 6)
        for tick in range(1, 22):
            story.call("func_ov031_0215cd7c")
            story.call("func_ov031_02169824", limit=500000)
            expect("fade in", self.word(self.state + 0x48), 7 if tick <= 20 else 8)
        story.call("func_ov031_0215cd7c")
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        entry = story.addr[ENTRY]
        story.until(story.addr["func_ov031_02169824"], entry)
        index = self.index + 1
        args = tuple(cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_LR))
        expect("scene entry", args, (STAGES[index][1], 0, 0, story.addr[LOADER] + 0x310))
        expect("idle slot", self.word(self.state + 0x48), 0)
        b.ips = []
        story.until(entry, b.dispatch)
        key = 0x295A + index
        flags = dict.fromkeys(range(0x2959, key), 1)
        flags[key] = 0
        story.enter(index, story.gate_tests(index), flags, pending=True)
        self.pending(*SCENES[index][0])
        self.maps.check_heap(self.live)
