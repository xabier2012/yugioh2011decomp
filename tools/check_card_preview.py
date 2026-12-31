"""Trace overlay 3 hand card requests through both the script queue and OBJ transfers."""

import argparse
import struct
from itertools import product
from pathlib import Path

import card_picture64
import card_prop
import lz
import pac
from check_card_pictures import ASSET, BANK_F, CACHE, PALETTE, CardPictures
from check_display_cells import ARGS, STACK, VRAM, expect
from check_duel_hand import BG, CursorChecks, HandChecks
from check_effect_display import picture_tiles
from check_hand_selection import HandSelection
from check_lesson_phase import PhaseButtons
from check_response_window import ResponseWindow
from check_shift import check
from check_summon_controls import DuelClock, SummonProbe
from check_turn_display import mix_palette
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_SP,
)

SELECT = "func_ov003_0214fd00"
REQUEST = "func_ov003_0214fb9c"
CALLBACK = "func_ov003_02146718"
UPDATE = "func_ov003_02163274"
ART = VRAM + 0x1F000
FRAME = VRAM + 0x1A800
PICTURES = 0x02320000
COLORS = 0x02340000
CURSOR = COLORS + 0x1000
QUEUE_SIZE = 0x90
ENTRY_SIZE = 0x3C
WINDOW = "DuelHand_Refresh"
VISIBLE = "DuelHand_IsVisible"
FIND = "DuelHand_GetCard"
# CID, record in CARD_Prop and CARD_5bg64x64, frame ID and member stem.
CARDS = (
    (0x1DA5, 0xAB0, 1, "kouka"),
    (0xD48, 1, 7, "mahou"),
    (0xDC0, 0x50, 8, "wana"),
    (0xED9, 0x9E, 0, "nomal"),
    (0xF08, 0xA5, 3, "yugo"),
    (0xF3C, 0xAD, 9, "token"),
    (0x110E, 0x1AD, 2, "gisiki"),
    (0x1CCB, 0x9F5, 10, "sync"),
    (0x1DA5, 0xAB0, 1, "kouka"),
)
HOOKS = (
    "RomFile_Lookup", "OS_GetLockID", "CARD_LockRom", "CARDi_ReadRom",
    "CARD_UnlockRom", "OS_ReleaseLockID", REQUEST, CALLBACK,
)


class Preview(CardPictures):
    def __init__(self, root, bin2, files, pictures):
        super().__init__(root, bin2, files, pictures, extra_hooks=HOOKS)
        self.artwork = pictures[card_picture64.DATA]
        self.cpu.mem_map(VRAM + 0x10000, 0x10000)
        self.queue = self.addr["sScriptState"] + 0x12B4
        self.indices = self.queue + QUEUE_SIZE * ENTRY_SIZE
        self.field = self.addr["data_ov003_022963f8"]
        self.selection = self.addr["data_ov003_02296bf8"] + 0xB8
        self.state = self.addr["data_ov003_022943f8"]
        self.next_picture = PICTURES
        self.pending = None
        self.store(self.addr["data_ov003_022943e0"], COLORS)
        self.store(self.addr["data_ov003_022943e4"], COLORS + 0x200)
        self.store(self.addr["data_ov003_022943f0"], COLORS + 0x800)
        # 0x0214EE68 initializes the two independent cache words after back setup.
        self.cpu.mem_write(self.cache + CACHE.size, b"\xff" * 8)
        self.store(self.state + 0x158, 1)
        # Reuse the live wrapper verified by check_duel_loader.py.
        self.store(self.addr["data_ov003_02294558"], self.addr[CALLBACK])
        # Observe r0 between ScriptLoad_Queue and the unconditional CID store.
        site = self.addr[REQUEST] + 0x150
        self.cpu.hook_add(UC_HOOK_CODE, self.hook, "queued", begin=site, end=site)

    def store(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value))

    def hook(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        result = 0
        if name == REQUEST:
            self.events.append(("request", a, b, c))
            return
        if name in (CALLBACK, "queued"):
            self.events.append(("callback" if name == CALLBACK else "queued", a))
            return
        if name == "RomFile_Lookup":
            path = bytes(cpu.mem_read(a, 32)).split(b"\0", 1)[0]
            expect("artwork member", path, b"card/CARD_5bg64x64.bin")
            cpu.mem_write(b, struct.pack("<II", 0, len(self.artwork)))
            result = 1
        elif name == "Heap_Alloc" and a in (card_picture64.SIZE, 0x28):
            result = self.next_picture
            if result >= COLORS:
                raise SystemExit("preview allocation exceeds test space")
            if a == 0x28:
                result += 0xC00
                self.next_picture += 0x1000
            self.events.append(("alloc", a, b, c))
        elif name == "OS_GetLockID":
            result = 7
        elif name in ("CARD_LockRom", "CARD_UnlockRom", "OS_ReleaseLockID"):
            self.events.append((name, a))
        elif name == "CARDi_ReadRom":
            self.events.append(("read", a, b, c, d))
            cpu.mem_write(c, self.artwork[b:b + d])
        else:
            return super().hook(cpu, pc, size, name)
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def visible_side(self):
        state = self.addr["gGameState"]
        player = self.addr["data_ov003_02299114"] + 4
        for viewer in (0, 1):
            self.store(player, viewer)
            for block, mode, first, second, disabled in (
                (0, 0, 1, 1, True), (1, 0, 1, 1, True), (0, 1, 1, 1, False),
                (1, 1, 1, 1, True), (1, 1, 0, 1, False), (1, 1, 1, 0, False),
            ):
                self.cpu.mem_write(state + 0x12AA, struct.pack("<H", block))
                self.store(state + 0xBC8, mode)
                self.cpu.mem_write(state + 0xF68, struct.pack("<II", first, second))
                for side in (0, 1):
                    check("viewer's hand", self.arm("func_ov003_0214284c", side), int(side == viewer and not disabled))
        for site in (player, state + 0xBC8, state + 0xF68, state + 0xF6C):
            self.store(site, 0)
        self.cpu.mem_write(state + 0x12AA, bytes(2))

    def window(self, side):
        hand = self.field + 0x610 + side * 0x144
        self.store(hand + 0x118, side)
        self.store(hand + 0x11C, len(CARDS))
        for i, (cid, *_) in enumerate(CARDS):
            source = self.addr["gDuelState"] + side * 0xB3C + 0x124 + i * 4
            self.store(source, cid | side << 14 | i << 23)
            self.store(self.addr["data_ov003_0229c33c"] + (2 * i + side) * 8, cid)
        check("empty setup hook", self.arm("func_ov003_021514f4", hand), hand)
        # Mode 10 clamps to six cards at the right edge. The window
        # predicate still tests seven positions, including the inactive one.
        for mode, requested, start, clear in ((0, 0, 0, 1), (10, 8, 3, 0), (0, 8, 2, 0)):
            self.store(self.addr["gGameState"] + 0xB80, mode)
            self.cpu.mem_write(hand + 0x134, struct.pack("<4I", 0x55, 1, 2, 3))
            self.arm(WINDOW, hand, requested, clear)
            check("window start", self.read32(hand + 0x120), start)
            masks = (0, 0, 0, 0) if clear else (0x55, 1, 2, 3)
            expect("visibility masks", struct.unpack("<4I", self.cpu.mem_read(hand + 0x134, 16)), masks)
            for i in range(len(CARDS) + 1):
                check("window predicate", self.arm(VISIBLE, hand, i), int(start <= i < start + 7))
            for j in range(7):
                entry = hand + j * 40
                i = start + j
                check("active hand record", self.cpu.mem_read(entry, 1)[0], int(i < len(CARDS)))
                if i < len(CARDS):
                    show = side == 0 or bool(masks[0] & (1 << i))
                    location = 0x16 | side | i << 6 | show << 14
                    expect("hand record", struct.unpack("<HI", self.cpu.mem_read(entry + 10, 6)),
                           (location, CARDS[i][0]))
        for i, start in ((0, 0), (6, 0), (7, 1), (8, 2), (1, 1), (0, 0)):
            check("selected record", self.arm(FIND, hand, i), hand + (i - start) * 40)
            check("window after selection", self.read32(hand + 0x120), start)
        self.verify([], [])
        return hand

    def read32(self, site):
        return int.from_bytes(self.cpu.mem_read(site, 4), "little")

    def selection_checks(self, hand, other):
        # Actual neighboring positions have a different result from an
        # unrelated record. Neither should request an image.
        self.cpu.mem_write(self.selection, struct.pack("<H", 0x4056))
        for entry, result in ((0, 0), (hand, 2), (hand + 80, 0), (other + 40, 0)):
            check("unselected hand record", self.arm(SELECT, entry), result)
        self.cpu.mem_write(self.selection, struct.pack("<H", 0x4057))
        check("hidden hand record", self.arm(SELECT, other + 40), 0)
        self.cpu.mem_write(self.selection, struct.pack("<H", 0x4016))
        for site, value in (
            (self.addr["data_ov003_02296ca8"], 1), (self.field + 0x89C, 1),
            (self.state + 0x158, 0), (self.addr["data_ov003_02296df8"] + 0x9C, 1),
            (self.addr["data_ov003_022972d4"] + 0x54, 0xFFFFFFFF), (hand, 0),
        ):
            previous = self.read32(site)
            self.store(site, value)
            check("blocked preview", self.arm(SELECT, hand), 0)
            self.store(site, previous)
        self.verify([], [])

    def queue_bytes(self):
        return bytes(self.cpu.mem_read(self.queue, QUEUE_SIZE * ENTRY_SIZE + 4))

    def request(self, hand, index, *, card=None, hit=False, reject=False):
        cpu = self.cpu
        entry = self.arm(FIND, hand, index)
        cid, record, frame, stem = CARDS[index] if card is None else card
        side = self.read32(hand + 0x118)
        cpu.mem_write(self.selection, struct.pack("<H", 0x4016 | side | index << 6))
        ptr = self.next_picture
        before = self.queue_bytes()
        tail = struct.unpack_from("<H", before, len(before) - 4)[0]
        cpu.mem_write(self.flags + record, b"\xA1")
        check("preview selection", self.arm(SELECT, entry), 1)
        expect("cached CID and neighbor", struct.unpack("<II", cpu.mem_read(self.cache + CACHE.size, 8)),
               (cid, 0xFFFFFFFF))
        events = [("request", self.cache, frame, cid)]
        check("preview flag", cpu.mem_read(self.flags + record, 1)[0], 0xA1 if hit else 0xA3)
        if hit:
            self.verify(events, [])
            expect("cache hit left queue intact", self.queue_bytes() == before, True)
            return

        path = f"/Duel2D/card_frame48_{stem}.LZ5bg"
        raw = lz.decompress(self.files[path.lower()])
        check("frame length", len(raw), 0xA40)
        size = card_picture64.SIZE
        offset = record * size
        picture = self.artwork[offset:offset + size]
        palette = picture[0x1C:0x1FC] + raw[0x1FC:0x21C]
        expect("combined colors", cpu.mem_read(COLORS, 512), palette)
        target = ptr + 0xC00
        expect("picture palette", cpu.mem_read(ptr + 0x1C, 512), palette)
        events += [
            ("file", path, 4, 0), ("DC_FlushRange", ASSET + 0x240, 0x800),
            ("GX_LoadOBJ", ASSET + 0x240, 0x1A800, 0x800),
            ("alloc", size, 4, 0), ("CARD_LockRom", 7), ("read", 2, offset, ptr, size),
            ("CARD_UnlockRom", 7), ("OS_ReleaseLockID", 7), ("DC_StoreRange", ptr, size),
            ("free", ASSET), ("alloc", 0x28, 4, 0),
        ]
        # The frame is already in OBJ memory. The picture becomes a type 3
        # request with a single 'a' as its replacement key.
        expect("load target", struct.unpack("<10I", cpu.mem_read(target, 40)),
               (ptr, 0, 0xFFFFFFFF, 0x1F000, 0x1800, 0x14, 0, 0x12020, 0, 0))
        expected = bytearray(before)
        if not reject:
            if self.pending is None:
                slot = tail
                tail = (tail + 1) % QUEUE_SIZE
            else:
                slot, old, _, _ = self.pending
                events.extend(release(old))
            struct.pack_into("<I40s4I", expected, slot * ENTRY_SIZE, 3, b"a",
                             target, self.addr[CALLBACK], target, ptr)
            struct.pack_into("<H", expected, len(expected) - 4, tail)
            self.pending = slot, ptr, palette, picture
        events.append(("queued", int(not reject)))
        self.verify(events, [(FRAME, raw[0x240:])])
        if self.queue_bytes() != expected:
            raise SystemExit("hand picture queue insertion or replacement")

    def apply(self):
        slot, ptr, palette, picture = self.pending
        before = self.queue_bytes()
        check("load-only picture", self.call("ScriptLoad_RunNext", 1), 1)
        expect("load only left queue intact", self.queue_bytes() == before, True)
        self.verify([], [])
        check("apply picture", self.call("ScriptLoad_RunNext", 2), 1)
        expected = bytearray(before)
        struct.pack_into("<I", expected, slot * ENTRY_SIZE + 0x38, 0)
        struct.pack_into("<H", expected, len(expected) - 2, (slot + 1) % QUEUE_SIZE)
        if self.queue_bytes() != expected:
            raise SystemExit("hand picture queue after apply")
        tiles = picture_tiles(picture)
        self.verify([
            ("DC_FlushRange", ptr + 0x1C, 512), ("GX_LoadOBJExtPltt", ptr + 0x1C, 0x1800, 512),
            *release(ptr),
        ], [(ART, tiles), (BANK_F + 0x1800, palette)])
        self.pending = None
        check("empty script queue", self.call("ScriptLoad_RunNext", 2), 0)
        self.verify([], [])

    def all_cards(self, bin2):
        """Refill a one-card hand and consume each preview before reusing its buffers."""
        hand = self.field + 0x610
        self.store(hand + 0x11C, 1)
        cids = card_prop.cids_by_index(bin2["card_intid.bin"])
        frames = {frame: stem for _, _, frame, stem in CARDS}
        # Card types from CARD_Prop, including both tuners and the three synchro types.
        by_type = (0, 1, 3, 3, 2, 2, 1, 1, 1, 1, 9, None, None, 7, 8, 0, 1, 10, 10, 10)
        for record, cid in enumerate(cids[1:], 1):
            props = struct.unpack_from("<Q", bin2["card_prop.bin"], record * 8)[0]
            check("property CID", props & 0x3FFF, cid)
            kind = (props >> 33) & 31
            if kind >= len(by_type) or by_type[kind] is None:
                raise SystemExit(f"unexpected BYYP type {kind} for CID {cid:#x}")
            frame = by_type[kind]
            self.store(self.addr["gDuelState"] + 0x124, cid)
            self.store(self.addr["data_ov003_0229c33c"], cid)
            self.arm(WINDOW, hand, 0, 1)
            # Apply frees both allocations on each iteration. Poison the
            # old record before the next read so a short copy cannot pass.
            self.next_picture = PICTURES
            self.cpu.mem_write(PICTURES, b"\xDA" * 0x1000)
            try:
                self.request(hand, 0, card=(cid, record, frame, frames[frame]))
                self.apply()
            except SystemExit as error:
                raise SystemExit(f"CID {cid:#x}, record {record}: {error}") from error
        return len(cids) - 1

    def queue_checks(self, hand, other):
        # Wrap both cursors. Replace the first pending picture before
        # applying it, then use an ordinary (already consumed) cache hit.
        self.cpu.mem_write(self.indices, struct.pack("<HH", QUEUE_SIZE - 1, QUEUE_SIZE - 1))
        self.request(hand, 0)
        self.request(hand, 0, hit=True)
        self.request(hand, 1)
        self.apply()
        self.request(hand, 1, hit=True)
        for i in range(2, 8):
            self.request(hand, i)
            self.apply()
        self.request(other, 0)
        self.apply()

        self.fades(hand, large=False)
        self.fades(other, large=True)

        # With 143 unrelated entries, insertion fails. The caller still
        # updates the CID and neither temporary allocation is released here.
        self.cpu.mem_write(self.indices, bytes(4))
        for i in range(QUEUE_SIZE - 1):
            # Type 0 entries use distinct texture offsets. They are never applied.
            request = struct.pack("<I32sI20x", 0, b"/card16/1234", 32 * i)
            self.cpu.mem_write(CURSOR, request)
            check("fill script queue", self.call("ScriptLoad_Queue", CURSOR), 1)
        check("full script queue", self.read32(self.indices), QUEUE_SIZE - 1)
        self.request(hand, 1, reject=True)
        self.request(hand, 1, hit=True)

    def fades(self, hand, large):
        # Enter the timed part of the effect update after its sound/animation
        # branch. Supply the live registers from the prologue at 0x02163274.
        cpu = self.cpu
        display = self.addr["data_ov003_022956c4"]
        source = COLORS if large else PALETTE
        work = COLORS + (0x800 if large else 0x200)
        offset = 0x1C00 if large else 0x1E00
        slot = self.addr["gDisplayTransfers"] + 3 * 0x24
        original = bytes(cpu.mem_read(source, 512))
        white = original[:2] + b"\xFF\x7F" * 255
        cpu.mem_write(work, b"\xDE\xAD" * 256)
        cpu.mem_write(self.selection, struct.pack("<H", 0x4016 | self.read32(hand + 0x118)))
        self.store(hand + 0x14, 0)
        cpu.mem_write(display + 0xCB0, struct.pack("<6I", 10, 15, 20, 25, large, 0))
        for tick in range(9, 27):
            self.store(display + 0xCF0, tick)
            for reg, value in (
                (UC_ARM_REG_R5, display), (UC_ARM_REG_R6, self.selection - 0xB8),
                (UC_ARM_REG_R7, 0), (UC_ARM_REG_R8, 1), (UC_ARM_REG_SP, STACK),
            ):
                cpu.reg_write(reg, value)
            end = self.addr[UPDATE] + 0x274
            cpu.emu_start(self.addr[UPDATE] + 0x158, end, count=200000)
            check("fade block", cpu.reg_read(UC_ARM_REG_PC), end)
            check("fade stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
            check("hand marker", self.read32(hand + 0x14), int(10 <= tick < 25))
            check("fade start", self.read32(display + 0xCB0), 10 if tick < 15 else 0xFFFFFFFF)
            check("restore start", self.read32(display + 0xCB8), 20 if tick < 25 else 0xFFFFFFFF)
            self.verify([], [])
            if not (10 <= tick <= 15 or 20 <= tick <= 25):
                check("no palette scheduled", self.read32(slot + 4), 0)
                continue
            start, finish = (original, white) if tick < 20 else (white, original)
            step = tick - (10 if tick < 20 else 20)
            colors = b"\xDE\xAD" + mix_palette(start, finish, step, duration=5)[2:]
            if cpu.mem_read(work, 512) != colors:
                raise SystemExit(f"palette {offset:#x} mismatch at tick {tick}")
            expect("fade input", cpu.mem_read(source, 512), original)
            expect("palette queue", struct.unpack("<9I", cpu.mem_read(slot, 36)),
                   (3, work, 0, 0, offset, 512, 0, 0, 0))
            cpu.mem_write(CURSOR, bytes(8))
            check("apply fade", self.call("Display_RunNextTransfer", CURSOR, CURSOR + 4), 1)
            check("released transfer", self.read32(slot + 4), 0)
            self.verify([("GX_LoadOBJExtPltt", work, offset, 512)], [(BANK_F + offset, colors)])
            check("no second palette", self.call("Display_RunNextTransfer", CURSOR, CURSOR + 4), 0)


class PaymentPreview(Preview):
    """Keep the live dialogue loaders while sharing the hand and card fixtures."""

    def __init__(self, root, bin2, files, pictures):
        super().__init__(root, bin2, files, pictures)
        self.members["bin2/CARD_Genre.bin"] = bin2["card_genre.bin"]
        self.records = {cid: i for i, cid in enumerate(card_prop.cids_by_index(bin2["card_intid.bin"]))}
        self.cpu.mem_map(0x01FF8000, 0x8000)
        self.cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
        self.cpu.mem_map(BG + 0x10000, 0x30000)
        buttons = PhaseButtons(self.cpu, self.addr, self.read32, self.store, self.call_entry)
        self.dialogue = ResponseWindow(buttons, bin2, files, [])
        self.animation = None

    def hook(self, cpu, pc, size, name):
        if self.animation is not None and name in ("File_Load", "Heap_Alloc", "Heap_Free"):
            result = self.animation.transfer(name, *(cpu.reg_read(reg) for reg in ARGS[:3]))
            cpu.reg_write(UC_ARM_REG_R0, result)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
            return
        if self.dialogue.active:
            if name == "File_ReadPart":
                return self.dialogue.read(*(cpu.reg_read(reg) for reg in ARGS))
            if name in ("File_Load", "Heap_Alloc", "DC_FlushRange", "DC_StoreRange"):
                return  # The response window checks these calls and supplies the buffers.
            if name == "Heap_Free":
                self.dialogue.events.append(("buffer", cpu.reg_read(UC_ARM_REG_R0)))
                cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))
                return
        return super().hook(cpu, pc, size, name)


def duel_fonts(archives):
    return {
        group.lower() + "/" + name: data
        for group in ("font", "LCFont")
        for name, data in pac.parse_pac(archives[f"Data_arc_pac/{group}.pac"])
        if name.endswith(".bin")
    }


def release(ptr):
    return [("free", ptr), ("callback", ptr + 0xC00), ("free", ptr + 0xC00)]


def check_summon_clock(root, bin2, files, pictures):
    for viewer in (0, 1):
        for clock, slot in ((DuelClock(144000, 0), None), (DuelClock(43, 1), 3)):
            probe = SummonProbe(clock=clock)
            record = None
            for _ in range(2):
                hand = HandSelection(PaymentPreview(root, bin2, files, pictures))
                record = hand.cannon(viewer, 3, 2, 1, 0, slot, playback=record, probe=probe)


def check_hand_markers(root, bin2, files, pictures, column, repeat=2, marker_min=8):
    HandChecks(Preview(root, bin2, files, pictures), column, marker_min).run(CARDS, 0xF3C)
    hand_cards = [card for card in CARDS if card[0] != 0xF3C] * 2
    for viewer in (0, 1):
        CursorChecks(Preview(root, bin2, files, pictures), column, marker_min).run(hand_cards[:10], viewer, repeat)


def check_hand_requests(root, bin2, files, pictures, keep_revealed=False):
    for viewer in (0, 1):
        HandSelection(Preview(root, bin2, files, pictures)).hand_requests(viewer, keep_revealed)
        for own, duplicate in product((False, True), repeat=2):
            hand = HandSelection(Preview(root, bin2, files, pictures))
            hand.mirror(viewer, own, duplicate=duplicate)
        hand = HandSelection(Preview(root, bin2, files, pictures))
        hand.mirror(viewer, False, duplicate=True, already_open=True, keep_revealed=keep_revealed)


def check_card_preview(root, bin2, files, pictures):
    check_summon_clock(root, bin2, files, pictures)
    check_hand_markers(root, bin2, files, pictures, 3)
    for viewer in (0, 1):
        HandSelection(Preview(root, bin2, files, pictures)).costs(viewer)
        # Keep the language fixed across successive prompts in one summon.
        cases = (
            (1, 1, 0, 0, None), (2, 1, 0, 1, 0), (2, 2, 1, 0, 1), (3, 2, 2, 1, 2),
            (3, 3, 3, 0, 3), (3, 1, 4, 0, 4), (3, 2, 5, 0, 0), (3, 3, 6, 1, 4),
            (3, 2, 1, 1, None), (3, 1, 4, 0, None),
        )
        # Cover the three independent switches on both sides. Also check automatic
        # placement with the original panel and option, with and without a timer.
        combinations = (SummonProbe(*bits) for bits in product((False, True), repeat=3))
        probes = (SummonProbe(), *combinations, SummonProbe(timer=True))
        for (available, paid, language, position, slot), probe in zip(cases, probes, strict=True):
            hand = HandSelection(PaymentPreview(root, bin2, files, pictures))
            record = hand.cannon(viewer, available, paid, language, position, slot, probe=probe)
            if slot is not None:
                keys = HandSelection(PaymentPreview(root, bin2, files, pictures))
                key_record = keys.cannon(viewer, available, paid, language, position, slot, buttons=True, probe=probe)
                expect("keys and touch produce the same record", key_record, record)
            replay = HandSelection(PaymentPreview(root, bin2, files, pictures))
            replay.cannon(viewer, available, paid, language, position, slot, playback=record, probe=probe)
    check_hand_requests(root, bin2, files, pictures)
    machine = Preview(root, bin2, files, pictures)
    machine.backs()
    machine.visible_side()
    hand = machine.window(0)
    other = machine.window(1)
    machine.selection_checks(hand, other)
    machine.queue_checks(hand, other)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="base build first, then other BYYP links")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--marker-column", type=int, choices=(2, 3),
                      help="only check hand edits and cursor input with arrows inset by this many tiles")
    mode.add_argument("--hand-visibility", choices=("bell", "jurassic"),
                      help="only check which active card reveals both hands, then close and shuffle")
    mode.add_argument("--hand-requests", choices=("stock", "keep-revealed"),
                      help="only check hand selection requests and Fengsheng Mirror")
    mode.add_argument("--all-cards", action="store_true", help="also load every mapped CID in a single-card hand")
    parser.add_argument("--hand-repeat", type=int, help="expected updates between held moves with --marker-column")
    parser.add_argument("--marker-min", type=int, choices=(6, 8), help="expected hand arrow threshold")
    args = parser.parse_args()
    if args.marker_min is not None and args.marker_column is None:
        parser.error("--marker-min requires --marker-column")
    if args.hand_repeat is not None and (args.marker_column is None or args.hand_repeat < 2):
        parser.error("--hand-repeat requires --marker-column and an interval of at least two")
    archives = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    bin2 = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))
    files = {"/duel2d/" + name: data for name, data in pac.parse_pac(archives["Data_arc_pac/duel2d.pac"])}
    files.update({
        "/duel2d/effect2d/" + name: data
        for name, data in pac.parse_pac(archives["Data_arc_pac/duel2d/effect2d.pac"])
        if name.startswith("effect017.")
    })
    files.update(duel_fonts(archives))
    pictures = dict(pac.parse_pac(archives["Data_arc_pac/card.pac"]))
    for root in args.links:
        if args.hand_visibility:
            for active in (0, 1):
                hand = HandSelection(Preview(root, bin2, files, pictures))
                hand.visibility(active, args.hand_visibility == "jurassic")
            print(f"{root} hand visibility OK: {args.hand_visibility}, marks, continuous effects and both shuffles")
            continue
        if args.hand_requests:
            check_hand_requests(root, bin2, files, pictures, args.hand_requests == "keep-revealed")
            print(f"{root} hand requests OK: {args.hand_requests}, both viewers, duplicate Spirits and retries")
            continue
        if args.marker_column is not None:
            repeat = args.hand_repeat or 2
            minimum = args.marker_min or 8
            check_hand_markers(root, bin2, files, pictures, args.marker_column, repeat, minimum)
            print(f"{root} hand arrows OK: inset {args.marker_column}, repeat {repeat}, minimum {minimum}, both viewers")
            continue
        check_card_preview(root, bin2, files, pictures)
        print(f"{root} hand previews OK: transfers, markers, both cursors, release, playback, hand costs, Machina Cannon prompts, position, field notices, cursor, touch and button placement, summon waits, combined field and effect OAM, timer queries and BG0 controls, touch and SELECT toggles, 8 live countdowns, ATK, Fengsheng Mirror, 8 frames, queue wrap, replacement, rejection and 24 palette transfers")
        if args.all_cards:
            count = Preview(root, bin2, files, pictures).all_cards(bin2)
            print(f"{root} all {count} hand pictures OK")
