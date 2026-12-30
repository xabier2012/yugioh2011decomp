"""Follow BYYP reward scripts through card grants, captions and the repeat DP bonus."""

import struct
from contextlib import contextmanager, nullcontext

import bgtiles
import card_picture64
import lz
import ncgr
import ntbg
import nttx
import txblocks
from card_prop import CID_FIRST, INDEX_MASK, RECORD_COUNT
from check_reward_sprites import RESUME, RewardSprites
from check_shift import check
from check_story_dialogue import check_dialogue
from check_story_dp import REWARD_STARTS, balance, repeat_bonus
from check_story_text import play_caption
from message_text import LANGUAGES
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

# CID to internal index, frame number and frame path suffix.
CARDS = {0x2044: (3344, 10, "sync"), 0x2098: (3420, 7, "mahou")}
# Slot and calls to the display, grant and selector wrappers.
CARD_CALLS = {
    "dae05": (0, 0x7BE3, 0x7C02, 0x7C13),
    "bad09": (0, 0x34FB, 0x351A, 0x352B),
    "car02": (1, 0x384E, 0x386E, 0x387F),
}
# System message, call to 0x1AFD, next command and arguments.
REWARDS = {
    "dae05": (505, 0x7C21, (0x888, 0x1D36, (0,))),
    "bad09": (503, 0x3539, (0x554, 0x182E, (0, 3))),
    "car02": (505, 0x388D, (0x554, 0x182E, (1, 3))),
}


def presentation(branch, *commands, start=None):
    """Run every VM instruction, returning zero for scene handlers outside the caption test."""
    story = branch.story
    for expected in commands:
        branch.ips, branch.results = [], []
        if start is not None:
            story.start_map_window(start, branch.data)
            start = None
        else:
            story.until(branch.returned, branch.dispatch)
        command, _ = story.command(branch.label, branch.script.code, branch.vm, branch.data)
        op, *args = expected
        check("scene command", command, op)
        for i, value in enumerate(args, 1):
            check(f"scene argument {i}", story.word(branch.data + 4 * i), value)
        branch.cpu.reg_write(UC_ARM_REG_R0, 0)


def frame_bitmap(raw):
    """Expand a reward frame as the ARM software decoder does, in scanline order."""
    texture = nttx.block_layout(raw)
    if texture.size != (128, 128):
        raise ValueError(f"unexpected reward frame size {texture.size}")
    palette = [struct.unpack_from("<H", raw, pos)[0] | 0x8000 for pos in ntbg.color_offsets(raw).values()]
    indices = txblocks.indices(raw, texture)
    pixels = bytearray(0x8000)

    def mix(a, b, weight_a, weight_b):
        color = 0x8000
        for shift in (0, 5, 10):
            x, y = a >> shift & 31, b >> shift & 31
            color |= ((x * weight_a + y * weight_b) >> 3) << shift
        return color

    for block, (mode, base) in enumerate(txblocks.descriptors(raw, texture)):
        a, b = palette[base:base + 2]
        if mode == 0:
            colors = (a, b, palette[base + 2], 0)
        elif mode == 1:
            colors = (a, b, mix(a, b, 4, 4), 0)
        elif mode == 2:
            colors = palette[base:base + 4]
        else:
            # At 0x02173AD4 the last index uses 3*a + 4*b, divided by eight.
            colors = (a, b, mix(a, b, 5, 3), mix(a, b, 3, 4))
        row, column = divmod(block, 32)
        for y in range(row * 4, row * 4 + 4):
            start = y * 128 + column * 4
            struct.pack_into("<4H", pixels, start * 2, *(colors[i] for i in indices[start:start + 4]))
    return bytes(pixels)


def check_reward_frames(story, source, output):
    """Call the bitmap decoder directly for the complete RPG frame set."""
    cpu = story.cpu
    start = story.addr["func_ov031_02173980"]
    members = story.archives.members["RPG2D_BU"]
    names = {name for name in members if name.startswith("rpgcard_frame128_")}
    frames = ("nomal", "kouka", "gisiki", "yugo", "mahou", "wana", "token", "sync")
    if names != {f"rpgcard_frame128_{stem}.lz5tx" for stem in frames}:
        raise ValueError("unexpected RPG card frames")
    guard = b"\xA5" * 16
    for name in sorted(names):
        raw = lz.decompress(members[name])
        expected = frame_bitmap(raw)
        cpu.mem_write(source, raw)
        cpu.mem_write(output - 16, guard + bytes(v ^ 255 for v in expected) + guard)
        cpu.reg_write(UC_ARM_REG_R0, output)
        cpu.reg_write(UC_ARM_REG_R1, source)
        cpu.reg_write(UC_ARM_REG_SP, story.maps.stack)
        cpu.reg_write(UC_ARM_REG_LR, story.maps.return_pc)
        story.run(start, story.maps.return_pc, limit=2000000)
        check("frame decoder stack", cpu.reg_read(UC_ARM_REG_SP), story.maps.stack)
        if cpu.mem_read(output - 16, len(expected) + 32) != guard + expected + guard:
            raise SystemExit(f"{name}: wrong reward frame bitmap or guard")
    return len(names)


def picture_tiles(record):
    """Expand the edited tile banks, preserving transparent color zero."""
    card_picture64.layout(record)
    indices = ncgr.tile_indices(bgtiles.to_image(record), card_picture64.SHEET)
    return bytes(value if value & 15 else 0 for value in indices)


class RewardDisplay:
    """Check a slot in 0x556, including both palette transfers and all temporary storage."""

    PALETTE = 0x068A1E00

    def __init__(self, story, cid, slot):
        self.story, self.cid = story, cid
        self.obj = 0x06600000 + 0xE000 * slot
        self.other_obj = 0x06600000 + 0xE000 * (1 - slot)
        index, self.frame, stem = CARDS[cid]
        self.path = f"/RPG2D_BU/rpgcard_frame128_{stem}.LZ5tx"
        members = story.archives.members
        self.blob = members["RPG2D_BU"][self.path.split("/")[-1].lower()]
        self.raw = lz.decompress(self.blob)
        self.bitmap = frame_bitmap(self.raw)
        self.pictures = members["card"][card_picture64.DATA]
        size = card_picture64.SIZE
        self.record = self.pictures[index * size:(index + 1) * size]
        self.tiles = picture_tiles(self.record)
        self.palette = self.record[28:540]
        self.reads = [(0, 4), (0, len(self.blob)), (index * size, size)]
        dma = ["func_02089060", "MI_WaitDma"]
        self.expected = ["func_ov031_02173c68", "MI_UncompressLZ8", "func_ov031_02173980",
                         "MIi_CpuCopy16", "Card_LoadPicture64", *dma, "Display_LoadExpandedGraphics", *dma]
        self.events = []
        flags = story.addr["data_ov031_021c987c"]
        self.ready = flags + 4 * slot
        self.neighbor = flags + 4 * (1 - slot)

    def observe(self, cpu, pc, size, name):
        story = self.story
        a, b, c, d = (cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
        if len(self.events) >= len(self.expected) or self.expected[len(self.events)] != name:
            raise SystemExit(f"unexpected reward call {name} after {self.events}")
        self.events.append(name)
        if name == "func_ov031_02173c68":
            check("reward frame", a, self.frame)
        elif name == "MI_UncompressLZ8":
            self.source, self.expanded = a, b
        elif name == "func_ov031_02173980":
            self.buffer = a
            check("frame input", b, self.expanded)
            if cpu.mem_read(b, len(self.raw)) != self.raw:
                raise SystemExit("wrong reward frame texture")
        elif name == "MIi_CpuCopy16":
            check("frame buffer", a, self.buffer)
            check("frame destination", b, self.obj)
            check("frame size", c, len(self.bitmap))
        elif name == "Card_LoadPicture64":
            check("picture CID", a, self.cid)
            if story.requests or story.pending_lookup:
                raise SystemExit("unfinished reward frame requests")
            # This loader opens the member directly, without calling File_Load.
            story.path, story.blob = "card/CARD_5bg64x64.bin", self.pictures
            story.buffer, story.pending_lookup = story.addr["sCard5bg64x64Path"], True
        elif name == "Display_LoadExpandedGraphics":
            self.target = a
            check("picture handle", story.word(a), self.picture)
        else:
            check("reward DMA channel", a, 3)
            if name == "func_02089060":
                if self.events.count(name) == 1:
                    self.picture = b - 28
                    if cpu.mem_read(self.picture, len(self.record)) != self.record:
                        raise SystemExit("wrong 64x64 reward record")
                check("palette source", b, self.picture + 28)
                check("palette destination", c, self.PALETTE)
                check("palette length", d, len(self.palette))
                cpu.mem_write(c, bytes(cpu.mem_read(b, d)))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def show(self, branch):
        story, cpu = self.story, branch.cpu
        sp = cpu.reg_read(UC_ARM_REG_SP)
        for request in ("File_GetStoredSize", "File_Load"):
            story.requests.append((request, self.path, self.blob, sp - 0x130))
        ticks = story.addr["gGameState"] + 0x38
        before = story.word(ticks)
        waits = story.maps.vblanks
        check("initial reward slot", story.word(self.ready), 0)
        neighbor = story.word(self.neighbor)
        pixels = self.bitmap + self.tiles
        other = bytes(cpu.mem_read(self.other_obj, len(pixels)))
        guard = b"\xA5" * 16
        cpu.mem_write(self.obj, bytes(x ^ 255 for x in pixels) + guard)
        cpu.mem_write(self.PALETTE - 16, guard + bytes(x ^ 255 for x in self.palette) + guard)
        hooks = []
        try:
            for name in dict.fromkeys(self.expected):
                pc = story.addr[name]
                hooks.append(cpu.hook_add(UC_HOOK_CODE, self.observe, name, begin=pc, end=pc))
            branch.finish(limit=2500000)
        finally:
            for hook in hooks:
                cpu.hook_del(hook)
        if self.events != self.expected:
            raise SystemExit(f"{branch.label}: wrong reward transfers {self.events}")
        check("display stack", cpu.reg_read(UC_ARM_REG_SP), sp)
        check("display VBlank waits", story.maps.vblanks, waits + 1)
        check("display callback", story.word(ticks), before + 1)
        check("reward ready", story.word(self.ready), 1)
        check("adjacent reward slot", story.word(self.neighbor), neighbor)
        for site, data in ((self.obj, pixels + guard), (self.other_obj, other),
                           (self.PALETTE - 16, guard + self.palette + guard)):
            if cpu.mem_read(site, len(data)) != data:
                raise SystemExit(f"{branch.label}: wrong reward data or guard at {site:#x}")
        # The frame came through 0x0214C968 but 0x02173E48 frees it with
        # Heap_Free. Only the bitmap goes through overlay 28's release wrapper.
        story.maps.direct_frees += 1
        branch.displays += 1
        if story.trace:
            print(f"{branch.label}: {self.path}, {len(self.tiles)} picture bytes, two palette copies")


def collect_card(branch, stem, lang, cid, index, sprites, *, keep_collection):
    """Run 0x556 and 0x557 with a seeded collection or the one left by the exchange."""
    story, cpu = branch.story, branch.cpu
    start = story.addr["gSaveProfile"] + 0x906
    saved = bytes(cpu.mem_read(start, RECORD_COUNT // 2 + RECORD_COUNT))
    # Both sample cards have even indices. Preserve the high nibble and
    # exercise first acquisition, repeat acquisition and the nine-copy limit.
    check("even reward index", index % 2, 0)
    copies = index // 2
    flags = RECORD_COUNT // 2 + index
    expected = bytearray(saved)
    if not keep_collection:
        count = (0, 1, 8, 9)[LANGUAGES.index(lang) % 4]
        expected[copies] = 0xA0 | count
        expected[flags] = 0x21 if count else 0x20
    count = expected[copies] & 15
    try:
        if not keep_collection:
            cpu.mem_write(start, bytes(expected))
        slot, show, grant, _ = CARD_CALLS[stem]
        branch.expect(show, 0x556, slot, cid)
        display = RewardDisplay(story, cid, slot)
        with card_tables(story, lang, cid, index, display=display):
            display.show(branch)
        expected[flags] |= 2
        if cpu.mem_read(start, len(expected)) != expected:
            raise SystemExit(f"unexpected picture flag change for {cid:#x}")
        sprites.enter()
        branch.expect(grant, 0x557, cid, 1, resume=RESUME)
        with card_tables(story, lang, cid, index, grant=True):
            branch.finish()
        expected[copies] = (expected[copies] & 0xF0) | min(count + 1, 9)
        if not (expected[flags] & 1):
            expected[flags] |= 8
        expected[flags] |= 1
        if cpu.mem_read(start, len(expected)) != expected:
            raise SystemExit(f"unexpected collection change for {cid:#x} with {count} copies")
    finally:
        if not keep_collection:
            cpu.mem_write(start, saved)


def select_reward(branch, stem, cid, repeat, lang, index, *, keep_collection=False):
    """Follow SI from the script prologue through the display, grant and text selector."""
    if stem == "dae05":
        branch.expect(0x7AC9, 0x901, 0x29CB, start=0x7AC2)
        branch.finish(1)
        branch.read(0x7B2B, 0x29CD, 1)
        presentation(branch,
                     (0x550, 0x2C00), (0x552, 1, 3), (0x552, 1, 0), (0x554, 1, 2), (0xA01, 20),
                     (0x882, 203, 614), (0x882, 203, 615), (0x554, 1, 3), (0xA01, 20), (0x551, 1), (0x888, 0))
        branch.read(0x7B95, 0x4F08, int(repeat))
        if not repeat:
            branch.expect(0x7BA5, 0x900, 0x4F08, 1)
            branch.finish()
        # Profile flag 20232 is bit 232 in the profile flag array.
        flag = branch.story.addr["gSaveProfile"] + 0x288C + 29
        check("claimed reward", branch.cpu.mem_read(flag, 1)[0] & 1, 1)
        presentation(branch, (0x31C, 3, 4, 0x2C3C if repeat else 0x2C14),
                     (0x318, 3, 4, 0), (0xA01, 30), (0x980, 0x116), (0xA01, 120))
        if repeat:
            presentation(branch, (0x980, 0x1AA))
            branch.expect(0x7C60, 0x889, 10)
            branch.finish()
            return
        presentation(branch, (0x980, 0x63))
    elif stem == "bad09":
        presentation(branch, (0x980, 0x63), start=0x34E3)
    else:
        branch.expect(0x487D, 0x901, 0x30, start=0x487A)
        branch.finish(cid)
        branch.read(0x3804, 0x30, cid)
        presentation(branch, (0x31C, 2, 4, 0x22FE), (0x318, 2, 4, 0), (0xA01, 30),
                     (0x980, 0x116), (0xA01, 120), (0x980, 0x63))

    sprites = RewardSprites(branch, stem, CARD_CALLS[stem][0])
    sprites.load()
    collect_card(branch, stem, lang, cid, index, sprites, keep_collection=keep_collection)
    presentation(branch, (0x980, 0x1AB if stem == "bad09" else 0x1AA))
    selector = CARD_CALLS[stem][3]
    sprites.wait(selector - 5, 60, 0)
    branch.expect(selector, 0x889, cid, resume=RESUME)
    branch.finish()
    return sprites


@contextmanager
def card_tables(story, lang, cid, index, *, grant=False, display=None):
    """Check all ten tables at the display, grant or name lookup and follow their release."""
    cpu, addr = story.cpu, story.addr
    members = story.archives.members
    bin2 = members["bin2"]
    # The field reader defaults an unset selector to 10. Card_GetInternalId returns zero for it.
    if cid == 10 and not grant and display is None:
        raw_id = 0
    else:
        raw_id, = struct.unpack_from("<H", bin2["card_intid.bin"], (cid - CID_FIRST) * 2)
    check("reward card index", raw_id & INDEX_MASK, index)
    first, _, end = struct.unpack_from("<III", bin2[f"card_indx_{lang}.bin"], index * 8)
    name = bin2[f"card_name_{lang}.bin"][first:end].rstrip(b"\0")
    if (not name) != (cid == 10) or end > len(bin2[f"card_name_{lang}.bin"]):
        raise SystemExit(f"invalid reward name for {cid:#x} in {lang}")

    table = addr["data_ov031_021c992c" if grant else "gCaptionCards"]
    consumer = "Card_AddCopies" if grant else "Card_GetName"
    if display:
        table, consumer = addr["data_ov031_021c98a4"], "Card_GetFrame"
    registered = addr["sCardDb"] + 0x10
    saved = bytes(cpu.mem_read(registered, 4))
    offsets = []
    payloads = []
    parts = []
    reads = []
    for field, symbol, path in (
        (0x38, "sCardPropPath", "bin2/CARD_Prop.bin"),
        (0x3C, "sCardIntIDPath", "bin2/CARD_IntID.bin"),
        (0x30, "sCard5bg24x32IdxPath", "card/CARD_5bg24x32_idx.bin"),
        (0x08, "sCardIndexPath", "bin2/CARD_Indx_#.bin"),
        (0x04, "sCardNamePath", "bin2/CARD_Name_#.bin"),
        (0x0C, "sCardSortPath", "bin2/CARD_Sort_#.bin"),
        (0x14, "sDlgIndexPath", "bin2/DLG_Indx_#.bin"),
        (0x18, "sDlgTextPath", "bin2/DLG_Text_#.bin"),
        (0x1C, "sGameIndexPath", "bin2/GAME_Indx_#.bin"),
        (0x20, "sGameTextPath", "bin2/GAME_Text_#.bin"),
    ):
        folder, member = path.replace("#", lang).split("/")
        blob = members[folder][member.lower()]
        start, stop = 0, len(blob)
        if field in (0x14, 0x18):
            # Card_LoadDialogTexts reads 80 offsets and the 79 intervening strings.
            if field == 0x14:
                start, stop = 500 * 4, 580 * 4
                bounds = struct.unpack_from("<80I", blob, start)
            else:
                start, stop = bounds[0], bounds[-1]
            parts.append((addr[symbol], path, blob, field, start, stop - start))
        else:
            story.requests.append(("File_Load", path, blob, addr[symbol]))
        reads.append((start, stop - start))
        offsets.append(field)
        payloads.append(blob[start:stop])

    blocks = []
    before = len(story.reads)
    releases = len(story.releases)
    allocated = len(story.allocations)

    def observe(uc, pc, size, action):
        if action == "part":
            if not parts or story.pending_lookup:
                raise SystemExit("unexpected reward dialogue read")
            site, path, blob, field, start, length = parts.pop(0)
            story.expect(UC_ARM_REG_R0, site, path)
            check("dialogue allocation", uc.reg_read(UC_ARM_REG_R1), story.word(table + field))
            check("dialogue start", uc.reg_read(UC_ARM_REG_R2), start)
            check("dialogue bytes", uc.reg_read(UC_ARM_REG_R3), length)
            story.path, story.blob = path.replace("#", lang), blob
            story.buffer, story.pending_lookup = uc.reg_read(UC_ARM_REG_SP) - 0x114, True
            return
        check("reward CID", uc.reg_read(UC_ARM_REG_R0), cid)
        if grant:
            check("copies granted", uc.reg_read(UC_ARM_REG_R1), 1)
        check("registered card table", story.word(registered), table)
        check("reward language", story.word(table), LANGUAGES.index(lang))
        for field, expected in zip(offsets, payloads):
            block = story.word(table + field)
            if not story.HEAP <= block <= story.HEAP + story.HEAP_SIZE - len(expected):
                raise SystemExit(f"invalid card allocation at +{field:#x}")
            if uc.mem_read(block, len(expected)) != expected:
                raise SystemExit(f"wrong card table at +{field:#x}")
            blocks.append(block)

    hooks = []
    try:
        for action, symbol in (("part", "File_ReadPart"), ("consume", consumer)):
            pc = addr[symbol]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, action, begin=pc, end=pc))
        yield name
        freed = blocks[8:] + blocks[:8]
        if display:
            allocations = [(0x8000, 16), *((size, 4) for _, size in reads),
                           (len(display.raw), 4), (len(display.blob), 4), (len(display.record), 4), (0x28, 4)]
            if story.allocations[allocated:] != allocations:
                raise SystemExit(f"wrong display allocations for {cid:#x}")
            reads.extend(display.reads)
            freed = [display.source, display.expanded, display.target, display.picture, *freed, display.buffer]
        if story.pending_lookup or story.requests or parts or story.reads[before:] != reads:
            raise SystemExit("wrong card reward reads")
        if len(blocks) != 10 or len(set(blocks)) != 10 or story.releases[releases:] != freed:
            raise SystemExit("wrong card table releases")
        if any(cpu.mem_read(table + 4, 0x40)):
            raise SystemExit("card table still holds released pointers")
        story.maps.check_live(story.maps.live)
    finally:
        cpu.mem_write(registered, saved)
        for hook in hooks:
            cpu.hook_del(hook)


def reward_cases(branch, stem):
    story = branch.story
    message, call, following = REWARDS[stem]
    if stem == "car02":
        # A zero value skips the call at 0x4884 and takes the script exit.
        with branch.case("car02 no reward", {0x30: 0}):
            branch.expect(0x487D, 0x901, 0x30, start=0x487A)
            branch.finish(0)
            presentation(branch, (1, 0))
            if 0x37FE in branch.ips or 0x4887 not in branch.ips:
                raise SystemExit("car02 did not skip the reward")
        cases = [(cid, False, {0x30: cid}) for cid in CARDS]
    elif stem == "dae05":
        cases = [(0x2044, repeat, {0x29CB: 1, 0x29CD: 1, 0x4F08: int(repeat)}) for repeat in (False, True)]
    else:
        cases = [(0x2098, False, {})]
    for cid, repeat, variables in cases:
        index = CARDS[cid][0]
        for language, lang in enumerate(LANGUAGES):
            label = f"{stem} reward {lang} " + ("10 DP" if repeat else f"CID {cid:#x}")
            points = balance(branch, REWARD_STARTS[language]) if repeat else nullcontext()
            with branch.case(label, variables), points:
                branch.cpu.mem_write(branch.settings, struct.pack("<I", 0xA5A5F85A | language << 8))
                sprites = select_reward(branch, stem, cid, repeat, lang, index)
                check("reward selection", story.word(story.state + 0x4E8), 10 if repeat else cid)
                body = 520 if repeat else message
                branch.expect(0x7C6E if repeat else call, 0x882, 0xFFFF812C, body, 0xFFFFFFFF, 0, 1)
                text = check_dialogue(branch, language, caption=("system", 0x812C, body))
                if repeat:
                    if b"\\Ig00" not in text or b"\\Nd00" in text:
                        raise SystemExit("unexpected repeat reward")
                    play_caption(branch, lang, text, profile_bit=0, number=10,
                                 continuation=(0x7C71, 0x888, 0x1D36, (0,)))
                    repeat_bonus(branch, REWARD_STARTS[language])
                    continue
                with card_tables(story, lang, cid, index) as name:
                    play_caption(branch, lang, text, profile_bit=0, card=name, continuation=(call + 3, *following))
                sprites.dismiss()
                sprites.check_empty_slot()
