"""Exercise the linked panel icon loaders and inspect graphics memory in check_card_info.py."""

import struct

import ntbg
from check_display_cells import ARGS, SCRATCH, Machine, expect
from check_pac_io import PacArchives
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

IMAGE = SCRATCH
WORK = SCRATCH + 0x2000
MANAGER = SCRATCH + 0x4000
PALETTE = 0x05000000
MAIN = 0x06000000
SUB = 0x06200000
OBJ = 0x06600000
RACES = (
    "dragon", "undead", "devil", "frame", "kairyu", "rock", "machine", "fish", "dino", "insect", "beast",
    "beastw", "plant", "aqua", "warrior", "bird", "angel", "wizard", "thunder", "reptile", "psychic", "god",
)
ICONS = ("counter", "field", "equip", "permanent", "quick", "ritual")
ATTRIBUTES = ("light", "dark", "water", "fire", "earth", "wind", "god", "magic", "trap")


class PanelIcons(Machine):
    def __init__(self, root, files, *, folders=("duel2d",), hooks=()):
        super().__init__(root, duel=False, hooks=[
            "RomFile_Read", "File_Load", "File_Free", "Heap_Alloc", "Heap_Free", "func_0207c488",
            "DC_FlushRange", "DC_StoreRange", "DC_StoreAll", "NNS_G2dEntryOamManagerOam", *hooks,
        ])
        self.panel = self.addr["sCardInfoPanel"]
        self.sprites = self.addr["sCardInfoSprites"]
        self.cpu.mem_map(0x04001000, 0x1000)
        self.cpu.mem_map(PALETTE, 0x1000)
        for base in (MAIN, SUB, OBJ):
            self.cpu.mem_map(base, 0x20000)
        # Keep the linked PAC lookup, LZ decoder and CPU copies to both engines.
        self.pacs = PacArchives(self, files, folders)
        self.write(self.addr["gGxDmaChannel"], 0xFFFFFFFF)
        self.paths = set()
        self.pending = []
        self.expected = []

    def write(self, address, *values):
        self.cpu.mem_write(address, struct.pack(f"<{len(values)}I", *values))

    def layers(self, sprites):
        first = 7 if sprites else 2
        self.write(self.panel + 0x9C, first, first + 1)
        self.write(self.sprites, sprites, 0, MANAGER)
        self.write(0x0400100C if sprites else 0x0400000C, 0x13981240)
        self.bg = SUB if sprites else MAIN + 0x18000
        self.palette = PALETTE + (0x400 if sprites else 0)

    def hook(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        result = 0
        if name == "File_Load":
            path = bytes(cpu.mem_read(a, 32)).split(b"\0")[0].decode("ascii")
            if not self.pending:
                raise SystemExit(f"unexpected icon request {path}")
            self.path, self.packed, self.image, self.transfers = self.pending.pop(0)
            expect("panel icon file", (path, b, c), (self.path, 4, 0))
            self.paths.add(path)
            # Poison each destination even when both sheets use the same palette.
            for address, data in self.transfers:
                cpu.mem_write(address, bytes(byte ^ 0xFF for byte in data))
            self.blocks = [(len(self.image), IMAGE), (len(self.packed), WORK)]
            self.events.append(name)
            return
        if name == "RomFile_Read":
            pos, data = self.pacs.read(cpu, a, self.path, self.packed, c)
            self.events.append((pos, c))
            cpu.mem_write(b, data)
            result = c
        elif name == "func_0207c488":
            result = len(self.packed)
        elif name == "Heap_Alloc":
            length, result = self.blocks.pop(0)
            expect("panel allocation", (a, b, c), (length, 4, 0))
        elif name == "File_Free":
            expect("panel image", (a, cpu.mem_read(IMAGE, len(self.image)) == self.image), (IMAGE, True))
            for address, data in self.transfers:
                expect(f"{self.path} at {address:#x}", cpu.mem_read(address, len(data)), data)
            self.events.append(name)
            return
        elif name == "Heap_Free":
            self.events.append((name, a))
        elif name == "NNS_G2dEntryOamManagerOam":
            self.events.append((a, *struct.unpack("<3H", cpu.mem_read(b, 6)), c))
            result = 1
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def request(self, stem, dest, palette, frames=None, *, folder="Duel2D", shape=(2, 2)):
        path = f"/{folder}/{stem}.LZ5bg"
        packed = self.pacs.members[folder.lower()][f"{stem}.lz5bg"]
        image = ntbg.decode(packed)
        blocks = ntbg.blocks(image)
        colors, size = blocks[b"PALT"]
        expect("icon palette payload", size, 36)
        if frames is None:
            pos, size = blocks[b"BGDT"]
            tiles = shape[0] * shape[1]
            tile_bytes = 32 * tiles
            expect("icon BG map, dimensions and tile bytes", struct.unpack_from("<I4HI", image, pos + 4),
                   (tiles * 2, *shape, *shape, tile_bytes))
        else:
            pos, size = blocks[b"OBJD"]
            tile_bytes = 128 * frames
            expect("icon OBJ rows and tile bytes", struct.unpack_from("<HHI", image, pos + 16),
                   (1, frames, tile_bytes))
        transfers = [(dest, image[pos + size - tile_bytes:pos + size]), (palette, image[colors + 4:colors + 36])]
        self.pending.append((path, packed, image, transfers))
        self.expected.extend(["File_Load", (0, 4), (0, len(packed)), ("Heap_Free", WORK),
                              "File_Free", ("Heap_Free", IMAGE)])

    def run(self, name, *args, limit=200000):
        self.events.clear()
        self.call(name, *args, limit=limit)
        expect(name, self.events, self.expected)
        expect("all requests consumed", len(self.pending), 0)
        self.expected.clear()

    def background(self, name, stem, offset, palette, *args):
        dest = self.bg + offset
        self.cpu.mem_write(dest - 4, b"X" * 136)
        self.request(stem, dest, self.palette + palette)
        self.run(name, *args)
        expect("tile guards", self.cpu.mem_read(dest - 4, 4) + self.cpu.mem_read(dest + 128, 4), b"X" * 8)

    def cached(self, sprites):
        self.layers(sprites)
        self.write(self.panel + 0x28, 0xFFFFFFFF, 0xFFFFFFFF)
        for name, labels, prefix, bias, field, slot, offset, palette in (
            ("CardInfo_LoadRaceIcon", RACES, "type16", 0, 0x2C, 5, 0x22A0, 64),
            ("CardInfo_LoadSpellTrapIcon", ICONS, "icon16", 23, 0x2C, 5, 0x22A0, 64),
            ("CardInfo_LoadAttributeIcon", ATTRIBUTES, "attr16", 0, 0x28, 4, 0x2220, 32),
        ):
            flag = self.sprites + 0x40 + slot * 4
            state = self.panel + field
            dest = self.bg + offset
            for index, label in enumerate(labels, 1):
                self.write(flag, 0)
                if sprites:
                    self.run(name, index)
                else:
                    self.background(name, f"{prefix}_{label}", offset, palette, index)
                expect("cache key", self.cpu.mem_read(state, 4), struct.pack("<I", index + bias))
                expect("sprite request", self.cpu.mem_read(flag, 4), struct.pack("<I", sprites))
                self.write(flag, 0)
                self.run(name, index)
                expect("cached sprite", self.cpu.mem_read(flag, 4), bytes(4))

            # A zero still clears BG characters when sprites are enabled.
            self.cpu.mem_write(dest - 4, b"X" * 136)
            self.run(name, 0)
            expect("empty key", self.cpu.mem_read(state, 4), struct.pack("<I", bias))
            expect("empty slot", self.cpu.mem_read(flag, 4), bytes(4))
            expect("clear", self.cpu.mem_read(dest - 4, 136), b"X" * 4 + bytes(128) + b"X" * 4)
            self.write(dest, 1)
            self.run(name, 0)
            expect("cached clear", self.cpu.mem_read(dest, 4), struct.pack("<I", 1))

    def genres(self, sprites):
        self.layers(sprites)
        for index in range(36):
            slot = index % 6
            stem = f"eff16_{index + 2 if index < 35 else 2:02d}"
            self.background("CardInfo_LoadGenreIcon", stem, 0x2320 + 128 * slot, 96 + 32 * slot, slot, index)

    def extra(self):
        self.layers(0)
        self.write(self.panel + 0x30, 1)
        self.run("CardInfo_LoadExtraIcon")
        self.layers(1)
        tilemap = SUB + 0x9000
        stems = [f"attr16_{name}" for name in ATTRIBUTES] + [f"type16_{name}" for name in RACES]
        expected = bytearray(2048)
        struct.pack_into("<HH", expected, 0x476, 0xB131, 0xB132)
        struct.pack_into("<HH", expected, 0x4B6, 0xB133, 0xB134)
        for key, stem in enumerate(stems, 1):
            self.write(self.panel + 0x30, key)
            self.cpu.mem_write(tilemap, bytes(2048))
            self.background("CardInfo_LoadExtraIcon", stem, 0x2620, 352)
            expect("extra icon map", self.cpu.mem_read(tilemap, 2048) == expected, True)

    def info_sprites(self, stat_y=138):
        self.layers(1)
        self.request("info_icons_3", OBJ + 0x200, PALETTE + 0x7C0, 3)
        self.request("info_icons_31", OBJ + 0x380, PALETTE + 0x7C0, 31)
        self.run("CardInfo_LoadInfoSprites")
        for index, (x, y) in enumerate(((0, stat_y), (48, stat_y), (76, 40))):
            self.expected.append((MANAGER, y, 0x4000 | x, 0xE004 + index, 1))
            self.run("CardInfo_DrawInfoSprite", index)


def check_panel_icons(root, files):
    m = PanelIcons(root, files)
    for sprites in (0, 1):
        m.cached(sprites)
        m.genres(sprites)
    m.extra()
    m.info_sprites()
    expect("distinct panel icon paths", len(m.paths), 74)
    return len(m.paths)
