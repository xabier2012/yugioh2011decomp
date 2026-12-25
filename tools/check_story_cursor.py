"""Check the first bar01 choice cursor from four packed assets through main OAM."""

import argparse
import struct
from itertools import product
from pathlib import Path

import lz
import nanr
import ncer
import ncgr
import nclr
import pac
import rpg_refs
from check_display_cells import ARGS, expect
from check_rpg_paths import GraphicsReplay, StoryReplay
from check_story_choice import RESUME, play_choice
from message_text import LANGUAGES
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_SP

STEM = "data/select_cursor29"
TILES = 0x06402F80
COLORS = 0x05000300
OAM = 0x07000000


class Cursor(StoryReplay):
    def resources(self):
        names = rpg_refs.sprite_requests(STEM)
        self.members_by_path = {path: self.archives.members["RPG2D"][path.split("/")[-1].lower()] for path in names}
        cells, animation, tiles, colors = (lz.decompress(blob) for blob in self.members_by_path.values())
        mapping, offsets = ncer.layout(cells)
        expect("128-byte OBJ mapping", mapping, 2)
        ncer.export_csv(cells, tiles)  # Check every tile reference before running the linked code.
        self.objects = [[], []]
        for (cell, index), offset in offsets.items():
            expect("cursor object order", index, len(self.objects[cell]))
            self.objects[cell].append(struct.unpack_from("<3H", cells, offset))
        expect("objects in each cell", list(map(len, self.objects)), [7, 7])
        sequences, _ = nanr.parse(animation, len(self.objects))
        seq = sequences[0]
        expect("looping cells", (seq.mode, seq.playback), (nanr.CELL, 2))
        self.frames = [(int.from_bytes(value, "little"), tick) for duration, value in seq.frames
                       for tick in range(duration)]
        self.period = len(self.frames)
        if not 1 <= self.period <= 120:
            raise SystemExit("expected a short cursor loop")
        sheet = ncgr.layout(tiles)
        expect("cursor tiles", (sheet.depth, sheet.byte_count), (4, 4096))
        self.tiles = tiles[0x30:0x30 + sheet.byte_count]
        palette = nclr.color_offsets(colors)
        self.colors = b"".join(colors[palette[0, i]:palette[0, i] + 2] for i in range(16))
        self.owner = self.addr["data_ov031_021c9eac"]
        self.manager = self.addr["data_ov031_021b83e4"]

    def queue_sprite(self, members):
        """Queue packed reads at the path buffer in the sprite loader's own frame."""
        buffer = self.cpu.reg_read(UC_ARM_REG_SP) - 0x240 + 0x114
        expect("initial file queue", self.requests, [])
        for path, blob in members.items():
            for kind in GraphicsReplay.PACKED:
                self.requests.append((kind, path, blob, buffer))

    def load(self):
        """Observe the original call from 0x021772EC. Keep the loader and the SDK transfers."""
        cpu, addr = self.cpu, self.addr
        sp = cpu.reg_read(UC_ARM_REG_SP)
        expect("cursor caller", cpu.reg_read(UC_ARM_REG_LR), addr["func_ov031_021772ec"] + 0x48)
        expect("cursor arguments", tuple(cpu.reg_read(reg) for reg in ARGS),
               (addr["data_ov031_0218772c"], self.owner + 0x30, self.owner + 0x34, self.owner + 8))
        expect("cursor stack", struct.unpack("<6I", cpu.mem_read(sp, 24)),
               (self.owner + 0x14, self.owner + 12, 0x2F80, 0x100, 1, 1))
        self.queue_sprite(self.members_by_path)
        self.start_reads = len(self.reads)
        self.previous = None
        self.draws = 0
        self.loads += 1
        self.vblanks = self.maps.vblanks
        self.live = self.maps.heap_blocks()
        for site, data in ((TILES, self.tiles), (COLORS, self.colors)):
            cpu.mem_write(site - 4, b"****" + bytes(len(data)) + b"****")

    def check_load(self):
        expect("cursor reads", self.reads[self.start_reads:self.start_reads + 8],
               [entry for blob in self.members_by_path.values() for entry in ((0, 4), (0, len(blob)))])
        expect("transfer waits", self.maps.vblanks - self.vblanks, 2)
        cells, anim = (self.word(self.owner + offset) for offset in (0x30, 0x34))
        self.animator = self.word(self.owner + 12)
        expect("retained cursor resources", self.maps.heap_blocks() - self.live, {cells, anim, self.animator})
        expect("unpacked banks", (self.word(self.owner + 8), self.word(self.owner + 0x14)),
               (cells + 0x18, anim + 0x18))
        for site, data in ((TILES, self.tiles), (COLORS, self.colors)):
            expect(f"cursor upload at {site:#x}", self.cpu.mem_read(site - 4, len(data) + 8) ==
                   b"****" + data + b"****", True)

    def expected(self, row):
        # 0x0217742C adds the row origin before 0x02167960 applies tile and palette offsets.
        cell, _ = self.frames[self.draws % self.period]
        y = 81 + 32 * row
        for a, b, c in self.objects[cell]:
            attr0 = (a & 0xFF00) | ((a + y) & 255)
            attr1 = (b & 0xFE00) | ((b + 19) & 511)
            attr2 = ((c + 0x5F) & 0x3FF) | ((c + 0x8000) & 0xF000)
            yield attr0, attr1, attr2

    def frame(self, phase, cursor):
        if self.previous is None:
            self.check_load()
        visible = self.previous == 4 and cursor != 10
        objects = list(self.expected(cursor)) if visible else []
        expect("queued cursor objects", self.word(self.manager + 8) & 0xFFFF, len(objects))
        saved = self.cpu.context_save()
        try:
            self.call("func_ov031_02167cc8", 0)
        finally:
            self.cpu.context_restore(saved)
        expect("empty OAM queue", self.word(self.manager + 8) & 0xFFFF, 0)
        for i, attributes in enumerate(objects):
            expect(f"cursor draw {self.draws} object {i}", struct.unpack("<3H", self.cpu.mem_read(OAM + 8 * i, 6)),
                   attributes)
        for i in range(len(objects), 128):
            expect("hidden OBJ", self.word(OAM + 8 * i) & 0xFFFF, 0xC0)
        self.draws += int(visible)
        self.total_draws += int(visible)
        self.uploads += 1
        _, tick = self.frames[self.draws % self.period]
        expect("cell animation time", self.word(self.animator + 0x10), tick << 12)
        self.previous = phase

    def check_entries(self, stem, script, rows):
        branch = self.branches
        branch.bind(script)
        with self.maps.isolated():
            for lang, answer in product(LANGUAGES, (0, 1, 10)):
                with branch.case(f"{stem} cursor {lang} {answer}", {}):
                    self.call("func_ov031_02166b24")
                    play_choice(self, lang, answer, call=0x3EBB, entries=(317, 350, 351), flags=32,
                                start=0x3EBB - 27, sprites=self)
                    expect("cursor draws", self.draws, self.period + {0: 10, 1: 12, 10: 9}[answer])
                    if answer:
                        branch.expect(0x3F37, 0x600, 3, resume=RESUME)

    def prepare(self):
        self.cpu.mem_map(0x06000000, 0x20000)
        self.cpu.mem_map(0x06400000, 0x40000)
        self.cpu.mem_write(self.addr["gGxDmaChannel"], b"\xFF" * 4)  # GX CPU copy path.
        self.resources()
        self.loads = self.uploads = self.total_draws = 0

    def verify(self, root):
        self.prepare()
        self.story_requests("bar01", False)
        expect("cursor loads", self.loads, len(LANGUAGES) * 3)
        print(f"{root} cursor OK: {self.loads} menus, {self.period} ticks per loop, "
              f"{self.total_draws} draws, {self.uploads} OAM uploads")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="asset and script source, defaults to the first link")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.rom or args.links[0] / "yugioh2011_eur.nds").read_bytes())
    for root in args.links:
        Cursor(root, files).verify(root)


if __name__ == "__main__":
    main()
