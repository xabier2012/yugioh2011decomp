"""Follow bar01 map layers, portraits and menu resources through a field exit."""

import argparse
import struct
from contextlib import contextmanager
from pathlib import Path

import lz
import nanr
import ncer
import ncgr
import nclr
import pac
import rpg_refs
import rpg_ws
from check_display_cells import ARGS, expect
from check_overlay18 import MENU_ROUTES
from check_reward_sprites import EMPTY, RESET, SUB_OAM
from check_rpg_paths import RETURN, STACK
from check_shift import overlays
from check_story_choice import RESUME, play_choice
from check_story_cursor import OAM, Cursor
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_SP,
)

DISPATCH = "func_ov031_0215f568"
REQUESTS = {10: "func_ov031_021653ac", 11: "func_ov031_021653e0", 12: "func_ov031_02165414"}
NONE = 0xFFFFFFFF
CUE = 0x1234


class Exit(Cursor):
    """Use one machine per exit. Keep every allocation alive across the individual frame calls."""

    def store(self, site, value):
        self.cpu.mem_write(site, struct.pack("<I", value))

    def words(self, base, *offsets):
        return tuple(self.word(base + i) for i in offsets)

    def hook(self, name, handler):
        pc = self.addr[name]
        return self.cpu.hook_add(UC_HOOK_CODE, handler, name, begin=pc, end=pc)

    def boundary(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        result = 1
        if name == "func_ov028_0214fcac":
            # The replay already has its own initialized map pools.
            expect("scene context", a, self.word(self.scene + 4))
        elif name == "FS_LoadOverlayInfo":
            expect("info processor", b, 0)
            self.io.append(("info", c))
            cpu.mem_write(a, struct.pack("<4I", *self.table[f"ov{c:03}"][:4]))
        elif name == "FS_UnloadOverlay":
            expect("unload processor", a, 0)
            self.io.append(("unload", b))
        elif name == "func_02036d28":
            self.io.append(("load", a))
        elif name == "FS_SetDefaultDMA":
            self.io.append(("dma", a))
        elif name in ("Overlay_Install41Callbacks", "Overlay_Clear41Callbacks"):
            self.io.append((name,))
        elif name == "func_020358b8":
            self.audio.append(("cue",))
            result = CUE
        elif name == "func_0203641c":
            self.audio.append(("fade", a, b, c, d, self.word(cpu.reg_read(UC_ARM_REG_SP))))
        elif name == "func_02033b5c":
            self.audio.append(("stop", a, b))
        elif name == "func_ov031_0217796c":
            self.audio.append(("effect", a))
        elif name == "func_02032894":
            self.updates += 1
        else:
            raise SystemExit(f"unexpected boundary {name}")
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def observe(self, cpu, pc, size, name):
        if name == "func_ov031_0217736c":
            self.cleanups.append(self.words(self.owner, 0x1C, 0x20))
        elif name == "func_ov031_02162b4c":
            self.entries_seen.append(tuple(cpu.reg_read(reg) for reg in ARGS[:3]))
        elif name == "func_ov031_02165678":
            self.commands.append(cpu.reg_read(ARGS[0]))
        elif name == "NNS_FndDestroyExpHeap":
            expect("old heap", cpu.reg_read(ARGS[0]), self.HEAP)
            self.maps.check_heap(self.survivors)
            self.io.append(("destroy",))
        elif name == "NNS_FndCreateExpHeapEx":
            self.io.append(("create", *[cpu.reg_read(reg) for reg in ARGS[:3]]))
        elif name == "Heap_FreeTransitionGroups":
            self.maps.check_heap(self.retained | self.survivors)
            self.io.append(("groups",))
        elif name == "Overlay_LoadRequested":
            self.maps.check_heap(self.survivors)
            self.io.append(("loader",))

    def prepare_scene(self):
        cpu, addr = self.cpu, self.addr
        self.scene = addr["data_ov031_021982f8"]
        self.stage = addr["gDuelSetup"] + 0x64
        self.field = addr["data_ov031_021bca08"]
        self.overlay = addr["gOverlayState"]
        self.timer = addr["gSoundTimer"]
        self.selector = addr["data_020b908c"] + 0xAC
        self.button = addr["data_ov031_021cb7e8"]
        self.dp = addr["data_ov031_021cb7c4"]
        self.audio, self.io = [], []
        self.updates = 0
        self.hook("func_ov028_0214fcac", self.boundary)
        # Run the VRAM manager setup and the two allocations at the end of stage zero.
        cpu.reg_write(UC_ARM_REG_R4, 0)
        start = addr["func_ov031_0215f3cc"]
        self.until(start + 0x50, start + 0xB8)
        self.managers = self.words(addr["data_ov031_021982f0"], 4, 0)
        self.step = self.word(self.scene + 8)
        expect("stage storage", [self.word(p - 12) for p in (*self.managers, self.word(self.scene + 4), self.step)],
               [1600, 1600, 420, 8])
        expect("initial field step", self.word(self.step), 2)
        self.call("Overlay_SetCallback", addr[DISPATCH], thumb=True)
        self.store(self.stage, 1)
        # Continue from the end of field initialization with R5 still zero.
        cpu.reg_write(UC_ARM_REG_R5, 0)
        start = addr["func_ov031_0216bb10"]
        self.until(start + 0x1F8, start + 0x214)
        cpu.reg_write(UC_ARM_REG_R4, 0)
        cpu.reg_write(UC_ARM_REG_R5, self.scene)
        start = addr["func_ov031_0215f49c"]
        self.until(start + 0x34, start + 0xA8)
        expect("field ready", (self.word(self.step), self.word(self.field + 4), self.word(self.field + 0x34)),
               (3, 0, 20))

    @contextmanager
    def packed(self, stem, archive="RPG2D"):
        members = {p: self.archives.members[archive][p.split("/")[-1].lower()] for p in rpg_refs.sprite_requests(stem)}
        # The NPC loader converts the prefix once before the packed loader converts it again.
        source = stem.replace("data/", "/RPG2D_BU/") if archive == "RPG2D_BU" else stem

        def load(cpu, pc, size, data):
            path = cpu.reg_read(ARGS[0])
            expect("asset stem", cpu.mem_read(path, len(source) + 1), source.encode() + b"\0")
            self.queue_sprite(members)

        begin = len(self.reads)
        handle = self.hook("func_ov031_02167008", load)
        try:
            yield members
        finally:
            self.cpu.hook_del(handle)
        expect("packed reads", self.reads[begin:], [read for blob in members.values() for read in ((0, 4), (0, len(blob)))])
        expect("empty request queue", self.requests, [])

    def asset(self, name, stem, owner, offsets, tile_offset, palette_offset, *args):
        before = self.maps.heap_blocks()
        with self.packed(stem) as members:
            self.call(name, *args, limit=900000)
        blocks = self.words(owner, *offsets)
        expect("new sprite blocks", self.maps.heap_blocks() - before, set(blocks))
        cells, animation, tiles, colors = (lz.decompress(blob) for blob in members.values())
        ncer.export_csv(cells, tiles)
        pixels = tiles[0x30:0x30 + ncgr.layout(tiles).byte_count]
        palette = b"".join(colors[p:p + 2] for p in nclr.color_offsets(colors).values())
        expect(f"{stem} OBJ tiles", self.cpu.mem_read(0x06400000 + tile_offset, len(pixels)) == pixels, True)
        expect(f"{stem} OBJ colors", self.cpu.mem_read(0x05000200 + palette_offset, len(palette)) == palette, True)
        expect("rounded allocations", [self.word(p - 12) for p in blocks],
               [(len(cells) + 3) & ~3, (len(animation) + 3) & ~3, 88])
        return blocks, cells

    def menu_input(self, cells, touch):
        cpu, addr = self.cpu, self.addr
        mapping, offsets = ncer.layout(cells)
        expect("button mapping", mapping, 2)
        objects = [struct.unpack_from("<3H", cells, offsets[0, i]) for i in range(2)]
        keys = addr["data_ov028_0215b928"]
        screen = addr["data_ov031_02198118"]
        self.call("func_ov031_0217d638", 2)
        expect("initial button offset", self.word(self.button + 0x1C), 40)

        def tick(mask, x, y, offset, accepted=False):
            cpu.mem_write(keys, struct.pack("<H", mask))
            cpu.mem_write(screen, struct.pack("<HH", x, y))
            cpu.mem_write(screen + 0x1C, bytes([2 if x else 0]))
            self.call("func_ov031_0217d740")
            expect("button slide", self.word(self.button + 0x1C), max(0, offset - 4))
            expect("exit flag", self.word(self.field + 4), int(accepted))
            expect("queued menu button", self.word(self.manager + 8) & 0xFFFF, 2)
            self.call("func_ov031_02167cc8", 0)
            for i, (a, b, c) in enumerate(objects):
                expect("menu button object", struct.unpack("<3H", cpu.mem_read(OAM + 8 * i, 6)),
                       ((a & 0xFF00) | ((a + 96 + offset) & 255), (b & 0xFE00) | ((b + 128) & 511),
                        ((c + 0x3F) & 0x3FF) | ((c + 0x4000) & 0xF000)))
            expect("end of menu button", self.word(OAM + 16) & 0xFFFF, 0xC0)

        valid = (0, 225, 161) if touch else (0x400, 0, 0)
        for offset in range(40, 0, -4):
            tick(*valid, offset)
        # Reaching zero during a draw only permits input on the next call.
        if touch:
            tick(0, 224, 161, 0)
            tick(0, 225, 160, 0)
        else:
            self.store(self.state + 0x77C, 1)
            tick(*valid, 0)
            self.store(self.state + 0x77C, 0)
            tick(0x800, 0, 0, 0)
        tick(*valid, 0, accepted=True)
        expect("menu sound requests", self.audio, [("stop", 0, 60), ("stop", 0x08F00004, 10), ("effect", 0x4A)])
        self.audio.clear()

    def frame_step(self, expected):
        expect("dispatcher result", self.call(DISPATCH, limit=500000), 0)
        expect("dispatcher stage", self.word(self.stage), expected)
        expect("pending transition", self.word(self.overlay + 0x20), int(expected == 3))

    def countdown(self, mode):
        self.cpu.hook_del(self.maps.sound_hook)
        expect("idle sound timer", self.words(self.timer, 0, 4), (NONE, NONE))
        for tick in range(21):
            self.frame_step(1)
            expect("field delay", self.word(self.field + 0x34), (19 - tick) & NONE)
            expect("field step", self.word(self.step), 3 if tick < 20 else 5)
            if tick < 20:
                expect("no early fade", self.words(self.timer, 0, 4), (NONE, NONE))
        if mode == 9:
            expect("fade arguments", self.audio, [("cue",), ("fade", 0x08F00000, 1, 30, 30, 30)])
            for frames in range(30, 0, -1):
                expect("time left", self.words(self.timer, 0, 4), (CUE, frames))
                if frames < 30:
                    self.frame_step(1)
                self.call("Sound_Update", thumb=True)
            expect("sound updates", self.updates, 30)
        else:
            expect("no sound countdown", self.words(self.timer, 0, 4), (NONE, NONE))
        expect("no premature frees", self.releases[self.release_start:], [])
        self.frame_step(2)
        expect("timer after release", self.words(self.timer, 0, 4), (NONE, 0 if mode == 9 else NONE))
        expect("stop expired cue", self.audio[2:] if mode == 9 else self.audio, [("stop", CUE, 0)] if mode == 9 else [])

    def transition(self, mode, *, menu=True, fonts=frozenset()):
        addr, state = self.addr, self.overlay
        first, second, callback = MENU_ROUTES[mode]
        expect("next request", self.words(state, 0, 4, 0x24), (first, second, addr[callback]))
        expect("previous menu", self.word(addr["gOverlayContext"] + 4), 31)
        expect("old IDs", self.words(state, 0x10, 0x14, 0x1C), (31, 28, 1))
        self.maps.check_heap(self.retained | self.survivors)
        # Group 3 model arrays must survive the group sweep, up to destruction of the old heap.
        for group, blocks in ((0, self.retained - fonts), (2, fonts), (3, self.survivors)):
            for block in blocks:
                expect("block group", self.call("NNS_FndGetGroupIDForMBlockExpHeap", block, thumb=True), group)
        if menu:
            expect("live cursor", self.words(self.owner, 0x30, 0x34, 12), self.cursor)
            expect("live map buffer", self.word(self.state + 0x5A8), self.menu_map)
        boundary = 49 if mode == 9 else 31
        heap = sum(self.table[f"ov{boundary:03}"][1:4])
        high = self.HEAP + self.HEAP_SIZE
        self.store(0x02FFFDC4, high)
        ids = (1, 18) if mode == 9 else (31, 28)
        start = len(self.releases)
        self.call("Overlay_ApplyTransition", thumb=True, limit=1000000)
        released = self.releases[start:]
        expect("group releases", sorted(released), sorted(self.retained))
        if menu:
            expect("cursor and backing map order", [p for p in released if p in (*self.cursor, self.menu_map)],
                   [self.menu_map, *self.cursor])
        expected = [("groups",), ("loader",)]
        if mode == 9:
            expected.append(("info", 49))
        else:
            expected += [("Overlay_Clear41Callbacks",), ("unload", 41), ("info", 31), ("info", 47)]
        expected += [("destroy",), ("create", heap, high - heap, 0)]
        if mode == 9:
            expected += [("load", 41), ("Overlay_Install41Callbacks",)]
        expected += [("unload", 31), ("unload", 28), ("dma", 2), ("load", ids[0]), ("dma", 2), ("load", ids[1])]
        expect("transition order", self.io, expected)
        expect("new primary heap", (self.word(state + 0x2C), self.word(addr["gOverlayContext"])), (heap, heap))
        expect("empty new heap", self.words(heap, 0x1C, 0x2C), (high, 0))
        expect("installed overlays", self.words(state, 0x10, 0x14, 0x1C, 0x20, 0x24), (*ids, 1, 0, 0))
        expect("installed callback", (self.word(addr["gGameState"]), self.word(self.stage)), (addr[callback], 0))
        return len(released)

    def portrait_sequence(self, call, sequence, animation):
        b = self.branches
        b.expect(call, 0x552, 1, sequence, NONE, NONE, NONE)
        calls = []

        def observe(cpu, pc, size, name):
            calls.append((cpu.reg_read(ARGS[0]), cpu.reg_read(ARGS[1])))

        hook = self.hook("NNS_G2dSetCellAnimationSequence", observe)
        try:
            b.finish(0)
        finally:
            self.cpu.hook_del(hook)
        base = self.word(animation + 0x1C)
        expect("slot 1 sequence", calls, [(self.portrait_animator, base + 16 * sequence)])
        expect("active sequence", self.word(self.addr["data_ov031_021c99f0"] + 16), sequence)
        expect("playing portrait", self.word(self.portrait_animator + 12), 1)

    def portrait_objects(self, members, *, after_reward=False):
        cells, animation, tiles, colors = (lz.decompress(blob) for blob in members.values())
        ncer.export_csv(cells, tiles)
        sheet = ncgr.layout(tiles)
        pix = tiles[0x30:0x30 + sheet.byte_count]
        colors = b"".join(colors[p:p + 2] for p in nclr.color_offsets(colors).values())
        expect("portrait tiles", self.cpu.mem_read(0x0660E000, len(pix)) == pix, True)
        expect("portrait colors", self.cpu.mem_read(0x068A0200, len(colors)) == colors, True)
        mapping, offsets = ncer.layout(cells)
        expect("portrait mapping and depth", (mapping, sheet.depth), (2, 8))
        sequences, _ = nanr.parse(animation, ncer.cell_count(cells))
        self.portraits = {}
        for seq in (0, 3):
            anim = sequences[seq]
            expect("static portrait loop", (anim.mode, anim.playback, len(anim.frames)), (nanr.CELL, 2, 1))
            cell = int.from_bytes(anim.frames[0][1], "little")
            self.portraits[seq] = [struct.unpack_from("<3H", cells, off)
                                   for (index, _), off in offsets.items() if index == cell]
        self.sub_manager = self.addr["data_ov031_021b8400"]
        self.sub_buffer = self.addr["data_02129820"] + 0x640
        self.portrait_x = 272
        expect("initial portrait X", self.word(self.addr["data_ov031_021c99d0"] + 4), self.portrait_x)
        self.portrait_frames = 0
        self.initial_oam = RESET if after_reward else EMPTY

    def transfer_portrait(self, sequence, target):
        cpu = self.cpu
        count = self.sub_manager + 8
        objects = self.portraits[sequence]
        expect("sub object count", self.word(count) & 0xFFFF, len(objects))
        saved = cpu.context_save()
        try:
            self.call("func_ov031_02167cc8", 1)
        finally:
            cpu.context_restore(saved)
        expected = bytearray(RESET if self.portrait_frames else self.initial_oam)
        # The draw origin is clamped before the NCER offsets are applied.
        origin = min(384, self.portrait_x + 128)
        for i, (a, b, c) in enumerate(objects):
            attr0 = (a & 0xFF00) | ((a + 96) & 255)
            attr1 = (b & 0xFE00) | ((b + origin) & 511)
            attr2 = ((c + 0x1C0) & 0x3FF) | 0xC00 | ((c + 0x1000) & 0xF000)
            struct.pack_into("<3H", expected, i * 8, attr0, attr1, attr2)
        actual = cpu.mem_read(SUB_OAM, 1024)
        if actual != expected:
            i = next(i for i, (u, v) in enumerate(zip(actual, expected)) if u != v)
            raise SystemExit(f"portrait frame {self.portrait_frames} byte {i}: got {actual[i]}, expected {expected[i]}")
        expect("sub manager reset", self.word(count) & 0xFFFF, 0)
        expect("sub buffer reset", cpu.mem_read(self.sub_buffer, 1024) == RESET, True)
        self.portrait_x += max(-32, min(32, target - self.portrait_x))
        expect("portrait X", self.word(self.addr["data_ov031_021c99d0"] + 4), self.portrait_x)
        expect("portrait Y", self.word(self.addr["data_ov031_021c99e0"] + 4), 0)
        self.portrait_frames += 1

    def frame(self, phase, cursor):
        super().frame(phase, cursor)
        self.transfer_portrait(0, 0)

    def portrait_slide(self, call, mode, *, incoming=0):
        b = self.branches
        b.expect(call, 0x554, 1, mode)
        b.finish(1)
        expect("portrait slide mode", self.word(self.addr["data_ov031_021c99b0"] + 4), mode)
        b.expect(0x326B if mode == 2 else 0x32F6, 0xA01, 20)
        self.until(b.dispatch, RETURN)
        sequence, target = (incoming, 0) if mode == 2 else (3, 272)

        def draw():
            self.call("func_ov031_02174034")
            self.transfer_portrait(sequence, target)

        # The dispatch frame draws once before the 20 unblocked wait ticks.
        draw()
        self.maps.check_wait(b.vm, 20, draw=draw)
        expect("slide target", self.portrait_x, target)
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)

    def decline(self, language, answer):
        """Enter the purchase action with variable 3 = 989 and flag 0x276D set. Follow it through RET."""
        b, cpu = self.branches, self.cpu
        cells, anim, controller = (self.addr[name] + 4 for name in (
            "data_ov031_021c9970", "data_ov031_021c9980", "data_ov031_021c989c"))

        def caption(call, index, resume=None):
            # Check all requests, supplying immediate completion for dialogue only.
            b.expect(call, 0x882, 22, index, 0xFFFFFFFF, 0, 1, resume=resume)
            cpu.reg_write(ARGS[0], 0)

        b.expect(0x322E, 0x550, 0x261A, 1, start=0x3E24, entry=0x1730)
        stem = "data/npc22_bu01_R"
        expect("bar01 portrait", cpu.mem_read(b.base + 0x261A, len(stem) + 1), stem.encode() + b"\0")
        before = self.maps.heap_blocks()
        with self.packed(stem, "RPG2D_BU") as members:
            b.finish(limit=5000000)
        self.portrait_objects(members)
        banks = [self.word(cells), self.word(anim)]
        self.portrait_animator = self.word(controller)
        expect("portrait blocks", self.maps.heap_blocks() - before, {*banks, self.portrait_animator})
        expect("portrait animator size", self.word(self.portrait_animator - 12), 88)
        self.portrait_sequence(0x3240, 0, banks[1])
        self.portrait_slide(0x3265, 2)
        caption(0x3E3F, 9, RESUME)
        caption(0x3E4D, 176)
        b.read(0x3E53, 3, 989)
        caption(0x3E69, 150)
        caption(0x3E77, 151)
        b.read(0x3E7D, 0x276D, 1)
        caption(0x3E92, 178)
        b.expect(0x3E97, 0x888, 0)
        b.finish()
        b.expect(0x3E9D, 0x600, 2)
        b.finish()
        play_choice(self, language, answer, call=0x3EBB, entries=(317, 350, 351), flags=32, sprites=self)
        b.expect(0x3F37, 0x600, 3, resume=RESUME)
        b.finish()
        self.portrait_sequence(0x335C, 3, banks[1])
        caption(0x439B, 177)
        self.portrait_slide(0x32E9, 3)
        b.expect(0x3300, 0x551, 1, resume=RESUME)
        start = len(self.releases)
        b.finish()
        expect("portrait releases", self.releases[start:], banks)
        expect("portrait pointers", (self.word(cells), self.word(anim), self.word(controller)),
               (0, 0, self.portrait_animator))
        b.expect(0x43A8, 0x888, 0)
        b.finish()
        b.read(0x43AE, 3, 989)
        b.expect(0x43BB, 0x900, 3, 0)
        b.finish()
        b.expect(0x43C4, 0x900, 0x276D, 1)
        b.finish()
        self.until(b.returned, RETURN)
        expect("purchase return", (b.ips[-1], self.word(b.vm + 0x14), self.word(b.data)), (0x4442, 0, 0))
        expect("variable after decline", self.call("Save_GetVariable", 3, thumb=True), 0)
        expect("flag after decline", self.call("Save_GetVariable", 0x276D, thumb=True), 1)

    def load_layers(self, stem, script, rows, window, blocks):
        """Keep the four layers from slot 0 live during a separate script action."""
        b, addr = self.branches, self.addr
        target = next(row.target for row in rows if row.slot == 0)
        load, = rpg_ws.map_loads(script.code, target)
        expect(f"{stem} map window", (target, load.start, load.call, load.slot), (*window, 0))
        b.expect(load.call, 0x80, load.slot, *load.arguments, start=load.start)
        self.check_model(stem, script, b.dispatch, b.base, b.data, expected_slot=0, kind="scene")
        # Let the VM clear 0x80, then stop before it interprets the next command.
        self.until(addr["func_ov031_02162c88"] + 0x10C, b.returned + 12)
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        layer, = self.maps.live
        expect("map layers, nodes and blocks", (layer.count, sum(bool(n) for n in layer.nodes), len(layer.blocks)),
               (4, 3, blocks))
        return layer

    def check_layer_release(self, layer):
        released = self.releases[self.release_start:self.release_start + len(layer.blocks)]
        expect("layer list sweep", released[:3], [layer.nodes[i] for i in (0, 2, 1)])
        expect("released map blocks", set(released), layer.blocks)
        expect("empty layer lists", [self.word(head) for head in self.maps.heads], [0, 0, 0])
        for i in range(layer.first, layer.first + layer.count):
            for base, stride in ((self.maps.objects, 0x664), (self.maps.models, 0x64)):
                expect("free model or object", self.cpu.mem_read(base + i * stride + 4, 1)[0], 0)
        self.release_start += len(released)

    def finish_field(self, mode, layer, target, direct, *, stars=(0, 0)):
        vm = self.branches.vm
        self.countdown(mode)
        expect("release all model slots", self.maps.release_calls,
               [(i, self.addr["func_ov031_0217150c"] + 0x10) for i in range(25)])
        self.maps.release_calls.clear()
        expect("star cleanup", self.cleanups, [stars, (0, 0)])
        expect("exit slot 2", self.entries_seen, [(target, 0, 0)])
        expect("exit script command", self.commands, [1])
        expect("script stopped", (self.word(vm + 0x14), self.word(vm + 0x48) & 0xFFFF), (0, 0x19))
        self.check_layer_release(layer)
        expect("scene releases", self.releases[self.release_start:], direct)
        for widget in (self.dp, self.button):
            expect("cleared widget banks", self.words(widget, 12, 16), (0, 0))
        expect("cleared script", self.words(self.state, 0x6B0, 0x6B4, 0x6B8), (0, 0, 0))
        self.maps.check_heap(self.retained | self.survivors | set(self.managers))
        self.frame_step(3)
        expect("manager releases", self.releases[self.release_start:], direct + list(self.managers))

    def observe_exit(self):
        addr = self.addr
        self.cleanups, self.entries_seen, self.commands = [], [], []
        for name in ("func_ov031_0217736c", "func_ov031_02162b4c", "func_ov031_02165678",
                     "NNS_FndDestroyExpHeap", "NNS_FndCreateExpHeapEx", "Heap_FreeTransitionGroups",
                     "Overlay_LoadRequested"):
            self.hook(name, self.observe)
        for name in ("FS_LoadOverlayInfo", "FS_UnloadOverlay", "func_02036d28", "FS_SetDefaultDMA",
                     "Overlay_Install41Callbacks", "Overlay_Clear41Callbacks", "func_02032894",
                     "func_02033b5c", "func_020358b8", "func_0203641c", "func_ov031_0217796c"):
            self.hook(name, self.boundary)
        # Match the active pair and heap policy of a running story field.
        for offset, value in ((0, 31), (4, 28), (16, 31), (20, 28), (28, 1), (52, 1)):
            self.store(self.overlay + offset, value)
        self.store(addr["gFileSettings"] + 4, 1)

        self.release_start = len(self.releases)
        self.survivors = {self.word(self.word(self.maps.context + offset) + 4) - 8
                          for offset in range(0x2C, 0x3C, 4)}

    def check_entries(self, stem, script, rows):
        b = self.branches
        language, answer, mode, touch, stars = self.case
        b.bind(script)
        with self.maps.isolated(), b.case(f"{stem} exit {language}", {3: 989, 0x276D: 1}):
            layer = self.load_layers(stem, script, rows, (0x5CC0, 0x5CC8, 0x5CEB), 20)
            self.call("func_ov031_02166b24")
            self.prepare_scene()
            plate, _ = self.asset("func_ov031_0217d1b8", "data/DP_plate", self.dp, (12, 16, 4), 0x1480, 0x60)
            button, cells = self.asset("func_ov031_0217d53c", "data/menu_button_JP", self.button, (12, 16, 4), 0x1F80, 0x80)
            self.decline(language, answer)
            expect("wait and menu frames", self.portrait_frames, 42 + self.uploads)
            for site, data in layer.records.items():
                if self.cpu.mem_read(site, len(data)) != data:
                    raise SystemExit(f"bar01 changed a live map record at {site:#x}")
            self.cursor = self.words(self.owner, 0x30, 0x34, 12)
            self.menu_map = self.word(self.state + 0x5A8)
            expect("menu map size", self.word(self.menu_map - 12), 4096)
            widgets = [plate, button]
            if stars:
                self.cpu.mem_write(STACK + 0x100, struct.pack("<5H", 1, 2, 3, 4, 5))
                star, _ = self.asset("func_ov031_021771bc", "data/star", self.owner, (0x1C, 0x20, 4),
                                     0x1400, 0x40, STACK + 0x100)
                widgets.append(star)
            self.observe_exit()
            self.retained = (self.maps.blocks - self.survivors) | {
                self.word(self.scene + 4), self.step, self.menu_map, *self.cursor,
                self.portrait_animator, *(w[2] for w in widgets),
            }
            script_blocks = self.words(self.state, 0x6B4, 0x6B0)
            direct = [block for pair in widgets for block in pair[:2]] + list(script_blocks)
            self.maps.check_heap(self.retained | self.survivors | set(self.managers) | set(direct) | layer.blocks)
            if mode == 9:
                self.menu_input(cells, touch)
            else:
                self.call(REQUESTS[mode])
            expect("exit selected", (self.word(self.selector) & 0xFFFF, self.word(self.field + 4)), (mode, 1))
            self.finish_field(mode, layer, 0x5FC3, direct, stars=star[:2] if stars else (0, 0))
            self.swept = self.transition(mode)

    def verify_exit(self, root, table, case):
        self.table, self.case = table, case
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        self.cpu.mem_map(0x02FFF000, 0x1000)
        self.prepare()
        self.story_requests("bar01", False)
        expect("cursor loaded once", self.loads, 1)
        return self.swept


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="script and graphics source, defaults to the first link")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.rom or args.links[0] / "yugioh2011_eur.nds").read_bytes())
    # Exercise X and touch both with and without stars. The three other routes skip the sound timer.
    routes = [(9, False), (9, True), (9, True), (9, False), (10, False), (11, False), (12, False)]
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        count = frames = 0
        for i, (language, (mode, touch)) in enumerate(zip(LANGUAGES, routes, strict=True)):
            case = language, (1, 10)[i % 2], mode, touch, i % 2 == 0
            replay = Exit(root, files)
            count += replay.verify_exit(root, table, case)
            frames += replay.portrait_frames
        print(f"{root} story exit OK: 7 portrait releases, 7 menus, 4 sound countdowns, "
              f"7 transitions, {count} group releases, {frames} sub OAM uploads, 28 map layers")


if __name__ == "__main__":
    main()
