"""Replay the shared RPG model pools, PAC lookups and map object lifetime in Unicorn."""

import math
import struct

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
        for i, folder in enumerate(("RPG_SCRIPT_J", "RPG3D_MAP", "RPG3D_MAP_ANIM"), 1):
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
        folder = path.split("/")[1]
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


class MapModels:
    """Check command 0x80 from the first request through slot release or the first missing path."""

    def __init__(self, replay, stack):
        self.replay = replay
        self.loaded = 0
        self.animated = 0
        self.completed = 0
        self.missing = []
        cpu, addr, word = replay.cpu, replay.addr, replay.word
        cpu.mem_map(0x04000000, 0x1000)
        for port in (0x040002B4, 0x040002A0):
            cpu.hook_add(UC_HOOK_MEM_READ, math_result, begin=port, end=port)
        # Keep the callback and binding code. Skip sound, interrupt waits,
        # cache maintenance and the SDK resource setup and release calls.
        for name in ("Sound_Update", "func_02052f50", "DC_StoreAll", "func_0204ac10", "func_0204ae50"):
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

    def check_heap(self, expected):
        story = self.replay
        block = story.word(story.HEAP + 0x2C)
        live = set()
        while block:
            if not story.HEAP <= block < story.HEAP + story.HEAP_SIZE or block + 16 in live:
                raise SystemExit(f"invalid story heap block {block:#x}")
            live.add(block + 16)
            block = story.word(block + 12)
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
            if name == "func_ov028_02150574":
                self.animated += 1
                self.animation = result
            else:
                self.loaded += 1
                section = pac.u32(raw, 0x10)
                if raw[section:section + 4] != b"MDL0":
                    raise SystemExit(f"{story.path}: missing MDL0")
                entries = section + 8 + pac.u16(raw, section + 14)
                self.payloads.append((story.path, result, result + section + pac.u32(raw, entries + 4)))

    def load(self, label, index, slot, names, model, animation):
        story = self.replay
        cpu, addr, word = story.cpu, story.addr, story.word
        check("initialized map context", cpu.reg_read(UC_ARM_REG_R0), self.context)
        layers = [model, *(rpg_refs.converted_path(n, "/RPG3D_MAP/", False) if n else None for n in names[4:7])]
        sp = cpu.reg_read(UC_ARM_REG_SP)
        reads = []
        missing = None
        self.payloads = []
        self.animation = 0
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
        # Preserve the script and message allocations, including the zero-byte list.
        resources = {word(story.state + offset) for offset in (0x6B0, 0x6B4, 0x6B8)} - {0}
        expected = self.blocks | resources
        self.check_heap(expected)
        saved = bytes(cpu.mem_read(story.HEAP, story.HEAP_SIZE))
        counter = addr["gOverlayState"] + 0x28
        attempts = word(counter)
        state = addr["gGameState"]
        callback_state = bytes(cpu.mem_read(state, 0x3C))
        ticks = word(state + 0x38)
        releases = len(story.releases)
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
        if missing:
            check("missing path", cpu.reg_read(UC_ARM_REG_R0), 0)
            check("missing member", story.blob is None and story.path == missing, True)
            check("first layer before failure", word(slot + 4), self.objects if bound else 0)
            self.missing.append(missing)
        else:
            self.check_layers(label, index, slot, layers, animation)
            story.call("func_ov031_02171a0c", index)
            for offset in (4, 8, 12, 16, 0x18, 0x1C, 0x28, 0x2C, 0x38, 0x3C):
                check("released layer", word(slot + offset), 0)
            for i in range(len(self.payloads)):
                check("object returned", cpu.mem_read(self.objects + i * 0x664 + 4, 1)[0], 0)
                check("model returned", cpu.mem_read(self.models + i * 0x64 + 4, 1)[0], 0)
            check("animation returned", cpu.mem_read(self.animations + 4, 1)[0], 0)
            self.check_heap(expected)
            check("overlay count after map release", word(story.local + 4), len(resources))
            self.completed += 1
        if story.trace:
            print(f"{label} loaded {len(self.payloads)} models, "
                  + (f"missing {missing}" if missing else "slot released"))
        # Failed loads have no normal return. Isolate their partial state and
        # reset the main allocation counter for the separate script cleanup test.
        cpu.mem_write(story.HEAP, saved)
        cpu.mem_write(state, callback_state)
        cpu.mem_write(counter, struct.pack("<I", attempts))
        cpu.mem_write(story.local + 4, struct.pack("<I", len(resources)))
        del story.releases[releases:]

    def check_layers(self, label, index, slot, layers, animation):
        story = self.replay
        word, cpu = story.word, story.cpu
        count = 0
        for i, path in enumerate(layers):
            obj = word(slot + 4 + i * 4)
            if not path:
                check("unused layer", obj, 0)
                continue
            check("map object", obj, self.objects + count * 0x664)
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
            check("model record", model, self.models + count * 0x64)
            actual, buffer, first = self.payloads[count]
            if path != actual or cpu.mem_read(model + 0x24, len(path) + 1) != path.encode("ascii") + b"\0":
                raise SystemExit(f"{label}: wrong path for layer {i}")
            check("first MDL0 model", word(model + 0x18), first)
            check("BMD0 buffer", word(model + 0x1C), buffer)
            check("model references", word(model + 0x20), 1)
            check("animation record", word(obj + 0x184), self.animations if not i and animation else 0)
            count += 1
        check("loaded models", len(self.payloads), count)
        check("animation loaded", bool(self.animation), bool(animation))
        if animation:
            check("animation buffer", word(self.animations + 0x18), self.animation)
            check("animation references", word(self.animations + 0x1C), 1)
