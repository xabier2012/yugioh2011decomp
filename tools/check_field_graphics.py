"""Verify the RPG2D message graphics loaded on return from the card exchange."""

import io
import struct

import bgmap
import lz
import ncgr
import nclr
import nscr
import pac
from check_display_cells import ARGS, expect
from check_pac_io import PacArchives
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

LAYERS = (
    ("message", 0x06200000, 0x0620D800),
    ("mess_w", 0x06208000, 0x0620E000),
    ("select_p02", 0x06000000, 0x06003800),
)


def edited_field(files):
    """Change one blank bank-3 cell and its color, then round-trip the whole archive."""
    archive = "Data_arc_pac/RPG2D.pac"
    screen, palette = "mess_w.lznscr", "message.lznclr"

    def read(data):
        members = dict(pac.parse_pac(data))
        raw = lz.decompress(members[screen])
        colors = lz.decompress(members[palette])
        grid = nscr.layout(raw, lz.decompress(members["mess_w.lzncgr"]), lz.decompress(members["mess_w.lznclr"]))
        return raw, grid, colors

    def write(data, cells, rgb):
        raw, grid, colors = read(data)
        updated = {
            screen: bgmap.build_cells(raw, io.StringIO(cells), grid),
            palette: nclr.build_palette(colors, io.StringIO(rgb)),
        }
        return pac.pack_pac([(name, lz.compress(updated[name], blob[0]) if name in updated else blob)
                             for name, blob in pac.parse_pac(data)])

    data = files[archive]
    raw, grid, colors = read(data)
    cells = bgmap.export_cells(raw, grid)
    rgb = nclr.export_csv(colors)
    changed = write(data, cells.replace("\n17,15,17,0,0,3", "\n17,15,35,0,0,3"),
                    rgb.replace("\n3,2,2,8,6", "\n3,2,31,0,0"))
    new_map, _, new_colors = read(changed)
    cell = nscr.START + 2 * (15 * 32 + 17)
    expect("only tile 17 changed", new_map == raw[:cell] + b"\x23" + raw[cell + 1:], True)
    offset = nclr.color_offsets(colors)[3, 2]
    expect("only color 2 changed", new_colors, colors[:offset] + b"\x1f\0" + colors[offset + 2:])
    expect("restored RPG2D.pac", write(changed, cells, rgb) == data, True)
    return {**files, archive: changed}


class FieldGraphics:
    def __init__(self, menu, files):
        self.menu = menu
        self.paths = []
        self.pacs = PacArchives(menu, files, (
            "RPG2D", "RPG3D", "RPG", "LCFont", "RPG3D_MAP", "bin", "bin2", "card",
            "RPG2D_BU", "RPG2D_RA", "RPG_SCRIPT_J", "RPG_SCRIPT_MES_IDX", "RPG_SCRIPT_MES_TXT",
        ))
        self.members = self.pacs.members["RPG2D"]
        menu.store(menu.addr["gGxDmaChannel"], -1)
        for name in ("RomFile_Open", "RomFile_Read", "DC_StoreRange", "DC_FlushRange"):
            menu.watch(name, self.read)

    def read(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "RomFile_Open":
            self.paths.append(bytes(cpu.mem_read(b, 80)).split(b"\0", 1)[0].decode("ascii"))
            return
        if name == "RomFile_Read":
            path = self.paths[-1]
            folder, member = path.lstrip("/").split("/")
            raw = self.pacs.members[folder][member.lower()]
            _, data = self.pacs.read(cpu, a, path, raw, c)
            cpu.mem_write(b, data)
            cpu.reg_write(ARGS[0], c)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def verify(self, edited):
        m, cpu = self.menu, self.menu.cpu
        # Each member opens for File_GetStoredSize and again for File_Load.
        paths = [f"/RPG2D/{name}.LZ{ext}" for name, _, _ in LAYERS for ext in ("NCLR", "NCGR", "NSCR")]
        expect("field graphics opens", self.paths, [path for path in paths for _ in range(2)])
        palettes = {}
        for name, tiles, screen in LAYERS:
            palette, graphics, raw = (lz.decompress(self.members[name + ".lz" + ext])
                                      for ext in ("nclr", "ncgr", "nscr"))
            # The loader writes the stored banks consecutively, including message's sparse banks.
            colors = nclr.color_offsets(palette)
            start = colors[0, 0]
            palettes[name] = palette[start:start + len(colors) * 2]
            pixels = graphics[ncgr.DATA_START:ncgr.DATA_START + ncgr.layout(graphics).byte_count]
            expect(name + " tiles", cpu.mem_read(tiles, len(pixels)) == pixels, True)
            cells = bytearray(raw[nscr.START:])
            if name == "mess_w":
                expect("sub BG1", m.word(0x04001008) >> 16, 0x1C09)
                # Five columns of three rows are copied in column order and cleared in VRAM.
                saved = bytearray()
                for x in range(5):
                    for y in range(3):
                        off = y * 64 + x * 2
                        saved.extend(cells[off:off + 2])
                        cells[off:off + 2] = bytes(2)
                cache = m.addr["data_ov031_021bcb24"] + 0x7BC
                expect("saved cells", cpu.mem_read(cache, 30), saved)
                words = struct.unpack_from("<768H", raw, nscr.START)
                special = [w & 1023 for w in words if w >> 12 == 3]
                expect("bank 3 cells", len(special), 12)
                blank = sum(not any(pixels[t * 32:t * 32 + 32]) for t in special)
                expect("transparent bank 3 tiles", blank, 11 if edited else 12)
            expect(name + " map", cpu.mem_read(screen, len(cells)) == cells, True)

        sub = palettes["mess_w"] + palettes["message"][64:]
        expect("sub palette", cpu.mem_read(0x05000400, len(sub)) == sub, True)
        expect("main palette", cpu.mem_read(0x05000000, 96) == palettes["select_p02"], True)
        tile = int.from_bytes(cpu.mem_read(0x0620E000 + 2 * (15 * 32 + 17), 2), "little")
        expect("mess_w cell", tile, 0x3023 if edited else 0x3011)
        pixel = cpu.mem_read(0x06208000 + 32 * (tile & 1023), 1)[0] & 15
        expect("first pixel", pixel, 2 if edited else 0)
        expect("bank 3 color 2", m.word(0x05000464) & 0xFFFF, 0x001F if edited else 0x1902)
