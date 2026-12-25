"""Follow the live field dispatcher from car02 startup through the exchange reward."""

import json
import struct

import lz
import message_text
import pac
import rpg_text
import rpg_ws
from check_display_cells import ARGS, expect
from check_exchange_menu import COLLECTION_SIZE, FLAGS, VARIABLE
from check_reward_exit import verify_trade_save
from check_story_dialogue import message
from check_story_rewards import CARDS
from check_story_save import STORY_SIZE

REPLY = "Let's trade again!"
KEYS = (VARIABLE, 0x272E, 0x2730)


def edited_dialogue(files):
    """Shorten car02 row 10 and check the rebuilt index and text archives in both directions."""
    paths = [f"Data_arc_pac/{folder}.pac" for folder in (rpg_text.INDEX, rpg_text.TEXT)]
    names = ("car02_idx_e.bin", "car02_txt_e.bin")
    originals = [files[p] for p in paths]

    def pair(archives):
        return [dict(pac.parse_pac(data))[name] for data, name in zip(archives, names)]

    def write(archives, rows):
        new = rpg_text.build_files("e", pair(archives)[0], rows)
        return [pac.pack_pac([(key, value if key == name else raw) for key, raw in pac.parse_pac(data)])
                for data, name, value in zip(archives, names, new)]

    rows = message_text.export_lines("e", *pair(originals))
    changed = rows.copy()
    changed[10] = json.dumps({"id": 10, "text": REPLY})
    updated = write(originals, changed)
    expect("only car02 reply changed", message_text.export_lines("e", *pair(updated)) == changed, True)
    before, after = [message_text.offsets(pair(archives)[0]) for archives in (originals, updated)]
    expect("relocated text offsets", after, before[:11] + [offset - 16 for offset in before[11:]])
    expect("restored dialogue PACs", write(updated, rows) == originals, True)
    return {**files, **dict(zip(paths, updated))}


class FieldReward:
    def __init__(self, menu, graphics, trade):
        self.menu, self.graphics, self.trade = menu, graphics, trade
        self.cid = int.from_bytes(trade.variable, "little")
        self.state = menu.addr["data_ov031_021bcb24"]
        self.vm = menu.addr["data_ov031_02198304"]
        self.tick = -1
        self.entries = []
        self.reads = []
        self.grants = []
        self.commands = []
        for name in ("func_ov031_02162b4c", "func_ov031_02165678", "Card_AddCopies", "Save_GetVariable"):
            menu.watch(name, self.observe)

    def observe(self, cpu, pc, size, name):
        a, b = (cpu.reg_read(reg) for reg in ARGS[:2])
        if name == "func_ov031_02162b4c":
            if a != 0xFFFF:
                self.entries.append((self.tick, a))
        elif name == "Card_AddCopies":
            # The display command has already set the picture flag, before ownership changes.
            expected = bytearray(self.trade.paid)
            expected[FLAGS + CARDS[self.cid][0]] |= 2
            expect("picture before grant", cpu.mem_read(self.menu.collection, COLLECTION_SIZE) == expected, True)
            expect("CID before grant", cpu.mem_read(self.menu.variable, 2), self.trade.variable)
            self.grants.append((self.tick, a, b))
        elif name == "Save_GetVariable":
            if a == VARIABLE:
                self.menu.check_payment(self.trade)
                self.reads.append(self.tick)
        elif self.tick >= 0 and a in (0x556, 0x557, 0x882, 0x900):
            self.commands.append((a, *self.menu.words(b, 0, 4)))

    def check_map(self):
        m, paths = self.menu, self.graphics.paths
        scripts = self.graphics.pacs.members["RPG_SCRIPT_J"]
        expect("car02 loads", [p for p in paths if p.startswith("/RPG_SCRIPT_J/")],
               ["/RPG_SCRIPT_J/car02.LZmes"] * 4 + ["/RPG_SCRIPT_J/car02.LZws"] * 2)
        code, source, table = m.words(self.state, 0x6B0, 0x6B4, 0x6B8)
        # car02.lzmes has only an LZ header. The linked allocator rounds zero up to four.
        expect("empty message list", scripts["car02.lzmes"], b"\x10\0\0\0")
        expect("empty message allocation", (m.word(source - 12), table), (4, 0))
        payload = lz.decompress(scripts["car02.lzws"])
        expect("car02.lzws", m.cpu.mem_read(code, len(payload)) == payload, True)
        expect("VM code", m.word(self.vm + 0x30), code + 0x200)
        slots = m.addr["data_ov031_021bcb78"]
        for row in rpg_ws.registrations(rpg_ws.parse(scripts["car02.lzws"]).code):
            expect(f"slot {row.slot}", m.word(slots + 4 * row.slot), row.target)
        expect("map layers", [p for p in paths if p.startswith("/RPG3D_MAP/")],
               [f"/RPG3D_MAP/{stem}.LZnsbmd" for stem in ("car01", "sys_car01_wa", "sys_car01_fl", "sys_car01_lk")
                for _ in range(2)])
        expect("radar index", paths.count("/bin/rader_map.bin"), 1)
        expect("map opened", len(paths), 203)
        expect("field after load", m.word(self.state + 0x48), 7)

    def caption(self, index, edited):
        m, archives = self.menu, self.graphics.pacs
        group, row = (("system", 505), ("car02", 10))[index]
        text, _ = message(archives, m.lang, row, group)
        reads = [p for p in self.graphics.paths if p.startswith("RPG_SCRIPT_MES_")]
        expect("localized dialogue", reads[-4:], [
            path for stem in ("system", group) for path in
            (f"RPG_SCRIPT_MES_IDX/{stem}_Idx_{m.lang}.bin", f"RPG_SCRIPT_MES_TXT/{stem}_Txt_{m.lang}.bin")
        ])
        body = m.addr["data_ov031_021c9cac"]
        expect("caption body", m.cpu.mem_read(body, len(text) + 1), text + b"\0")
        if index == 1:
            if edited:
                expect("edited reply", text, REPLY.encode("ascii"))
            return
        cards = archives.members["bin2"]
        start, _, end = struct.unpack_from("<3I", cards[f"card_indx_{m.lang}.bin"], 8 * CARDS[self.cid][0])
        name = cards[f"card_name_{m.lang}.bin"][start:end].rstrip(b"\0")
        expect("card insertion", b"\\Nd00" in text and bool(name), True)
        expect("card name", m.cpu.mem_read(m.addr["data_ov031_021c9bac"], len(name) + 1), name + b"\0")

    def play(self, edited):
        m, cid = self.menu, self.cid
        cpu, addr = m.cpu, m.addr
        self.check_map()
        captions = 0
        # The field polls KEYINPUT itself. Only press A on a waiting page.
        for tick in range(600):
            self.tick = tick
            waiting = m.words(self.state, 0xC8, 0x3DC) == (14, 2)
            if waiting:
                expect("expected a caption", bool(cid) and captions < 2, True)
                self.caption(captions, edited)
                captions += 1
            cpu.mem_write(0x04000130, struct.pack("<H", 0x3FE if waiting else 0x3FF))
            expect("field tick", m.call_entry(m.word(addr["gGameState"]), limit=4000000), 0)
            if tick < 20:
                expect("field countdown", m.word(self.state + 0x48), 7 if tick < 19 else 8)
            elif m.word(self.vm + 0x14) == 0:
                break
        else:
            raise SystemExit("car02 did not finish")
        expect("dispatch after countdown", self.entries, [(-1, 0), (-1, 0x43F1), (20, 0x47ED)])
        expect("pending CID reads", self.reads, [20, 20] if cid else [20])
        expect("single grant", self.grants, [(193, cid, 1)] if cid else [])
        expect("confirmed captions", captions, 2 if cid else 0)
        expect("display, grant, dialogue and cleanup", self.commands, [
            (0x556, 1, cid), (0x557, cid, 1), (0x882, 0xFFFF812C, 505), (0x882, 47, 10),
            *((0x900, key, 0) for key in KEYS),
        ] if cid else [])
        expect("script return", (m.word(self.vm + 0x48) & 0xFFFF, m.word(self.state + 0xC8)), (0x19, 0))
        expect("CID and neighbors", cpu.mem_read(m.variable - 2, 6), struct.pack("<3H", 7, 0, 8))
        expect("exchange flags", [m.call("Save_GetVariable", key) for key in KEYS[1:]], [int(not cid)] * 2)
        expected = bytearray(self.trade.paid)
        if cid:
            index = CARDS[cid][0]
            expected[index // 2] += 1
            expected[FLAGS + index] = 0x23 if cid == 0x2044 else 0x2B
        collection = bytes(cpu.mem_read(m.collection, COLLECTION_SIZE))
        expect("post-reward collection", collection == expected, True)
        story = bytes(cpu.mem_read(addr["gStorySave"], STORY_SIZE))
        verify_trade_save(m.root, self.trade, collection, story, cid)
