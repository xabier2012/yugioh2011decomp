"""Replay card panel setup, link graphics, animation requests and BG controls."""

import argparse
import struct
from pathlib import Path

import lz
import pac
from check_card_fragments import check_fragments
from check_card_info_draw import MonsterPanel, check_draw
from check_card_info_icons import PanelIcons, check_panel_icons
from check_card_info_pages import check_panel_updates
from check_card_info_stats import check_panel_stats, check_stat_order
from check_card_info_text import check_panel_text
from check_display_cells import ARGS, FILES, SCRATCH, Machine, expect
from check_pac_io import lookup, start_cache
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

MANAGER = 0x02350400
ICON = "/Trunk/ActivateIcon"
RARE = "/Trunk/card_rare"
SUFFIXES = ("ncer", "nanr", "ncbr", "nclr")


def bank_arrays(addr):
    sprites = addr["sCardInfoSprites"]
    return sprites + 0x28, sprites + 0x1C  # cell files, animation files


def assets(root, paths, files):
    replay, archives, _ = start_cache(root, files, ["trunk", "duel2d"])
    base, archive = archives.archives["data_arc_pac/duel2d.pac"]
    for path in sorted(paths):
        member = archives.members["duel2d"][path.split("/")[-1].lower()]
        lookup(replay, path, (base + archive.index(member), len(member)))
    members = archives.members["trunk"]
    # Preserve the missing bitmap. The tiled image has a different extension.
    lookup(replay, RARE + ".LZncbr", None)
    base, archive = archives.archives["data_arc_pac/trunk.pac"]
    tiles = members["card_rare.lzncgr"]
    lookup(replay, RARE + ".LZncgr", (base + archive.index(tiles), len(tiles)))
    return {name: lz.decompress(data) for name, data in members.items()
            if name.startswith(("activateicon.", "card_rare."))}


class MissingBitmap(Exception):
    """Stop at the unresolved request instead of inventing a replacement."""


class PanelSetup(Machine):
    """Run panel changes with mapped BG memory and capture requests before upload."""

    def __init__(self, root):
        super().__init__(root, duel=False, hooks=[
            "Link_GetMode", "File_Load", "File_Free", "Display_LoadGraphics", "GX_LoadBGPltt", "GXS_LoadBGPltt",
        ])
        self.cpu.mem_map(0x04001000, 0x1000)
        self.cpu.mem_map(0x06000000, 0x20000)
        self.cpu.mem_map(0x06200000, 0x20000)
        self.mode = 0
        self.paths = set()

    def hook(self, cpu, pc, size, name):
        x, y, z = (cpu.reg_read(reg) for reg in ARGS[:3])
        result = 0
        if name == "Link_GetMode":
            result = self.mode
        elif name == "File_Load":
            path = bytes(cpu.mem_read(x, 32)).split(b"\0", 1)[0].decode("ascii")
            self.paths.add(path)
            self.events.append((name, path, y, z))
            result = SCRATCH
        elif name == "File_Free":
            self.events.append((name, x))
        elif name == "Display_LoadGraphics":
            self.events.append((name, bytes(cpu.mem_read(x, 40))))
        else:
            self.events.append((name, x, y, z))
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    @staticmethod
    def upload(path, layer, offset, palette):
        # Display_InitLoadTarget defaults to a 32x32 map. BG loads suppress the map.
        target = struct.pack("<IIiIhHHHIIII", SCRATCH, 0, 0 if layer == 9 else -1, offset, palette, 0,
                             layer, 0, 0, 0x2020, 0, 0)
        return [("File_Load", f"/Duel2D/{path}.LZ5bg", 4, 0),
                ("Display_LoadGraphics", target), ("File_Free", SCRATCH)]

    def initialize(self, layer, mode, enabled, reg):
        panel = self.addr["sCardInfoPanel"]
        display = panel + 0x80
        description = self.addr["sCardInfoDescription"]
        sprites = self.addr["sCardInfoSprites"]
        slots = self.addr["sCardInfoAnimations"]
        files = bank_arrays(self.addr)
        cpu = self.cpu
        self.mode = mode
        self.events.clear()
        sub = layer == 7
        first = 2 if sub else layer
        planes = 0x001B9F00 | (5 if sub else 0)
        hidden = planes & ~(3 << (first + 8))
        cpu.mem_write(reg, struct.pack("<I", planes))
        control = (0xFFFE, 0xFFBD) if sub else (0x0E00, 0x0F00)
        cpu.mem_write(reg + 8 + first * 2, struct.pack("<HH", *control))
        cpu.mem_write(panel, struct.pack("<16i", enabled, *range(1, 13), 1, 14, 15))
        cpu.mem_write(display, b"\xCC" * 52)
        cpu.mem_write(description, b"\xBB" * 64)
        cpu.mem_write(sprites, struct.pack("<4I", 1, 1, MANAGER, MANAGER + 16))
        cpu.mem_write(slots, b"\xAA" * 60)
        for addr in files:
            cpu.mem_write(addr, b"\xDD" * 12)
        self.call("CardInfo_InitPanel", layer, layer + 1)
        expect("panel address", self.call("CardInfo_GetPanel"), panel)
        expect("disabled", self.call("CardInfo_IsEnabled"), 0)
        expect("previous card flag", self.call("CardInfo_HasCard"), 1)
        state = [0, -1, 2, 240 if mode else 256, 4, 5, 0, 0, 0, 0, 10, 11, 12, 1, 0, 1]
        expect("panel initialization", cpu.mem_read(panel, 64), struct.pack("<16i", *state))
        expect("layers", cpu.mem_read(display, 52), b"\xCC" * 28 + struct.pack("<II", layer, layer + 1)
               + b"\xCC" * 16)
        expect("description state", cpu.mem_read(description, 64), b"\xBB" * 52 + struct.pack("<3i", -1, 0, -1))
        expect("sprite reset", cpu.mem_read(sprites, 16), struct.pack("<4I", 0, 1, MANAGER, MANAGER + 16))
        expect("initial planes", cpu.mem_read(reg, 4), struct.pack("<I", hidden if enabled else planes))
        expect("clear files before disable", self.events, [])
        for addr in files:
            expect("three empty file pointers", cpu.mem_read(addr, 12), bytes(12))
        active = bytes(4) if enabled else b"\xAA" * 4
        expect("slot state", cpu.mem_read(slots, 60), (b"\xAA" * 16 + active) * 3)

        return state, hidden

    def setup(self, layer, mode, enabled):
        # Overlay 6 uses BG1/2, overlay 8 BG2/3 and overlay 3 sub BG2/3 with OBJ.
        sub = layer == 7
        first = 2 if sub else layer
        reg = 0x04001000 if sub else 0x04000000
        vram = 0x06200000 if sub else 0x06000000
        cpu = self.cpu
        panel = self.addr["sCardInfoPanel"]
        state, hidden = self.initialize(layer, mode, enabled, reg)
        if sub:
            self.call("CardInfo_EnableSprites", MANAGER)
        cpu.mem_write(vram, b"\xCC" * 0x10000)
        self.call("CardInfo_SetEnabled", 1)
        expect("enabled", self.call("CardInfo_IsEnabled"), 1)
        expect("card flag reset", self.call("CardInfo_HasCard"), 0)
        state[0] = 1
        state[10:12] = [-1, -1]
        state[13] = 0
        expect("active panel", cpu.mem_read(panel, 64), struct.pack("<16i", *state))
        expect("hidden layers", cpu.mem_read(reg, 4), struct.pack("<I", hidden & ~7))
        if sub:
            expect("sub BG2 and BG3 controls", cpu.mem_read(reg + 12, 4), struct.pack("<HH", 0x1242, 0x1399))
        scroll = (508, 0, 509, 494) if sub else (0, 0, 508, 0)
        expect("panel scroll", cpu.mem_read(reg + 16 + 4 * first, 8), struct.pack("<4H", *scroll))
        start = 0x9000 if sub else 0x7000
        length = 2048 if sub else 1536
        expected = bytearray(b"\xCC" * 0x10000)
        tile = 64 if sub else 32
        expected[:tile] = bytes(tile)
        expected[start:start + length] = bytes(length)
        expected[start + 2048:start + 2048 + length] = b"\x40\0" * 1024 if sub else bytes(length)
        actual = cpu.mem_read(vram, len(expected))
        if actual != expected:
            pos = next(i for i, value in enumerate(actual) if value != expected[i])
            expect(f"BG memory at {vram + pos:#x}", actual[pos], expected[pos])
        palette = "GXS_LoadBGPltt" if sub else "GX_LoadBGPltt"
        page = self.upload("page_LRobj", 9, 0x1300, 0x1E0) if sub else self.upload("page_lr", layer, 0x55C0, 0x1A0)
        expect("page controls", self.events, [(palette, self.addr["gTextGrayPalette"], 0, 32), *page])

        self.events.clear()
        self.call("CardInfo_LoadLinkIcons")
        prefix = "wf" if mode == 2 else "wl"
        icons = (self.upload(prefix + "_icons_obj16", 9, 0, 0x1A0) if sub else
                 self.upload(prefix + "_icons16", layer, 0x6100, 0x1C0))
        expect("link icons", self.events, icons if mode else [])
        for value in (1, 2, 0):
            cpu.mem_write(panel + 60, bytes(4))
            self.call("CardInfo_SetDisplayMode", value)
            state[14] = value
            expect("display mode refresh", cpu.mem_read(panel, 64), struct.pack("<16i", *state))

        self.disable()

    def disable(self):
        cpu = self.cpu
        slots = self.addr["sCardInfoAnimations"]
        self.events.clear()
        for i, addr in enumerate(bank_arrays(self.addr)):
            cpu.mem_write(addr, struct.pack("<3I", *(SCRATCH + 8 * n + 4 * i for n in range(3))))
        cpu.mem_write(slots, b"\xAA" * 60)
        self.call("CardInfo_SetEnabled", 0)
        self.call("CardInfo_SetEnabled", 0)
        expect("release all slots once", self.events, [("File_Free", SCRATCH + 4 * n) for n in range(6)])
        expect("deactivated slots", cpu.mem_read(slots, 60), (b"\xAA" * 16 + bytes(4)) * 3)
        expect("panel disabled", self.call("CardInfo_IsEnabled"), 0)


class Panel(Machine):
    def __init__(self, root, members):
        super().__init__(root, duel=False, hooks=[])
        self.members = members
        self.cpu.mem_map(0x04001000, 0x1000)
        self.writes = []
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.store, begin=0x04000000, end=0x04001FFF)
        for name in (
            "File_Load", "File_Free", "DC_FlushRange", "GX_BeginLoadTex", "GX_LoadTex", "GX_EndLoadTex",
            "GX_BeginLoadTexPltt", "GX_LoadTexPltt", "GX_EndLoadTexPltt", "G3X_Reset", "G3i_OrthoW_",
            "NNS_G2dResetOamManagerBuffer", "NNS_G2dEntryOamManagerOam",
            "NNS_G2dSetupSoftwareSpriteCamera", "NNS_G2dApplyOamManagerToHWSoftEmu",
        ):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.hook, name, begin=pc, end=pc)

    def store(self, cpu, access, addr, size, value, data):
        self.writes.append((addr, size, value))

    def words(self, addr, count):
        return struct.unpack(f"<{count}I", self.cpu.mem_read(addr, 4 * count))

    def hook(self, cpu, pc, size, name):
        x, y, z, w = (cpu.reg_read(reg) for reg in ARGS)
        result = 0
        if name == "File_Load":
            path = bytes(cpu.mem_read(x, 40)).split(b"\0", 1)[0].decode("ascii")
            self.events.append((name, path, y, z))
            result = FILES[SUFFIXES.index(path[-4:])]
            if path == RARE + ".LZncbr":
                raise MissingBitmap
            blob = self.members[path.split("/")[-1].lower()]
            if len(blob) > 0x4000:
                raise SystemExit(f"{path} exceeds the test buffer")
            cpu.mem_write(result, blob)
        elif name in ("File_Free", "NNS_G2dResetOamManagerBuffer"):
            self.events.append((name, x))
        elif name == "NNS_G2dApplyOamManagerToHWSoftEmu":
            self.events.append((name, x, y, z, w))
        elif name in ("GX_LoadTex", "GX_LoadTexPltt", "NNS_G2dEntryOamManagerOam"):
            self.events.append((name, x, y, z))
            if name.startswith("GX_Load"):
                ext, offset = ("ncbr", 48) if name == "GX_LoadTex" else ("nclr", 40)
                expect(name, cpu.mem_read(x, z), self.members["activateicon.lz" + ext][offset:])
            result = 1
        elif name != "DC_FlushRange":
            self.events.append((name,))
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def load(self, sequence):
        self.cpu.mem_write(SCRATCH, ICON.encode("ascii") + b"\0")
        self.events.clear()
        self.call("CardInfo_LoadAnimation", 2, SCRATCH, 0x38000, 0x2200, sequence)
        files = [("File_Load", ICON + ".LZ" + ext, 4, 0) for ext in SUFFIXES]
        expect("texture and palette transfers", self.events, [
            *files[:3], ("GX_BeginLoadTex",), ("GX_LoadTex", FILES[2] + 48, 0x38000, 8192),
            ("GX_EndLoadTex",), ("File_Free", FILES[2]), files[3], ("GX_BeginLoadTexPltt",),
            ("GX_LoadTexPltt", FILES[3] + 40, 0x2200, 512), ("GX_EndLoadTexPltt",), ("File_Free", FILES[3]),
        ])
        for addr, file in zip(bank_arrays(self.addr), FILES[:2], strict=True):
            expect("retained bank", self.words(addr, 3), (0, 0, file))

    def icon(self, sequence):
        slot = self.addr["sCardInfoAnimations"] + 40
        self.cpu.mem_write(self.addr["sCardInfoSprites"] + 12, struct.pack("<I", MANAGER))
        self.load(sequence)
        expect("initial slot", self.words(slot, 5), (0, 0, sequence, 31, 1))
        self.call("CardInfo_SetAnimationPosition", 2, 144, 64)
        expect("position", self.words(slot, 2), (144 << 12, 64 << 12))
        reset = ("NNS_G2dResetOamManagerBuffer", MANAGER)
        for alpha in (8, 31, 0):
            self.cpu.mem_write(slot + 12, struct.pack("<I", alpha))
            self.writes.clear()
            self.events.clear()
            self.call("CardInfo_DrawAnimation", 2)
            if alpha == 8:
                expect("translucent draw", self.events, [("G3X_Reset",), ("G3i_OrthoW_",), reset])
                self.quad(sequence)
            elif alpha == 31:
                attrs = self.addr["sCardInfoImages"] + 2 * 36 + 12
                expect("opaque draw", self.events, [
                    ("NNS_G2dEntryOamManagerOam", MANAGER, self.addr["sCardInfoObjects"], 1),
                    ("NNS_G2dSetupSoftwareSpriteCamera",),
                    ("NNS_G2dApplyOamManagerToHWSoftEmu", MANAGER, attrs, 0x38000, 0x2200), reset,
                ])
                expect("no direct quad", self.writes, [])
            else:
                expect("hidden draw", self.events, [reset])
                expect("hidden commands", self.writes, [])

        self.events.clear()
        self.call("CardInfo_FreeAnimation", 2)
        self.call("CardInfo_FreeAnimation", 2)
        self.call("CardInfo_DrawAnimation", 2)
        expect("single release", self.events, [("File_Free", FILES[0]), ("File_Free", FILES[1])])
        expect("inactive", self.words(slot + 16, 1), (0,))
        for addr in bank_arrays(self.addr):
            expect("released bank", self.words(addr, 3), (0, 0, 0))

    def quad(self, sequence):
        expected = [
            (0x444, 0), (0x470, 144 << 12), (0x470, 64 << 12), (0x470, 256 << 12),
            (0x46C, 64 << 12), (0x46C, 64 << 12), (0x46C, 1 << 12),
            (0x440, 3), (0x454, 0), (0x440, 2), (0x4C0, 0x4210FFFF), (0x4C4, 0x4210),
            (0x4A8, 0x71B00000 | ((0x38000 + sequence * 4096) >> 3)),
            (0x4AC, 0x220), (0x4A4, 0x800C0), (0x500, 1),
        ]
        for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
            pair = x | y << 16
            expected.extend(((0x488, pair * 64 * 16), (0x48C, pair << 12), (0x48C, 0)))
        expected.extend(((0x504, 0), (0x448, 1)))
        expect("64x64 icon quad", self.writes, [(0x04000000 + reg, 4, value) for reg, value in expected])

    def backgrounds(self):
        for layer in range(-1, 11):
            sub = 5 <= layer <= 8
            valid = sub or 0 <= layer <= 3
            index = layer - 5 if sub else layer
            expect("engine", self.call("CardInfo_IsSubBackground", layer), sub)
            expect("mask", self.call("CardInfo_GetBackgroundMask", layer), 1 << index if valid else 0)
            for x, y in ((-1, 512), (0, -513), (511, 510), (0x1234, 0x5678)):
                target = (0x04001010 if sub else 0x04000010) + 4 * index
                self.writes.clear()
                self.call("CardInfo_SetBackgroundScroll", layer, x, y)
                value = x % 512 | (y % 512) << 16
                expect("scroll", self.writes, [(target, 4, value)] if valid else [])

    def rarity(self):
        self.cpu.mem_write(SCRATCH, RARE.encode("ascii") + b"\0")
        self.events.clear()
        try:
            self.call("CardInfo_LoadAnimation", 0, SCRATCH, 0x30000, 0x2000, 0)
        except MissingBitmap:
            expect("rarity requests", self.events, [("File_Load", RARE + ".LZ" + ext, 4, 0)
                                                    for ext in SUFFIXES[:3]])
            return
        raise SystemExit("missing card_rare bitmap was not requested")


def gates(m):
    """Run the caller with controlled ownership, rarity, frame and activation flag."""
    cpu = m.cpu
    state = m.addr["sCardInfoSprites"]
    panel = m.addr["sCardInfoPanel"]
    requests = []

    def hook(uc, pc, size, name):
        result = 0
        if name == "CardInfo_LoadAnimation":
            slot, stem, tex, pal = (uc.reg_read(reg) for reg in ARGS)
            seq, = m.words(uc.reg_read(UC_ARM_REG_SP), 1)
            path = bytes(uc.mem_read(stem, 32)).split(b"\0", 1)[0].decode("ascii")
            requests.append((slot, path, tex, pal, seq))
        elif name in values:
            result = values[name]
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    values = {"Card_GetOwnedCount": 1, "Card_GetRarity": 2, "Card_GetFrame": 7, "Card_TestFlag2": 1}
    hooks = []
    for name in (*values, "CardInfo_LoadAnimation", "Font_SetLanguage", "CardInfo_DrawName",
                 "CardInfo_DrawStats", "CardInfo_BeginPage"):
        pc = m.addr[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=pc, end=pc))
    cases = (
        # enabled, owned, rarity, frame, flag, expected slots
        (0, 1, 2, 7, 1, ()),
        (1, 0, 2, 7, 1, ()),
        (1, 1, 2, 7, 1, (0, 1, 2)),
        (1, 1, 3, 8, 1, (1, 2)),
        (1, 1, 4, 6, 0, (0,)),
        (1, 1, 0, 9, 1, (2,)),
    )
    for enabled, owned, rarity, frame, flag, slots in cases:
        requests.clear()
        cpu.mem_write(state, struct.pack("<II", 0, enabled))
        cpu.mem_write(panel, struct.pack("<II", 1, 0))
        cpu.mem_write(m.addr["sCardInfoAnimations"], bytes(60))
        values.update(Card_GetOwnedCount=owned, Card_GetRarity=rarity, Card_GetFrame=frame, Card_TestFlag2=flag)
        m.call("CardInfo_UpdateCard", 0x0D48)  # Speed World 2, with synthetic query results
        targets = [(0, RARE, 0x30000, 0x2000, 0), (1, RARE, 0x30000, 0x2000, 1),
                   (2, ICON, 0x38000, 0x2200, int(frame not in (7, 8)))]
        expect("animation requests", requests, [targets[i] for i in slots])
        for i, (x, y, alpha) in enumerate(((8, 30, 30), (9, 29, 8), (144, 64, 8))):
            actual = m.words(m.addr["sCardInfoAnimations"] + i * 20, 5)
            expected = (x << 12, y << 12, 0, alpha, 0) if i in slots else (0,) * 5
            expect(f"caller slot {i}", actual, expected)
    for handle in hooks:
        cpu.hook_del(handle)


def run(root, all_cards=False):
    setup = PanelSetup(root)
    for layer in (1, 2, 7):
        for mode in range(4):
            for enabled in (0, 1):
                setup.setup(layer, mode, enabled)
    expect("page and link paths", len(setup.paths), 6)
    files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
    paths = check_panel_icons(root, files)
    check_panel_text(root, files)
    fragments = check_fragments(root, files)
    pages, lines, headings = check_draw(root, files)
    records = check_panel_stats(root, files, all_cards)
    m = Panel(root, assets(root, setup.paths, files))
    del files
    gates(m)
    m.backgrounds()
    m.call("CardInfo_FreeQueuedFile", SCRATCH)
    expect("release callback", m.events, [("File_Free", SCRATCH)])
    for sequence in (0, 1):
        m.icon(sequence)
    m.rarity()
    updates, queued = check_panel_updates(root)
    print(f"{root}: card panel OK, 24 setups, {updates} updates, {queued} queued pictures, "
          "128 cursor checks, 128 page checks, 32 overlay 8 calls, "
          "6 caller cases, 48 scroll writes or skips, 2 icon sequences, "
          f"7 names, 20 description cases, {fragments} fragment checks, "
          f"{pages} pages, {lines} paired lines, {headings} headings, 324 indicator ticks, 16 OBJ modes, "
          f"{paths} Duel2D paths, {records} BG pixel checks including blank, 8 sprite cases, 6 statistics calls, "
          "66 genre masks, 16 timer checks, 28 marker searches, missing rarity bitmap confirmed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked BYYP builds to check")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--stat-icon-y", type=int, choices=range(136, 145), metavar="Y",
                       help="only check the duel stat icons and monster headings at Y=136..144")
    group.add_argument("--stat-order", choices=("atk-first", "def-first"),
                       help="only check monster statistics and the spell and sprite controls")
    parser.add_argument("--melonds", type=Path, help="also check --stat-order during Helio's trade in Windows melonDS")
    group.add_argument("--all-cards", action="store_true", help="check BG statistics for every card")
    args = parser.parse_args()
    if args.melonds and not args.stat_order:
        parser.error("--melonds requires --stat-order")
    for root in args.roots:
        if args.stat_order:
            rom = (root / "yugioh2011_eur.nds").read_bytes()
            files = pac.nitrofs_files(rom)
            def_first = args.stat_order == "def-first"
            check_stat_order(root, files, def_first)
            print(f"{root}: {args.stat_order} OK, 7 background panels and 6 update paths", flush=True)
            if args.melonds:
                from check_melonds_exchange import check_trade_stats

                check_trade_stats(args.melonds, root, rom, files, def_first)
        elif args.stat_icon_y is None:
            run(root, args.all_cards)
        else:
            files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
            PanelIcons(root, files).info_sprites(args.stat_icon_y)
            headings = MonsterPanel(root, files).check(args.stat_icon_y)
            print(f"{root}: ATK/DEF icons at y={args.stat_icon_y}, third icon unchanged, {headings} headings OK")
