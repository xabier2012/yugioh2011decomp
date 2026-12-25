"""Exercise the linked font loaders with actual PAC members and a private heap.

Run tools/check_font_loads.py build/eur build/eur/shift after building both ROMs.
"""

import argparse
import struct
from pathlib import Path

import lz
import pac
from check_display_cells import ARGS, Machine, expect
from check_pac_io import PacArchives
from check_shift import check
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

HEAP = 0x02180000
BUFFER = 0x02300000
CAPACITY = 0xC0000
GUARD = b"\xCC" * 16
FW = tuple((f"/font/fw_r{size:02}{size:02}l.bin", f"/font/fw_r{size:02}{size:02}a.bin")
           for size in (8, 10, 12, 14, 16))
LC = tuple((f"/LCFont/lc_latin{size:02}.LZbin", f"/LCFont/LC{size:02}.LZbin")
           for size in (8, 10, 12, 16))
KOREAN = tuple((LC[i][0], f"/LCFont/LC_KOR{size}.bin") for i, size in ((1, 10), (2, 12), (2, 14)))
PAIRS = FW + LC + KOREAN


class Fonts(Machine):
    def __init__(self, root, files):
        super().__init__(root, duel=False, hooks=[
            "RomFile_Exists", "File_Load", "File_LoadInto", "RomFile_Read", "DC_StoreRange", "DC_FlushRange",
        ])
        self.archives = PacArchives(self, files, ("font", "LCFont"))
        self.sheets = self.addr["gFontSheets"]
        self.state = self.addr["gTextState"]
        self.overlay = self.addr["gOverlayState"]
        self.requests = []
        self.paths = {}
        for folder, members in self.archives.members.items():
            for name, blob in members.items():
                self.paths[f"/{folder}/{name}".lower()] = blob
        self.raw = {path: lz.decompress(blob) if path.endswith(".lzbin") else blob
                    for path, blob in self.paths.items()}
        check("heap", self.call("NNS_FndCreateExpHeapEx", HEAP, BUFFER - HEAP, 0), HEAP)
        self.store(self.overlay + 0x2C, HEAP)
        self.kept = self.call("Heap_Alloc", len(GUARD), 4, 3)
        self.cpu.mem_write(self.kept, GUARD)

    def store(self, site, value):
        self.cpu.mem_write(site, struct.pack("<I", value))

    def word(self, site):
        return struct.unpack("<I", self.cpu.mem_read(site, 4))[0]

    def hook(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name in ("RomFile_Exists", "File_Load", "File_LoadInto"):
            self.path = bytes(cpu.mem_read(a, 64)).split(b"\0", 1)[0].decode("ascii")
            self.requests.append((name, self.path, b, c) if name != "RomFile_Exists" else (name, self.path))
            return
        if name == "RomFile_Read":
            blob = self.paths[self.path.lower()]
            _, data = self.archives.read(cpu, a, self.path, blob, c)
            cpu.mem_write(b, data)
            cpu.reg_write(UC_ARM_REG_R0, c)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def blocks(self):
        block = self.word(HEAP + 0x2C)
        live = set()
        while block:
            if not HEAP <= block < BUFFER or block + 16 in live:
                raise SystemExit(f"bad font heap block {block:#x}")
            live.add(block + 16)
            block = self.word(block + 12)
        check("allocation count", self.word(self.overlay + 0x28), len(live))
        expect("other group", bytes(self.cpu.mem_read(self.kept, len(GUARD))), GUARD)
        return live

    def reset(self):
        self.store(self.state + 0x20, 12)
        language = self.word(self.state + 0x24)
        self.call("Font_Reset")
        expect("cleared slots", any(self.cpu.mem_read(self.sheets, 96)), False)
        check("cached width size", self.word(self.state + 0x20), 0)
        check("language", self.word(self.state + 0x24), language)
        expect("reset heap", self.blocks(), {self.kept})

    def load(self, entry, language, mask, indices):
        self.reset()
        self.call("Font_SetLanguage", language)
        # An unrelated slot distinguishes adding to the caller's buffer from a resetting loader.
        old = self.call("Heap_Alloc", 32, 4, 2)
        self.store(self.sheets + 92, old)
        self.store(self.state + 0x20, 10)
        self.requests.clear()
        caller = entry == "Font_LoadInto"
        prefix = entry == "Font_LoadLC08Prefix"
        args = () if prefix else (mask,)
        if caller:
            args = (mask, BUFFER, CAPACITY)
            self.cpu.mem_write(BUFFER, b"\xCC" * CAPACITY + GUARD)
        self.call(entry, *args, limit=20000000)
        check("retained width size", self.word(self.state + 0x20), 10 if caller else 0)
        check("retained language", self.word(self.state + 0x24), language)
        expected = [0] * 24
        live = {self.kept}
        if caller:
            expected[23] = old
            live.add(old)
        requests = []
        output = bytearray()
        for index in indices:
            path = PAIRS[index // 2][index % 2]
            data = self.raw[path.lower()]
            if entry in ("Font_LoadPairs", "Font_LoadInto"):
                if "_KOR" in path:
                    requests.append(("RomFile_Exists", path.replace(".bin", ".LZbin")))
                requests.append(("RomFile_Exists", path))
            if caller:
                ptr = BUFFER + len(output)
                requests.append(("File_LoadInto", path, ptr, CAPACITY - len(output)))
                output.extend(data)
                output.extend(b"\xCC" * (-len(output) % 4))
            else:
                requests.append(("File_Load", path, 4, 2))
                ptr = self.word(self.sheets + 4 * index)
                if not HEAP <= ptr < BUFFER or ptr in live:
                    raise SystemExit(f"{path}: invalid heap pointer {ptr:#x}")
                live.add(ptr)
                check("font group", self.call("NNS_FndGetGroupIDForMBlockExpHeap", ptr), 2)
                if prefix:
                    data = data[:4096]
                    check("LC08 allocation", self.word(ptr - 12), len(data))
                expect(path, self.cpu.mem_read(ptr, len(data)) == data, True)
            expected[index] = ptr
        expect("path order and file arguments", self.requests, requests)
        expect("sheet table", struct.unpack("<24I", self.cpu.mem_read(self.sheets, 96)), tuple(expected))
        expect("live buffers", self.blocks(), live)
        for slot in range(12):
            latin, wide = expected[slot * 2:slot * 2 + 2]
            check("pair bits", self.call("Font_GetPairBits", slot), latin & wide)
        self.reset()
        if caller:
            expect("retained caller storage", self.cpu.mem_read(BUFFER, len(output)) == output, True)
            expect("buffer guard", bytes(self.cpu.mem_read(BUFFER + len(output), len(GUARD))), GUARD)
            expect("capacity guard", bytes(self.cpu.mem_read(BUFFER + CAPACITY, len(GUARD))), GUARD)

    def verify(self):
        for language in (1, 6):
            self.call("Font_SetLanguage", language)
            for mask in range(4096):
                wanted = mask if language == 1 else (mask & ~0xC0) | ((mask & 0xC0) << 3)
                check("remapped mask", self.call("Font_RemapMask", mask), wanted)
        # Unlike a logical AND, two non-null values can have no bits in common.
        self.store(self.sheets, 0x02000000)
        self.store(self.sheets + 4, 0x01000000)
        check("disjoint sheet bits", self.call("Font_GetPairBits", 0), 0)
        # No FW16 or LC_KOR14 member exists. Check the names without requesting those files.
        for slot, pair in enumerate(PAIRS):
            for side, path in enumerate(pair):
                address = self.word(self.addr["gFontNames"] + 8 * slot + 4 * side)
                stem = path.rsplit("/", 1)[1].split(".")[0].encode("ascii")
                expect("font stem", bytes(self.cpu.mem_read(address, len(stem) + 1)), stem + b"\0")
        self.load("Font_LoadLC08Prefix", 0, 0, (11,))
        self.load("Font_LoadMask", 1, 0, ())
        self.load("Font_LoadMask", 1, 0x1EF, (0, 2, 4, 6, 10, 12, 14, 16))
        self.load("Font_LoadMask", 6, 0x6C0, (12, 14, 19, 21))
        for entry in ("Font_LoadPairs", "Font_LoadInto"):
            for slot in range(4):
                self.load(entry, 1, 1 << slot, (2 * slot, 2 * slot + 1))
            self.load(entry, 0, 0x1E0, range(10, 18))
            self.load(entry, 6, 0xC0, range(18, 22))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="read both font archives from this ROM")
    args = parser.parse_args()
    rom = args.rom or args.links[0] / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(rom.read_bytes())
    for root in args.links:
        Fonts(root, files).verify()
        print(f"{root} font loads OK: 8192 masks, 16 loads, 10 pairs in heap and caller storage")


if __name__ == "__main__":
    main()
