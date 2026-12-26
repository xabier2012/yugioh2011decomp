"""Follow the exchange result from overlay 8 through the field reward, save and restart."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import fw_font
import lcfont
import pac
from check_display_cells import ARGS, expect
from check_exchange_menu import COLLECTION_SIZE, FADE, FILES, Trade
from check_exchange_offer import INDEX, NAMES, SORT, OfferMenu, edited_header
from check_exchange_save import ExchangeSave
from check_field_graphics import FieldGraphics, edited_field
from check_field_reward import FieldReward, edited_dialogue
from check_map_models import math_result
from check_shift import overlays
from unicorn import UC_HOOK_MEM_READ
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

MENU = "func_ov008_0215096c"
FIELD = "func_ov031_0215f568"
# Keep the stage table, screen reset, manager allocations and step initialization live.
SKIP_INIT = (
    "NNS_G3dInit", "G3X_InitMtxStack", "func_ov031_0215f3b8",
)


class ReturnMenu(OfferMenu):
    in_field = False

    def hook(self, cpu, pc, size, name):
        # The menu supplies font slices. In the field let File_ReadPart run
        # through the same PAC reader as all the complete file loads.
        if not self.in_field:
            super().hook(cpu, pc, size, name)

    def check_payment(self, trade):
        expect("pending CID", self.cpu.mem_read(self.variable, 2), trade.variable)
        expect("paid collection", self.cpu.mem_read(self.collection, COLLECTION_SIZE) == trade.paid, True)

    def prepare_exit(self, enabled):
        addr = self.addr
        overlay = addr["gOverlayState"]
        self.store(addr["data_020b908c"] + 0xAC, 8 | int(enabled) << 16)
        self.store(overlay, 7, 8)
        self.store(addr["gOverlayContext"], self.word(overlay + 0x2C))
        self.store(addr["gFileSettings"] + 4, 0)
        for offset, value in ((0x10, 1), (0x14, 8), (0x1C, 1), (0x34, 1), (0x48, 1)):
            self.store(overlay + offset, value)
        self.call("Overlay_SetCallback", addr[MENU])

    def leave(self, trade, enabled):
        cpu, addr = self.cpu, self.addr
        outer = addr["data_ov008_021fd138"]
        side = addr["data_ov008_0221cbb4"]
        overlay = addr["gOverlayState"]
        self.store(FADE + 0xDC, -1)
        self.store(outer, 4, 119, 0, 9)
        expect("panel exit requested", self.word(side + 0x34), 1)
        self.store(side, 1, 16)
        self.prepare_exit(enabled)
        # The replay supplies these seven tables in fixed RAM.
        tables = [0x02280000, 0x02290000, FILES + 0x1000, FILES + 0x20000, INDEX, NAMES, SORT]
        released = []

        def free(uc, pc, size, name):
            ptr = uc.reg_read(ARGS[0])
            if ptr in tables:
                released.append(ptr)
                uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        release = self.watch("Heap_Free", free)
        cpu.ctl_flush_tb()
        states = [(4, 119, 9), (3, 0, 9), (1, 0, 1), (5, 0, 1)]
        for stage, counter, flag in states:
            expect("menu tick", self.call_entry(self.word(addr["gGameState"]), limit=3000000), 0)
            expect("outer menu", self.words(outer, 0, 4, 12), (stage, counter, flag))
            expect("panel state", self.words(side, 0, 4), (2, 1))
            self.check_payment(trade)
            if stage != 5:
                expect("no early request", self.words(overlay, 0, 4, 0x20, 0x24), (7, 8, 0, 0))
        cpu.hook_del(release)
        expect("released menu tables", released, tables)
        request = (31, 28, 1, addr[FIELD]) if enabled else (7, 8, 0, 0)
        expect("return request", self.words(overlay, 0, 4, 0x20, 0x24), request)
        if enabled:
            expect("previous menu", self.word(addr["gOverlayContext"] + 4), 7)
        else:
            expect("end of menu table", self.call_entry(addr[MENU]), 1)
            self.call("Overlay_ApplyTransition")
            expect("unchanged callback", self.word(addr["gGameState"]), addr[MENU])
            self.check_payment(trade)

    def transfer(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "FS_LoadOverlayInfo":
            self.io.append(("info", b, c))
            cpu.mem_write(a, struct.pack("<4I", *self.table[f"ov{c:03}"][:4]))
        elif name == "func_02036d28":
            self.io.append(("load", a))
            module = f"ov{a:03}"
            start, length, bss = self.table[module][1:4]
            image = (self.root / f"build/arm9_{module}.bin").read_bytes()
            expect(module + " length", len(image), length)
            cpu.mem_write(start, image + bytes(bss))
            cpu.ctl_remove_cache(start, start + length + bss)
        elif name == "FS_UnloadOverlay":
            self.io.append(("unload", a, b))
        elif name == "FS_SetDefaultDMA":
            self.io.append(("dma", a))
        else:
            self.io.append((name,))
        cpu.reg_write(ARGS[0], 1)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def enter(self, root, table, trade, files, edited, save, *, saved=None):
        self.root, self.table, self.io = root, table, []
        cpu, addr = self.cpu, self.addr
        # Overlay 31 reuses menu addresses even in the middle of functions.
        for handle in self.menu_hooks:
            cpu.hook_del(handle)
        self.in_field = True
        state = addr["gOverlayState"]
        self.store(0x02FFFDC4, 0x02390000)  # Main arena high.
        for name in ("Overlay_Clear41Callbacks", "FS_LoadOverlayInfo", "FS_UnloadOverlay",
                     "func_02036d28", "FS_SetDefaultDMA", "DC_StoreAll"):
            self.watch(name, self.transfer)
        self.call("Overlay_ApplyTransition", limit=500000)
        expect("load order", self.io, [
            ("Overlay_Clear41Callbacks",), ("unload", 0, 41), ("info", 0, 31), ("info", 0, 47),
            ("unload", 0, 1), ("unload", 0, 8), ("dma", 2), ("load", 31), ("dma", 2),
            ("load", 28), ("DC_StoreAll",),
        ])
        expect("loaded IDs", self.words(state, 0x10, 0x14, 0x1C, 0x20, 0x24, 0x48), (31, 28, 1, 0, 0, 0))
        heap = sum(table["ov031"][1:4])
        expect("new field heap", (self.word(state + 0x2C), self.word(addr["gOverlayContext"])), (heap, heap))
        expect("field callback", self.word(addr["gGameState"]), addr[FIELD])
        self.check_payment(trade)
        self.io.clear()
        cpu.mem_map(0x06800000, 0xA4000)
        cpu.mem_map(0x027E0000, 0x4000)
        for name in SKIP_INIT:
            self.watch(name, self.transfer)
        for port in (0x040002B4, 0x040002A0):
            cpu.hook_add(UC_HOOK_MEM_READ, math_result, begin=port, end=port)
        cpu.mem_write(0x04000130, b"\xff\x03")  # Released buttons, active low.
        cpu.mem_write(0x02FFFFA8, b"\x00\x2c")
        graphics = FieldGraphics(self, files)
        expect("field tick", self.call_entry(self.word(addr["gGameState"]), limit=3000000), 0)
        expect("field initialization", self.io, [(name,) for name in SKIP_INIT])
        expect("field stage", self.word(addr["gDuelSetup"] + 0x64), 1)
        managers = self.words(addr["data_ov031_021982f0"], 4, 0)
        scene, step = self.words(addr["data_ov031_021982f8"], 4, 8)
        expect("field allocations", [self.word(p - 12) for p in (*managers, scene, step)], [1600, 1600, 420, 8])
        expect("first field step", self.word(step), 2)
        self.check_payment(trade)
        field = self.word(addr["data_ov031_021bcb24"])
        expect("field context", self.word(field - 12), 420)
        blocks = {*managers, scene, field, step}
        for context in (scene, field):
            sizes = ((100, 0x664), (100, 0x64), (300, 0x20), (100, 0x18))
            for pool, (count, stride) in zip(self.words(context, 0x2C, 0x30, 0x34, 0x38), sizes):
                first = self.word(pool + 4)
                expect("pool size", self.word(pool), count)
                expect("array header", self.words(first, -8, -4), (stride, count))
                blocks.update((pool, first - 8))
        expect("distinct managers, step, contexts and pool blocks", len(blocks), 21)
        expect("live field allocations", self.word(state + 0x28), 27)
        expect("shared allocator and callback", self.words(addr["data_ov028_0215c650"], 0, 4),
               (field + 0x1C, addr["func_ov031_021681b4"]))
        graphics.verify(edited)
        expect("VRAM banks", cpu.mem_read(0x04000240, 10).hex(), "838b8484838281008283")

        # Step 2 loads overlay 47 and installs the initial view before requesting the map.
        self.io.clear()

        def view(uc, pc, size, name):
            expect("temporary overlay", self.io, [("load", 47)])
            expect("field parameters", self.words(field, 0x50, 0x54, 0x58), (0x19A, 0x3E8000, 0x1000))
            expect("step 2 pending", self.word(step), 2)
            self.check_payment(trade)
            views.append(pc)

        views = []
        self.watch("func_ov031_0216b9d8", view)
        for name in ("func_02034df4", "Sound_Update", "OS_WaitVBlankIntr"):
            self.watch(name, self.transfer)
        save.watch_restore(saved)
        reward = FieldReward(self, graphics, trade)
        cpu.ctl_flush_tb()
        expect("map load", self.call_entry(addr[FIELD], limit=40000000), 0)
        expect("initial view", views, [addr["func_ov031_0216b9d8"]])
        expect("temporary overlay lifetime", [e for e in self.io if e[0] in ("load", "unload")],
               [("load", 47), ("unload", 0, 47)])
        expect("map ready", self.word(step), 3)
        self.check_payment(trade)
        collection = reward.play(edited)
        return save.verify(reward, collection)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--melonds", type=Path, help="resume the stock English save in standalone Windows melonDS 1.1")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    cards = dict(pac.parse_pac(files["Data_arc_pac/bin2.pac"]))
    fonts = tuple(dict(pac.parse_pac(files[path])) for path in (fw_font.ARCHIVE, lcfont.ARCHIVE))
    limits = dict(pac.parse_pac(files["Data_arc_pac/bin.pac"]))["limit201009.bin"]
    edited_cards = edited_header(cards)
    changed = edited_dialogue(edited_field(files))
    for root in args.links:
        table = overlays((root / "yugioh2011_eur.nds").read_bytes())
        cases = (("j", False, files), ("j", True, files), ("e", True, files),
                 ("g", True, files), ("e", True, changed))
        for lang, enabled, source in cases:
            # Seed before entering the menu. Movement and the extra rejected offer
            # consume frames before the draw, as does releasing the touch screen.
            menu_cards = edited_cards if source is changed else cards
            seed = {"j": 2163 if enabled else 5566, "e": 6048, "g": 940}[lang]
            old = 0x2098 if lang == "e" else 0x2044
            inputs = root, menu_cards, fonts, lang, old, seed
            menu = ReturnMenu(*inputs, empty=lang == "g")
            # Keep the story path and both exchange flags live from before the prompt.
            menu.cpu.mem_write(menu.addr["gStorySave"] + 4, b"data/car02.ws\0")
            for key in (0x272E, 0x2730):
                menu.call("Save_SetVariable", key, 1)
            with ExitStack() as hooks:
                if enabled:
                    save = ExchangeSave(menu, hooks)
                    save.seed()
                menu.calls.clear()
                menu.choose(menu_cards, limits, reject_second=not enabled, edited=source is changed)
                menu.open()
                draw, cid = {"j": (3420, 0x2098), "e": (3344, 0x2044), "g": (None, 0)}[lang]
                if lang == "e":
                    menu.tick(touch=(92, 120, True))
                    menu.tick(touch=(92, 120, False), draw=draw)
                else:
                    menu.tick(1, draw=draw)
                trade = menu.close(0, [0x4A], cid)
                menu.leave(trade, enabled)
                if not enabled:
                    continue
                collection, saved = menu.enter(root, table, trade, source, source is changed, save)

            # Exercise the normal load on a fresh machine, then request the field
            # directly. The title menu and its Continue selection are outside this replay.
            fresh = ReturnMenu(*inputs, empty=lang == "g")
            with ExitStack() as hooks:
                reader = ExchangeSave(fresh, hooks)
                reader.reload(save, collection, saved)
                fresh.prepare_exit(True)
                fresh.call("Overlay_RequestTransition", 31, 28, fresh.addr[FIELD])
                cleared = Trade(bytes(2), collection, collection)
                fresh.enter(root, table, cleared, source, source is changed, reader, saved=saved)
                expect("cartridge after restart", reader.backup == save.backup, True)
            if args.melonds and lang == "e" and source is files:
                from check_melonds_exchange import check_exchange

                check_exchange(args.melonds, root, save.backup, collection, saved)
        print(f"{root} OK: 5 sorted collections, 4 offers, 1 cancellation, 1 rejected second offer, "
              "1 edited header, 5 menu exits, 1 disabled return, 8 field transitions, 8 field starts, "
              "64 model pools, 72 RPG2D members, 2 edited screen loads, 8 overlay 47 loads, "
              "4 car02 returns, 3 grants, 1 empty list, 6 captions, 1 edited reply, 4 walks, "
              "4 declined saves, 4 field saves, 8 interrupted loads, 4 retries, 4 normal loads, "
              "4 car02 restarts, 80 actors, 28 models, 4 more refusals, no duplicate grants")


if __name__ == "__main__":
    main()
