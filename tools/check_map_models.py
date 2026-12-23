"""Replay the shared RPG model pools, PAC lookups and map object lifetime in Unicorn."""

import math
import struct
from contextlib import contextmanager
from dataclasses import dataclass

import lz
import pac
import rpg_refs
from check_shift import check
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)


class StoryArchives:
    """Supply index blocks to the game and check the resulting cartridge reads."""

    def __init__(self, replay, files):
        self.archives = {}
        self.members = {}
        # Separate, nonzero cartridge bases exercise index relocation on every PAC.
        folders = ("RPG_SCRIPT_J", "RPG3D_MAP", "RPG3D_MAP_ANIM", "RPG2D", "bin", "RPG2D_RA",
                   "RPG_SCRIPT_MES_IDX", "RPG_SCRIPT_MES_TXT")
        for i, folder in enumerate(folders, 1):
            name = rpg_refs.ROOT + folder + ".pac"
            archive = files[name]
            if len(archive) > 0x1000000:
                raise ValueError(f"{name} exceeds test cartridge window")
            self.archives[name.lower()] = (i << 24, archive)
            self.members[folder] = dict(pac.parse_pac(archive))
        for name in ("FS_InitFile", "FS_OpenFile", "FS_ReadFile", "FS_CloseFile"):
            pc = replay.addr[name]
            replay.cpu.hook_add(UC_HOOK_CODE, self.filesystem, name, begin=pc, end=pc)
        replay.call("Pac_Init", thumb=True)

    def filesystem(self, cpu, pc, size, name):
        file, dest, length = (cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 1
        if name == "FS_OpenFile":
            path = bytes(cpu.mem_read(dest, 128)).split(b"\0", 1)[0].decode("ascii").lstrip("/").lower()
            base, self.archive = self.archives[path]
            self.cursor = 0
            cpu.mem_write(file + 0x24, struct.pack("<I", base))
        elif name == "FS_ReadFile":
            check("story index block", length, pac.CHUNK)
            block = self.archive[self.cursor:self.cursor + length]
            check("available index bytes", len(block), length)
            cpu.mem_write(dest, block)
            self.cursor += length
            result = length
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def read(self, cpu, file, path, expected, length):
        offset, total, pos = struct.unpack("<III", cpu.mem_read(file, 12))
        folder = path.lstrip("/").split("/")[0]
        base, archive = self.archives[(rpg_refs.ROOT + folder + ".pac").lower()]
        start = offset - base
        if expected is None or total != len(expected) or pos + length > total or not 0 <= start <= len(archive) - total:
            raise SystemExit(f"{path}: invalid member read at {offset:#x}, size {total}, range {pos}+{length}")
        if archive[start:start + total] != expected:
            raise SystemExit(f"{path}: PAC lookup returned a different member")
        return pos, archive[start + pos:start + pos + length]


def math_result(cpu, access, address, size, value, user):
    """Supply the integer square root and signed quotient used by the geometry routines."""
    if address == 0x040002B4:
        check("64-bit square root mode", cpu.mem_read(0x040002B0, 1)[0], 1)
        operand = int.from_bytes(cpu.mem_read(0x040002B8, 8), "little")
        cpu.mem_write(address, struct.pack("<I", math.isqrt(operand)))
    else:
        check("64-bit division mode", cpu.mem_read(0x04000280, 1)[0], 2)
        numerator, denominator = struct.unpack("<qq", cpu.mem_read(0x04000290, 16))
        magnitude = abs(numerator) // abs(denominator)
        quotient = -magnitude if (numerator < 0) != (denominator < 0) else magnitude
        cpu.mem_write(address, struct.pack("<q", quotient))


# BYYP bytecode offsets. The first two windows contain three complete
# load/wait/release cycles. The other windows start at a release and
# need a separate load to populate the same slot first.
# Each tuple holds the map slot, initial load IP and release entry IPs.
REPLACEMENTS = {
    "dae05": (1, 0x6061, ()),
    "pop02": (2, 0x3E3E, ()),
    "lan03": (0, 0x60CF, (0x4DD3, 0x5E15, 0x650C, 0x69FF)),
    "pop01": (1, 0x4A3C, (0x3700,)),
    "std04": (0, 0x6B6B, (0x470D,)),
}


@dataclass(frozen=True)
class LiveMap:
    index: int
    first: int
    count: int
    animation: int
    nodes: tuple[int, ...]
    blocks: set[int]
    records: dict[int, bytes]


class MapModels:
    """Check command 0x80 from the first request through slot release or the first missing path."""

    def __init__(self, replay, stack, return_pc):
        self.replay = replay
        self.stack, self.return_pc = stack, return_pc
        self.loaded = 0
        self.animated = 0
        self.completed = 0
        self.missing = []
        self.cycles = self.waits = self.replacements = self.extra_models = self.empty_calls = 0
        self.scenes = self.scene_slots = self.scene_models = self.scene_nodes = 0
        cpu, addr, word = replay.cpu, replay.addr, replay.word
        self.heads = tuple(addr["data_ov031_021c" + suffix] for suffix in ("698c", "6990", "6980"))
        self.release_calls = []
        release = addr["func_ov031_02171a0c"]
        cpu.hook_add(UC_HOOK_CODE, self.observe_release, begin=release, end=release)
        cpu.mem_map(0x04000000, 0x1000)
        for port in (0x040002B4, 0x040002A0):
            cpu.hook_add(UC_HOOK_MEM_READ, math_result, begin=port, end=port)
        # Keep the callback and binding code. Skip sound, interrupt waits,
        # cache maintenance and the SDK resource setup and release calls.
        for name in ("Sound_Update", "OS_WaitVBlankIntr", "DC_StoreAll", "func_0204ac10", "func_0204ae50"):
            pc = addr[name]
            cpu.hook_add(UC_HOOK_CODE, self.skip, begin=pc, end=pc)

        # 0x0215F484 calls this initializer. Stop before unrelated graphics loads.
        start = addr["func_ov031_02168204"]
        cpu.reg_write(UC_ARM_REG_SP, stack)
        replay.until(start, start + 0x64)
        self.context = word(replay.state)
        pools = []
        blocks = {self.context}
        for i, (count, stride) in enumerate(((100, 0x664), (100, 0x64), (300, 0x20), (100, 0x18))):
            pool = word(self.context + 0x2C + 4 * i)
            first = word(pool + 4)
            check("pool capacity", word(pool), count)
            check("array count", word(first - 4), count)
            check("array stride", word(first - 8), stride)
            blocks.update((pool, first - 8))
            pools.append(first)
        self.objects, self.models, self.animations, _ = pools
        check("context and pool blocks", len(blocks), 9)
        self.blocks = blocks
        self.check_heap(blocks)
        shared = addr["data_ov028_0215c650"]
        check("model allocator", word(shared), self.context + 0x1C)
        check("model callback", word(shared + 4), addr["func_ov031_021681b4"])
        check("context enabled", cpu.mem_read(self.context + 12, 1)[0], 1)
        for name, delta in (
            ("func_ov028_0214c968", 0x24), ("func_ov028_021504f4", 0x24),
            ("func_ov028_02150574", 0x18), ("Str_Find", 0),
        ):
            pc = addr[name] + delta
            cpu.hook_add(UC_HOOK_CODE, self.observe, name, begin=pc, end=pc)

    @staticmethod
    def skip(cpu, pc, size, user):
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def heap_blocks(self):
        story = self.replay
        block = story.word(story.HEAP + 0x2C)
        live = set()
        while block:
            if not story.HEAP <= block < story.HEAP + story.HEAP_SIZE or block + 16 in live:
                raise SystemExit(f"invalid story heap block {block:#x}")
            live.add(block + 16)
            block = story.word(block + 12)
        return live

    def check_heap(self, expected):
        live = self.heap_blocks()
        if live != expected:
            raise SystemExit(f"unexpected story heap blocks: {live ^ expected}")

    def observe(self, cpu, pc, size, name):
        story = self.replay
        result = cpu.reg_read(UC_ARM_REG_R0)
        if name == "Str_Find":
            if not result:
                check("null path caller", cpu.reg_read(UC_ARM_REG_LR), story.addr["File_Load"] + 0x37)
                check("compression marker", cpu.reg_read(UC_ARM_REG_R1), story.addr["gFileLZMarker"])
                cpu.emu_stop()
        elif name == "func_ov028_0214c968":
            check("stored size", result, len(story.blob) if story.blob else 0)
        else:
            raw = lz.decompress(story.blob)
            if cpu.mem_read(result, len(raw)) != raw:
                raise SystemExit(f"{story.path}: expanded resource differs")
            self.sizes[result] = len(raw)
            if name == "func_ov028_02150574":
                self.animation = result
            else:
                section = pac.u32(raw, 0x10)
                if raw[section:section + 4] != b"MDL0":
                    raise SystemExit(f"{story.path}: missing MDL0")
                entries = section + 8 + pac.u16(raw, section + 14)
                self.payloads.append((story.path, result, result + section + pac.u32(raw, entries + 4)))

    @contextmanager
    def isolated(self):
        """Restore partial failures and only reset heap state between independent replays."""
        story = self.replay
        resources = {story.word(story.state + offset) for offset in (0x6B0, 0x6B4, 0x6B8)} - {0}
        self.baseline = self.blocks | resources
        self.script_count = len(resources)
        self.check_heap(self.baseline)
        self.release_calls.clear()
        self.live = []
        self.payloads = []
        with self.saved_allocations():
            yield

    @contextmanager
    def saved_allocations(self):
        story = self.replay
        cpu, addr = story.cpu, story.addr
        saved = [(site, bytes(cpu.mem_read(site, count))) for site, count in (
            (story.HEAP, story.HEAP_SIZE), (addr["gGameState"], 0x3C),
            (addr["gOverlayState"] + 0x28, 4), (story.local + 4, 4), story.story_bss,
        )]
        releases = len(story.releases)
        live = self.live.copy()
        try:
            yield
        finally:
            for site, data in saved:
                cpu.mem_write(site, data)
            del story.releases[releases:]
            self.live = live

    def load(self, label, index, slot, names, model, animation, *, kind):
        story = self.replay
        cpu, addr, word = story.cpu, story.addr, story.word
        check("initialized map context", cpu.reg_read(UC_ARM_REG_R0), self.context)
        layers = [model, *(rpg_refs.converted_path(n, "/RPG3D_MAP/", False) if n else None for n in names[4:7])]
        sp = cpu.reg_read(UC_ARM_REG_SP)
        reads = []
        missing = None
        self.payloads = []
        self.animation = 0
        self.sizes = {}
        for path in (model, animation, *layers[1:]):
            if not path:
                continue
            if len(path) >= 0x40:
                raise SystemExit(f"{label}: path does not fit the model record: {path}")
            folder, member = path.lstrip("/").split("/")
            blob = story.archives.members[folder].get(member.lower())
            pointer = sp + (0xC if path == animation else 0x10C)
            for request in ("File_GetStoredSize", "File_Load"):
                story.requests.append((request, path, blob, pointer))
            if blob is None:
                missing = path
                break
            reads.extend(((0, 4), (0, len(blob))))
        before = self.baseline.union(*(item.blocks for item in self.live))
        self.check_heap(before)
        state = addr["gGameState"]
        ticks = word(state + 0x38)
        story.reads = []
        stop = addr["func_ov031_02162c88"] + 0x10C
        cpu.ctl_remove_cache(stop, stop + 4)
        cpu.emu_start(addr["func_ov028_02150184"], stop, count=50000000)
        check(label + " load stop", cpu.reg_read(UC_ARM_REG_PC), addr["Str_Find"] if missing else stop)
        check("pending map lookup", story.pending_lookup, False)
        check("expanded buffers", len(self.payloads) + bool(self.animation), len(reads) // 2)
        bound = 0 if missing == animation and missing else len(self.payloads)
        check("model callback count", word(state + 0x38), ticks + len(self.payloads) + bound)
        if story.requests or story.reads != reads:
            raise SystemExit(f"{label}: unexpected model requests or reads {story.reads}")
        if kind == "scene":
            self.scene_models += len(self.payloads)
        elif kind == "replacement":
            self.extra_models += len(self.payloads)
        elif kind == "entry":
            self.loaded += len(self.payloads)
            self.animated += bool(self.animation)
        elif kind != "gate":
            raise ValueError(f"unknown map load kind {kind!r}")
        if missing:
            check("missing path", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("missing member", story.blob is None and story.path == missing, True)
            check("first layer before failure", word(slot + 4), self.objects if bound else 0)
            if kind in ("replacement", "scene"):
                raise SystemExit(f"{label}: missing map resource {missing}")
            if kind == "entry":
                self.missing.append(missing)
        else:
            self.check_layers(label, index, slot, layers, animation, before)
            if kind == "entry":
                # Compare the single-slot command and the scene reset from the
                # same loaded map. Reuse the load command's slot argument for 0x81.
                with self.saved_allocations():
                    args = word(addr["data_ov031_02198304"] + 0x24) + 4
                    check("loaded slot argument", word(args), index)
                    story.call("func_ov031_02165678", 0x81, args)
                    self.check_single_release(index)
                self.release_all()
                self.completed += 1
        if story.trace:
            outcome = f"missing {missing}" if missing else ("slot released" if kind == "entry" else "slot live")
            print(f"{label} loaded {len(self.payloads)} models, {outcome}")
        return missing

    def observe_release(self, cpu, pc, size, user):
        self.release_calls.append((cpu.reg_read(UC_ARM_REG_R0), cpu.reg_read(UC_ARM_REG_LR)))

    def check_wait(self, vm, ticks):
        """Check command 0xA01 and the countdown called from state 5."""
        story = self.replay
        state, word = story.state, story.word
        check("suspended VM", word(vm + 0x14), 2)
        check("map wait state", word(state + 0xC8), 5)
        check("map wait count", word(state + 0xE4), ticks)
        check("map wait gate", story.cpu.mem_read(state + 0x6C0, 1)[0], 0)
        # Run a held update separately before counting the unblocked ones.
        story.cpu.mem_write(state + 0x6C0, b"\x01")
        story.call("func_ov031_0216c214")
        check("held map wait", word(state + 0xE4), ticks)
        check("held map state", word(state + 0xC8), 5)
        story.cpu.mem_write(state + 0x6C0, b"\x00")
        for remaining in reversed(range(ticks)):
            story.call("func_ov031_0216c214")
            check("map wait remaining", word(state + 0xE4), remaining)
            check("map resume state", word(state + 0xC8), 5 if remaining else 1)

    def check_single_release(self, index):
        # The adapter tail-calls the release function, preserving the dispatcher's LR.
        self.check_released(index, [(index, self.replay.addr["func_ov031_02165678"] + 0x9AC)])

    def check_scene(self, args):
        """Remove each slot independently from the same scene, then reset all slots together."""
        story = self.replay
        for item in self.live:
            with self.saved_allocations():
                story.cpu.mem_write(args, struct.pack("<I", item.index))
                story.call("func_ov031_02165678", 0x81, args)
                self.check_single_release(item.index)
        self.scenes += 1
        self.scene_slots += len(self.live)
        self.scene_nodes += sum(bool(node) for item in self.live for node in item.nodes)
        self.release_all()

    def release_all(self):
        # Case 3 calls the full reset at 0x0216B194 before running the new script.
        story = self.replay
        cpu, word = story.cpu, story.word
        loop = story.addr["func_ov031_0217150c"]
        nodes = [item.nodes[i] for i in (0, 2, 1) for item in self.live if item.nodes[i]]
        before = word(story.local + 4)
        releases = len(story.releases)
        cpu.reg_write(UC_ARM_REG_SP, self.stack)
        cpu.reg_write(UC_ARM_REG_LR, self.return_pc)
        story.until(story.addr["func_ov031_0216ab88"], loop)
        # The seven-list sweep precedes the 25-slot loop. Layer 3 is
        # swept before layer 2, even though their objects load in order.
        if story.releases[releases:] != nodes or any(map(word, self.heads)):
            raise SystemExit("scene reset did not release all layer nodes before the slot loop")
        check("overlay count before slot loop", word(story.local + 4), before - len(nodes))
        story.until(loop, self.return_pc)
        self.check_released(None, [(slot, loop + 0x10) for slot in range(25)])

    def check_released(self, index, calls):
        story = self.replay
        cpu, word = story.cpu, story.word
        if self.release_calls != calls:
            raise SystemExit(f"unexpected map release calls: {self.release_calls}")
        self.release_calls.clear()
        for number in range(25) if index is None else (index,):
            slot = story.addr["data_ov031_021c7ac8"] + number * 0x130
            for offset in (4, 8, 12, 16, 0x18, 0x1C, 0x28, 0x2C, 0x38, 0x3C):
                check("released layer", word(slot + offset), 0)
        for item in self.live:
            if index is not None and item.index != index:
                continue
            for i in range(item.first, item.first + item.count):
                check("object returned", cpu.mem_read(self.objects + i * 0x664 + 4, 1)[0], 0)
                check("model returned", cpu.mem_read(self.models + i * 0x64 + 4, 1)[0], 0)
            if item.animation:
                check("animation returned", cpu.mem_read(item.animation + 4, 1)[0], 0)
        remaining = [] if index is None else [item for item in self.live if item.index != index]
        if not remaining:
            check("animation pool clear", cpu.mem_read(self.animations + 4, 1)[0], 0)
        self.check_live(remaining)
        self.live = remaining

    def check_live(self, remaining):
        """Surviving nodes keep their original ordinals even after an unlink."""
        story = self.replay
        word, cpu = story.word, story.cpu
        count = self.script_count
        for item in remaining:
            count += item.count + bool(item.animation)
            for site, data in item.records.items():
                if cpu.mem_read(site, len(data)) != data:
                    raise SystemExit(f"map slot {item.index} changed at {site:#x}")
        for i, head in enumerate(self.heads):
            original = [item.nodes[i] for item in self.live if item.nodes[i]]
            owners = [item for item in remaining if item.nodes[i]]
            nodes = [item.nodes[i] for item in owners]
            count += len(nodes)
            check("layer head", word(head), nodes[0] if nodes else 0)
            for j, item in enumerate(owners):
                node = nodes[j]
                slot = story.addr["data_ov031_021c7ac8"] + item.index * 0x130
                check("previous layer node", word(node), nodes[j - 1] if j else 0)
                check("next layer node", word(node + 4), nodes[j + 1] if j + 1 < len(nodes) else 0)
                check("layer node owner", word(node + 8), slot + 0x14 + 0x10 * i)
                check("layer node ordinal", cpu.mem_read(node + 12, 1)[0], original.index(node))
                check("layer node group", word(node + 0x10), 0)
        check("overlay count with maps", word(story.local + 4), count)
        self.check_heap(self.baseline.union(*(item.blocks for item in remaining)))

    def check_layers(self, label, index, slot, layers, animation, before):
        story = self.replay
        word, cpu = story.word, story.cpu
        start = sum(item.count for item in self.live)
        record = self.animations + 0x20 * sum(bool(item.animation) for item in self.live) if animation else 0
        records = {slot: bytes(cpu.mem_read(slot, 0x130))}
        count = 0
        for i, path in enumerate(layers):
            obj = word(slot + 4 + i * 4)
            if not path:
                check("unused layer", obj, 0)
                continue
            check("map object", obj, self.objects + (start + count) * 0x664)
            if struct.unpack("<3I", cpu.mem_read(obj + 0x24, 12)) != (0, 0x400, 0):
                raise SystemExit(f"{label}: unexpected initial vector for layer {i}")
            if i:
                link = slot + 0x14 + 0x10 * (i - 1)
                check("active layer", word(link), 1)
                check("layer object", word(link + 4), obj)
                extra = story.addr["data_ov031_021c6ac8"] + index * 0x200 if i == 2 else 0
                check("layer data", word(link + 8), extra)
            check("object mode", word(obj + 0x29C), 3 if i == 2 else 1)
            model = word(obj + 0x180)
            check("model record", model, self.models + (start + count) * 0x64)
            actual, buffer, first = self.payloads[count]
            if path != actual or cpu.mem_read(model + 0x24, len(path) + 1) != path.encode("ascii") + b"\0":
                raise SystemExit(f"{label}: wrong path for layer {i}")
            check("first MDL0 model", word(model + 0x18), first)
            check("BMD0 buffer", word(model + 0x1C), buffer)
            check("model references", word(model + 0x20), 1)
            check("animation record", word(obj + 0x184), record if not i else 0)
            records[obj] = bytes(cpu.mem_read(obj, 0x664))
            records[model] = bytes(cpu.mem_read(model, 0x64))
            count += 1
        check("loaded models", len(self.payloads), count)
        check("animation loaded", bool(self.animation), bool(animation))
        if animation:
            check("animation buffer", word(record + 0x18), self.animation)
            check("animation references", word(record + 0x1C), 1)
            records[record] = bytes(cpu.mem_read(record, 0x20))
        blocks = self.heap_blocks() - before
        # Binding can change the expanded files. Capture their post-bind bytes
        # to check that later loads and unrelated releases leave them intact.
        for buffer, size in self.sizes.items():
            records[buffer] = bytes(cpu.mem_read(buffer, size))
        nodes = []
        for i, head in enumerate(self.heads):
            tail = next((item.nodes[i] for item in reversed(self.live) if item.nodes[i]), 0)
            node = word(tail + 4 if tail else head)
            check("appended layer node", bool(node), bool(layers[i + 1]))
            if node and node not in blocks:
                raise SystemExit(f"{label}: layer node {node:#x} outside new allocations")
            nodes.append(node)
        self.live.append(LiveMap(index, start, count, record, tuple(nodes), blocks, records))
        self.check_live(self.live)
