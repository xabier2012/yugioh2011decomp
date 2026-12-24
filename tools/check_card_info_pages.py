"""Check card switches, queued pictures and page controls through check_card_info.py."""

import struct
from itertools import product

from check_display_cells import ARGS, SCRATCH, Machine, expect
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0


class PanelUpdates(Machine):
    """Run the card switch, page renderer setup and script queue with controlled picture buffers."""

    FRAME = 0x02350000
    PICTURE = 0x02352000
    CID = 0x0D48  # Speed World 2

    def __init__(self, root):
        super().__init__(root, duel=False, hooks=[
            "Link_GetMode", "Font_SetLanguage", "CardInfo_DrawName", "CardInfo_DrawStats",
            "CardInfo_DrawPageIndicator", "Card_GetFrame", "Card_LoadFrame128", "Card_LoadPicture64",
            "Display_LoadGraphics", "Ntbg_GetPalette", "Heap_Alloc", "File_Free", "func_02034b80",
        ])
        self.panel = self.addr["sCardInfoPanel"]
        self.display = self.addr["sCardInfoDisplay"]
        self.indices = self.addr["sScriptState"] + 0x3474
        self.last = self.addr["sScriptState"] + 0x12B4 + 143 * 60
        self.cpu.mem_map(0x04001000, 0x1000)
        self.cpu.mem_map(0x06000000, 0x20000)
        self.cpu.mem_map(0x06200000, 0x20000)
        self.cpu.mem_write(self.addr["gSaveProfile"] + 0x2438, struct.pack("<I", 0xA5A5FD5A))
        self.link = 0

    def hook(self, cpu, pc, size, name):
        x, y, z, w = (cpu.reg_read(reg) for reg in ARGS)
        result = 0
        if name == "Link_GetMode":
            result = self.link
        elif name in ("CardInfo_DrawName", "CardInfo_DrawStats"):
            stored, = struct.unpack("<i", cpu.mem_read(self.panel + 4, 4))
            self.events.append((name, stored, x if name == "CardInfo_DrawStats" else None))
        elif name == "Display_LoadGraphics":
            self.events.append((name, struct.unpack("<10I", cpu.mem_read(x, 40))))
        elif name == "Heap_Alloc":
            self.events.append((name, x, y, z))
            result = SCRATCH
        elif name == "func_02034b80":
            self.events.append(("cue", x, y, z, w))
        else:
            self.events.append((name, x))
            result = {"Card_GetFrame": 7, "Card_LoadFrame128": self.FRAME,
                      "Card_LoadPicture64": self.PICTURE, "Ntbg_GetPalette": x + 0x200}.get(name, 0)
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def layers(self, sub):
        layer = 7 if sub else 2
        self.cpu.mem_write(self.display + 28, struct.pack("<II", layer, layer + 1))
        self.cpu.mem_write(self.addr["sCardInfoSprites"], struct.pack("<II", sub, 0))
        self.cpu.mem_write(0x0400100C if sub else 0x0400000C, struct.pack("<HH", 0x1240, 0x1398))
        return 0x06200000 if sub else 0x06000000

    def drain(self, cid, expected):
        # The frame goes straight to the display. The back or cropped picture waits for the queue.
        handle = self.PICTURE if cid else self.FRAME
        if cid:
            border = (self.FRAME, 0, 0, 0x1040, 512, 0x18, 0x1C000, 0x2020, 0, 0)
            target = (handle, 0, 0, 0, 512, 0x40000018, 0xC202, 0x12020, 0, 0x08080000)
            expected.extend([("Card_GetFrame", cid), ("Card_LoadFrame128", 7), ("Display_LoadGraphics", border),
                             ("Card_LoadPicture64", cid), ("Ntbg_GetPalette", self.PICTURE),
                             ("Ntbg_GetPalette", self.FRAME), ("File_Free", self.FRAME)])
        else:
            target = (handle, 0, 0, 0x1040, 512, 0x18, 0xC000, 0x2020, 0, 0)
            expected.append(("Card_LoadFrame128", 0xFFFFFFFF))
        expected.append(("Heap_Alloc", 40, 4, 0))
        expect("events before drain", self.events, expected)
        callback = self.addr["CardInfo_FreeQueuedFile"] | 1
        request = struct.pack("<I40s4I", 3, b"a", SCRATCH, callback, SCRATCH, handle)
        expect("last queue slot", self.cpu.mem_read(self.last, 60), request)
        expect("tail wrapped", self.cpu.mem_read(self.indices, 4), struct.pack("<HH", 0, 143))
        expect("queued target", self.cpu.mem_read(SCRATCH, 40), struct.pack("<10I", *target))
        expect("apply queued file", self.call("ScriptLoad_RunNext", 0), 1)
        expect("head wrapped", self.cpu.mem_read(self.indices, 4), bytes(4))
        expect("file handle cleared", self.cpu.mem_read(self.last + 56, 4), bytes(4))
        expect("empty queue", self.call("ScriptLoad_RunNext", 0), 0)
        expected.extend([("Display_LoadGraphics", target), ("File_Free", handle), ("File_Free", SCRATCH)])

    def update(self, sub, link, mode, old, incoming, enabled, refresh):
        cpu = self.cpu
        base = self.layers(sub)
        self.link = link
        self.events.clear()
        state = [enabled, old, 160, 240, 0, 7, 5, 1, 2, 0, -1, -1, 0, 1, mode, refresh]
        cpu.mem_write(self.panel, struct.pack("<16i", *state))
        cpu.mem_write(0x04001050, b"\x53\x12")
        rows = bytearray(b"\xCC" * 192)
        cpu.mem_write(base + 0x9000, bytes(rows))
        cpu.mem_write(base + 0x9800, b"\xAA" * 2048)
        cpu.mem_write(base + 0x19000, b"\xAA" * 64)
        cpu.mem_write(self.indices, struct.pack("<HH", 143, 143))
        cpu.mem_write(self.last, b"\xCC" * 60)
        cpu.mem_write(self.FRAME + 0x3E0, bytes(range(32)))
        cpu.mem_write(self.PICTURE + 0x3DC, b"\xDD" * 40)
        self.call("CardInfo_UpdateCard", incoming & 0xFFFFFFFF)

        expected = []
        cid = 0 if incoming == 1 else incoming
        redraw = enabled and incoming > 0 and (old != cid or refresh)
        queued = False
        if enabled:
            state[13] = int(incoming > 0)
        if enabled and incoming <= 0 and old != incoming:
            width = 58 if link else 62
            for y in range(3):
                rows[64 * y:64 * y + width] = bytes(width)
            state[1] = incoming
            expected.append(("CardInfo_DrawPageIndicator", 0))
        if redraw:
            stored = old if sub else cid
            expected.extend([("Font_SetLanguage", 5), ("CardInfo_DrawName", stored, None),
                             ("CardInfo_DrawStats", 0 if mode == 1 else stored, 0 if mode == 1 and not sub else cid)])
            if not sub or (0 if mode else old) != cid:
                state[6:8] = [1, 0]
            if mode:
                state[6] = 0
            state[1] = 0 if mode == 2 and not sub else cid
            state[15] = 0
            queued = sub and (0 if mode else old) != cid
        expect("updated panel", cpu.mem_read(self.panel, 64), struct.pack("<16i", *state))
        expect("reader", self.call("CardInfo_GetCardId"), (state[1] or 1) & 0xFFFFFFFF)
        expect("name rows", cpu.mem_read(base + 0x9000, 192), rows)
        expect("sub blend", cpu.mem_read(0x04001050, 2), bytes(2) if sub and redraw else b"\x53\x12")
        screen = b"\x40\0" * 1024 if queued else b"\xAA" * 2048
        expect("picture map", cpu.mem_read(base + 0x9800, 2048), screen)
        expect("empty tile", cpu.mem_read(base + 0x19000, 64), bytes(64) if queued else b"\xAA" * 64)
        palette = bytes(range(32)) if queued and cid else b"\xDD" * 32
        expect("frame palette", cpu.mem_read(self.PICTURE + 0x3DC, 40), b"\xDD" * 4 + palette + b"\xDD" * 4)
        if queued:
            self.drain(cid, expected)
        else:
            expect("unused slot", cpu.mem_read(self.last, 60), b"\xCC" * 60)
            expect("idle queue", cpu.mem_read(self.indices, 4), struct.pack("<HH", 143, 143))
        expect("card update calls", self.events, expected)
        return int(queued)

    def reset(self):
        cpu = self.cpu
        for cid in (-1, 0, 1, self.CID):
            state = [1, cid, *range(2, 16)]
            cpu.mem_write(self.panel, struct.pack("<16i", *state))
            cpu.mem_write(0x04001000, struct.pack("<I", 0x001B9F05))
            cpu.mem_write(0x0400100C, struct.pack("<HH", 0xFFFE, 0xFFBD))
            self.call("CardInfo_SetNameWidth", 264)
            self.call("CardInfo_SetNamePalette", 13)
            state[2], state[5] = 264, 13
            expect("name layout", cpu.mem_read(self.panel, 64), struct.pack("<16i", *state))
            self.call("CardInfo_ResetCard")
            state[1] = 0
            expect("reset ID only", cpu.mem_read(self.panel, 64), struct.pack("<16i", *state))
            controls = (0x1240, 0x1398) if cid else (0xFFFE, 0xFFBD)
            expect("reset mode", cpu.mem_read(0x04001000, 4), struct.pack("<I", 0x001B9F00 if cid else 0x001B9F05))
            expect("reset priorities", cpu.mem_read(0x0400100C, 4), struct.pack("<HH", *controls))

    def pages(self):
        cpu = self.cpu
        saved = self.addr["sCardInfoDescription"] + 0x38
        live = self.addr["gTextState"]
        cursor = self.display + 0x24
        original = (1, 11, 6)
        for enabled, card, prompt, busy, page in product((0, 1), (0, 1), (0, 1), (0, 1), (0, 2)):
            state = [enabled, self.CID, 160, 240, 0, 7, busy, prompt, page, 0, -1, -1, 0, card, 0, 0]
            available = enabled and card and prompt
            ready = available and not busy
            for new in (original, (0, 11, 6), (1, 12, 6), (1, 11, 7)):
                cpu.mem_write(self.panel, struct.pack("<16i", *state))
                cpu.mem_write(cursor, struct.pack("<3i", *original))
                cpu.mem_write(saved, b"\xAA" * 8)
                cpu.mem_write(live, b"\xBB" * 8)
                self.call("CardInfo_ResetPageForCursor", *new)
                changed = new != original
                result = state.copy()
                if ready and page and changed:
                    result[1], result[8] = -1, 0
                expect("page invalidation", cpu.mem_read(self.panel, 64), struct.pack("<16i", *result))
                expect("previous cursor", cpu.mem_read(cursor, 12), struct.pack("<3i", *original))
                self.call("CardInfo_SetCursor", *new)
                expect("cursor", cpu.mem_read(cursor, 12), struct.pack("<3i", *new))
                for addr, fill in ((saved, b"\xAA"), (live, b"\xBB")):
                    expect("text restart", cpu.mem_read(addr, 8), (bytes(4) if changed else fill * 4) + fill * 4)

            for sub, wrap in product((0, 1), repeat=2):
                start = self.layers(sub) + 0x28A0 + (0 if sub else 0x18000)
                size = 0x2140 if sub else 0x2D20
                self.events.clear()
                result = state.copy()
                result[9] = wrap
                cpu.mem_write(self.panel, struct.pack("<16i", *result))
                cpu.mem_write(start - 4, b"\xCC" * (size + 8))
                expect("page prompt", self.call("CardInfo_HasPagePrompt"), available)
                self.call("CardInfo_AdvancePage")
                if ready:
                    result[6:9] = [1, 1, 0 if wrap else page + 1]
                expect("page", self.call("CardInfo_GetPage"), result[8])
                expect("page state", cpu.mem_read(self.panel, 64), struct.pack("<16i", *result))
                cleared = bytes(size) if ready else b"\xCC" * size
                expect("page tiles", cpu.mem_read(start - 4, size + 8), b"\xCC" * 4 + cleared + b"\xCC" * 4)
                expect("page cue", self.events, [("cue", 99, 0xFFFFFFFF, 0, 1)] if ready else [])

    def overlay(self, root):
        # The overlay 8 caller takes an optional mode change, then checks bit 11 for a page turn.
        cpu = self.cpu
        cpu.mem_write(self.addr["func_ov008_0214c840"], (root / "build/arm9_ov008.bin").read_bytes())
        self.layers(False)
        params = SCRATCH + 0x80
        for active, first, second, change, key in product((0, 1), repeat=5):
            self.events.clear()
            state = [1, self.CID, 160, 240, 255, 7, 0, 1, 2, 0, -1, -1, 0, 1, 0, 0]
            cpu.mem_write(self.panel, struct.pack("<16i", *state))
            cpu.mem_write(params, struct.pack("<5I", self.CID, active, first, second, change))
            cpu.mem_write(self.addr["gDuelSetup"] + 0x54, struct.pack("<H", 0x400 | key << 11))
            cpu.mem_write(self.display + 0x18, struct.pack("<I", 42))
            expect("overlay return", self.call("func_ov008_0216be2c", params, thumb=False), 0)
            if active:
                state[4] = 0
                if change:
                    mode = 1 if first else 2 if second else 0
                    state[14] = mode
                    state[1] = 0 if mode == 2 else self.CID
                    state[6:8] = [int(mode == 0), 0]
                elif key:
                    state[6:9] = [1, 1, 3]
            expect("mode request", cpu.mem_read(params + 16, 4), struct.pack("<I", change and not active))
            expect("display tick", cpu.mem_read(self.display + 0x18, 4), struct.pack("<I", 42 + active))
            expect("overlay panel", cpu.mem_read(self.panel, 64), struct.pack("<16i", *state))
            cues = [e for e in self.events if e[0] == "cue"]
            expect("overlay cue", len(cues), int(active and key and not change))


def check_panel_updates(root):
    panel = PanelUpdates(root)
    queued = count = 0
    for sub in (False, True):
        for args in product((0, 2) if not sub else (0,), range(3), (0, panel.CID), (-1, 0, 1, panel.CID),
                            (0, 1), (0, 1)):
            queued += panel.update(sub, *args)
            count += 1
    panel.reset()
    panel.pages()
    panel.overlay(root)
    expect("switch cases", count, 288)
    expect("queued pictures", queued, 10)
    return count, queued
