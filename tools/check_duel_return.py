"""Follow the callbacks installed by the duel cleanup replay in check_duel_cleanup.py."""

import struct

import lz
from check_display_cells import ARGS, RETURN, STACK, expect
from check_font_loads import FW
from check_lesson import overlay
from check_pac_io import PacArchives
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP


class ReturnPath:
    def __init__(self, machine, archives, language):
        self.m = machine
        self.cpu = machine.cpu
        self.language = language
        self.io = []
        self.paths = []
        self.loads = []
        self.cpu.mem_map(0x07000000, 0x1000)
        self.cpu.mem_map(0x06800000, 0xA4000)
        self.cpu.mem_write(machine.addr["gTouch"], b"\xA5" * 60)
        folders = ["bin2", "card", "font"]
        prompt = not machine.word(machine.overlay + 0x20)
        if prompt:
            folders.extend(("LCFont", "ReplaySave", "SavedataMenu"))
        if prompt or machine.phase in (17, 19):
            folders.extend(("duel2d", "MenuCommon"))
        if (prompt and machine.mode == 1) or machine.phase in (17, 19):
            folders.extend(("Record", "Closet", "FreeDuel", "Common"))
        self.pacs = PacArchives(machine, archives, folders)
        self.members = {folder.lower(): data for folder, data in self.pacs.members.items()}
        for name in ("TP_Init", "DC_FlushRange", "DC_StoreRange", "RomFile_Open", "RomFile_Read", "Card_LoadAll"):
            self.hook(name, self.read)

    def hook(self, name, handler):
        pc = self.m.addr[name]
        return self.cpu.hook_add(UC_HOOK_CODE, handler, name, begin=pc, end=pc)

    def read(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "Card_LoadAll":
            self.loads.append(a)
            return
        if name == "RomFile_Open":
            self.paths.append(bytes(cpu.mem_read(b, 80)).split(b"\0", 1)[0].decode("ascii"))
            return
        if name == "RomFile_Read":
            path = self.paths[-1]
            folder, member = path.lstrip("/").rsplit("/", 1)
            raw = self.members[folder.lower()][member.lower()]
            _, data = self.pacs.read(cpu, a, path, raw, c)
            cpu.mem_write(b, data)
            cpu.reg_write(ARGS[0], c)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def start_log(self):
        m, addr = self.m, self.m.addr
        table = addr["data_ov003_0228fa80"]
        expected = [addr[overlay(a)] for a in (0x02146DFC, 0x02147050, 0x021477E0, 0x021485FC)]
        expect("log dispatch", [m.word(table + i * 4) for i in range(5)], [*expected, 0])
        expect("first stage", m.word(m.config + 0x64), 0)
        expect("log callback result", m.call_entry(m.word(m.game), limit=4000000), 0)
        expect("next log stage", m.word(m.config + 0x64), 1)
        expect("log callback", m.word(m.game), addr[overlay(0x02148628)])
        expect("log VBlank", m.word(m.game + 4), addr[overlay(0x021425D8)])
        expect("log font", self.paths, ["/LCFont/LC08.LZbin"])
        sheet = m.word(addr["gFontSheets"] + 44)
        prefix = lz.decompress(self.pacs.members["LCFont"]["lc08.lzbin"])[:4096]
        expect("prefix size", m.word(sheet - 12), len(prefix))
        expect("LC08 bytes", self.cpu.mem_read(sheet, len(prefix)) == prefix, True)
        expect("prefix group", m.call("NNS_FndGetGroupIDForMBlockExpHeap", sheet), 2)
        expect("log language", m.word(addr["gTextState"] + 36), self.language)
        expect("log single byte", m.word(addr["gTextState"] + 8), int(self.language not in (0, 6)))
        expect("log touch reset", self.cpu.mem_read(addr["gTouch"], 60), bytes(60))
        expect("log card files", m.word(addr["sCardDb"] + 16), addr["data_ov003_02294408"])
        expect("log allocations", m.word(m.overlay + 0x28), 2)

    def transfer(self, cpu, pc, size, name):
        a, b = (cpu.reg_read(reg) for reg in ARGS[:2])
        if name == "func_02036d28":
            self.io.append(("load", a))
            module = f"ov{a:03}"
            start, length, bss = self.table[module][1:4]
            data = (self.root / f"build/arm9_{module}.bin").read_bytes()
            expect(module + " image size", len(data), length)
            cpu.mem_write(start, data + bytes(bss))
            # The old overlay 3 code and the incoming pair share addresses.
            cpu.ctl_remove_cache(start, start + length + bss)
        elif name == "FS_UnloadOverlay":
            self.io.append(("unload", a, b))
        elif name == "FS_SetDefaultDMA":
            self.io.append(("dma", a))
        elif name == "DC_StoreAll":
            self.io.append(("store",))
        else:
            raise SystemExit(f"unexpected heap reconfiguration at {name}")
        cpu.reg_write(ARGS[0], 1)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def install(self, root, table, second):
        m, state = self.m, self.m.overlay
        self.root, self.table = root, table
        m.remove_frame_hooks()
        for name in ("FS_LoadOverlayInfo", "FS_UnloadOverlay", "func_02036d28", "FS_SetDefaultDMA",
                     "DC_StoreAll", "NNS_FndDestroyExpHeap"):
            self.hook(name, self.transfer)
        # Reproduce the loaded IDs and normal heap policy after request (2, -1).
        heap = m.word(state + 0x2C)
        m.store(m.addr["gFileSettings"] + 4, 0)
        m.store(m.addr["gOverlayContext"], heap)
        for offset, value in ((0x10, 3), (0x14, -1), (0x1C, 1), (0x34, 1), (0x48, 1)):
            m.store(state + offset, value)
        self.transition(second, (3,))

    def transition(self, second, outgoing):
        """Use the installed loader hooks again between the manager, list and duel."""
        m, state = self.m, self.m.overlay
        self.second = second
        self.io.clear()
        self.loads.clear()
        self.paths.clear()
        heap = m.word(state + 0x2C)
        callback = m.word(state + 0x24)
        first = 3 if second == -1 else (1 if second else 6)
        # The space warning still owns the group 2 LC08 prefix at this point.
        releases = [m.word(m.addr["gFontSheets"] + 44)] if second == 43 and outgoing == (3,) else []
        m.stage3.clear()
        m.call("Overlay_ApplyTransition", limit=500000)
        expect("transition", m.stage3, ["Heap_FreeTransitionGroups", *releases, "Overlay_ClearVBlankCallback",
                                        "Overlay_SetCallback"])
        unloads = [("unload", 0, module) for module in outgoing]
        loads = [("dma", 2), ("load", first)]
        if second != -1:
            loads.extend([("dma", 2), ("load", second)])
        expect("load order", self.io, [*unloads, *loads, ("store",)])
        expect("loaded IDs", [m.word(state + i) for i in (0x10, 0x14, 0x1C, 0x20, 0x24)],
               [first, second & 0xFFFFFFFF, 1, 0, 0])
        expect("same heap", m.word(state + 0x2C), heap)
        expect("survivor", (m.word(heap + 0x2C), m.word(heap + 0x30)), (m.held - 16,) * 2)
        expect("installed callback", m.word(m.game), callback)
        expect("reset counters", self.cpu.mem_read(m.config + 0x64, 16), bytes(16))

    def load_text(self, screen=None):
        """Check the card, GAME and font loads in the installed callback."""
        second = self.second
        m, addr = self.m, self.m.addr
        cpu = m.cpu
        cpu.ctl_flush_tb()
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.emu_start(m.word(m.game), addr["GameText_Load"], count=2000000)
        expect("next loader", cpu.reg_read(UC_ARM_REG_PC), addr["GameText_Load"])
        expect("text language", cpu.reg_read(ARGS[0]), self.language)
        expect("card language", self.loads, [self.language])
        if second:
            files = addr["data_ov046_02150d0c"] if second == 46 else addr["data_ov043_02150b04"] + 0x14
            if second == 43:
                expect("management context", m.word(addr["data_ov043_02150b00"]), addr["data_ov043_02150b5c"])
                expect("initial brightness", [m.word(port) & 0xFFFF for port in (0x0400006C, 0x0400106C)],
                       [0x8010, 0x8010])
            expect("touch reset", cpu.mem_read(addr["gTouch"], 60), bytes(60))
        elif m.mode == 2:
            files = addr["data_ov006_02259250"]
            obj = m.word(addr["data_ov006_02259244"] + 4)
            expect("mode 2 object", (m.word(obj - 12), m.word(obj)), (0x1524, addr["data_ov006_021d257c"]))
            expect("mode 2 tag", cpu.mem_read(m.game + 0x1C11, 1), b"\x02")
        else:
            files = addr["data_ov006_02257308"]
            obj = m.word(addr["data_ov006_021d4c80"] + (4 if m.mode == 1 else 0x20))
            expect("link object", (m.word(obj - 12), m.word(obj)), (0x20C0, addr["data_ov006_021d0de8"]))
            expect("mode 3 flag", cpu.mem_read(obj + 0x20B6, 3), bytes((m.mode == 3, 0, 0)))
        expect("card files", m.word(addr["sCardDb"] + 16), files)
        expect("stored language", m.word(files), self.language)
        suffix = LANGUAGES[self.language]
        paths = ["bin2/CARD_Prop.bin", "bin2/CARD_IntID.bin", "card/CARD_5bg24x32_idx.bin",
                 f"bin2/CARD_Indx_{suffix}.bin", f"bin2/CARD_Name_{suffix}.bin", f"bin2/CARD_Sort_{suffix}.bin",
                 f"bin2/DLG_Indx_{suffix}.bin", f"bin2/DLG_Text_{suffix}.bin"]
        expect("localized card files", self.paths, paths)
        buffers = []
        for path in paths:
            folder, member = path.split("/")
            buffers.append(self.pacs.members[folder][member.lower()])
        # Card_LoadDialogTexts takes entries 500 through 579, including the end offset.
        index = buffers[6] = buffers[6][500 * 4:580 * 4]
        buffers[7] = buffers[7][int.from_bytes(index[:4], "little"):int.from_bytes(index[-4:], "little")]
        for offset, expected, path in zip((0x38, 0x3C, 0x30, 8, 4, 12, 0x14, 0x18), buffers, paths):
            ptr = m.word(files + offset)
            expect(path, cpu.mem_read(ptr, len(expected)) == expected, True)

        # Font_Reset also ran on the way out. Re-translate with that entry as the stop address.
        cpu.ctl_flush_tb()
        cpu.emu_start(addr["GameText_Load"] | 1, addr["Font_Reset"], count=1000000)
        expect("after GAME load", cpu.reg_read(UC_ARM_REG_PC), addr["Font_Reset"])
        game_paths = [f"bin2/GAME_{name}_{suffix}.bin" for name in ("Indx", "Text")]
        expect("localized GAME files", self.paths, paths + game_paths)
        for offset, path in zip((0x1C, 0x20), game_paths):
            raw = self.members["bin2"][path.split("/")[1].lower()]
            ptr = m.word(files + offset)
            expect(path, cpu.mem_read(ptr, len(raw)) == raw, True)
        self.load_fonts()
        # Continue with the live stack before calling the lookup in isolation.
        if screen is not None:
            screen.open()
        reads = self.paths.copy()
        index, text = (m.word(files + offset) for offset in (0x1C, 0x20))
        expect("resident GAME row", m.call("GameText_Get", 1838), text + m.word(index + 1838 * 4))
        expect("no additional reads", self.paths, reads)
        if screen is not None:
            screen.choose()

    def load_fonts(self):
        m, cpu, addr = self.m, self.cpu, self.m.addr
        # The storage belongs to the incoming overlay. Its base can move
        # independently of the caller and the font table in main.
        buffer, capacity, mask = {
            0: ("data_ov006_021d54bc", 0x80000, 4),
            43: ("data_ov043_02152894", 0xD7000, 6),
            46: ("data_ov046_02151518", 0xD7000, 6),
        }[self.second]
        dest = addr[buffer]
        start = len(self.paths)
        cpu.ctl_flush_tb()
        cpu.emu_start(addr["Font_Reset"] | 1, addr["Font_LoadInto"], count=2000000)
        expect("font loader", cpu.reg_read(UC_ARM_REG_PC), addr["Font_LoadInto"])
        expect("caller buffer", tuple(cpu.reg_read(reg) for reg in ARGS[:3]), (mask, dest, capacity))
        expect("reset sheets", cpu.mem_read(addr["gFontSheets"], 96), bytes(96))
        cpu.ctl_flush_tb()
        cpu.emu_start(addr["Font_LoadInto"] | 1, addr["Font_SetLanguage"], count=15000000)
        expect("set language", cpu.reg_read(UC_ARM_REG_PC), addr["Font_SetLanguage"])
        expect("language argument", cpu.reg_read(ARGS[0]), self.language)
        expected = [0] * 24
        paths = []
        cursor = dest
        for slot in (1, 2):
            if not (mask & 1 << slot):
                continue
            for side, path in enumerate(FW[slot]):
                paths.extend([path, path])  # Existence check, then File_LoadInto.
                raw = self.members["font"][path.split("/")[-1]]
                expected[slot * 2 + side] = cursor
                expect(path, cpu.mem_read(cursor, len(raw)) == raw, True)
                cursor += (len(raw) + 3) & ~3
        expect("font capacity", cursor <= dest + capacity, True)
        expect("font paths", self.paths[start:], paths)
        expect("loaded sheets", struct.unpack("<24I", cpu.mem_read(addr["gFontSheets"], 96)), tuple(expected))
        resume = cpu.reg_read(UC_ARM_REG_LR)
        cpu.ctl_flush_tb()
        cpu.emu_start(addr["Font_SetLanguage"] | 1, resume, count=100)
        expect("language return", cpu.reg_read(UC_ARM_REG_PC), resume)
        expect("profile language", m.word(addr["gTextState"] + 36), self.language)
        expect("single byte", m.word(addr["gTextState"] + 8), int(self.language not in (0, 6)))
