"""Replay the card panel's animation requests, texture commands and BG controls."""

import argparse
import struct
from pathlib import Path

import lz
import pac
from check_display_cells import ARGS, FILES, SCRATCH, Machine, expect
from check_pac_io import lookup, start_cache
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP

MANAGER = 0x02350400
ICON = "/Trunk/ActivateIcon"
RARE = "/Trunk/card_rare"
SUFFIXES = ("ncer", "nanr", "ncbr", "nclr")


def assets(root):
    files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
    replay, archives, _ = start_cache(root, files, ["trunk"])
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
        for name, file in zip(("sCardInfoCellFiles", "sCardInfoAnimFiles"), FILES[:2], strict=True):
            expect("retained bank", self.words(self.addr[name], 3), (0, 0, file))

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
        for name in ("sCardInfoCellFiles", "sCardInfoAnimFiles"):
            expect(name, self.words(self.addr[name], 3), (0, 0, 0))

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
    for name in (*values, "CardInfo_LoadAnimation", "Font_SetLanguage", "func_0202159c",
                 "func_02021e04", "func_0202174c"):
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
        m.call("func_02020cdc", 0x0D48)  # Speed World 2, with synthetic query results
        targets = [(0, RARE, 0x30000, 0x2000, 0), (1, RARE, 0x30000, 0x2000, 1),
                   (2, ICON, 0x38000, 0x2200, int(frame not in (7, 8)))]
        expect("animation requests", requests, [targets[i] for i in slots])
        for i, (x, y, alpha) in enumerate(((8, 30, 30), (9, 29, 8), (144, 64, 8))):
            actual = m.words(m.addr["sCardInfoAnimations"] + i * 20, 5)
            expected = (x << 12, y << 12, 0, alpha, 0) if i in slots else (0,) * 5
            expect(f"caller slot {i}", actual, expected)
    for handle in hooks:
        cpu.hook_del(handle)


def run(root):
    m = Panel(root, assets(root))
    gates(m)
    m.backgrounds()
    m.call("CardInfo_FreeQueuedFile", SCRATCH)
    expect("release callback", m.events, [("File_Free", SCRATCH)])
    for sequence in (0, 1):
        m.icon(sequence)
    m.rarity()
    print(f"{root}: card panel OK, 6 caller cases, 48 scroll writes or skips, 2 icon sequences, "
          "missing rarity bitmap confirmed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", type=Path, nargs="+", help="linked BYYP builds to check")
    for root in parser.parse_args().roots:
        run(root)
