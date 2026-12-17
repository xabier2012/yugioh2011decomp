"""Replay the first live response window between phase selection and action 8."""

import struct
from contextlib import contextmanager

import bgmap
import ntbg
from check_draw_icon import LANGUAGES
from check_shift import check
from check_turn_display import INPUT, localized_files
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
)

LAYOUT = "func_ov003_02156b90"
BORDER = "func_ov003_02155ce0"
CONTROLS = "func_ov003_0217a148"
TRANSFER = "func_02083800"


def prompt_parts(cards, letter):
    """Derive the expected reads from consecutive offsets, including alignment padding."""
    index = cards[f"dlg_indx_{letter}.bin"]
    text = cards[f"dlg_text_{letter}.bin"]
    parts, lines = [], []
    for key in (204, 206):
        start, end = struct.unpack_from("<II", index, 4 * key)
        if not 0 <= start < end <= len(text) or text[end - 1]:
            raise SystemExit(f"invalid dialogue range {letter}/{key}")
        parts.append(("bin2/DLG_Indx_#.bin", 4 * key, index[4 * key:4 * key + 8]))
        parts.append(("bin2/DLG_Text_#.bin", start, text[start:end]))
        lines.append(text[start:end].split(b"\0", 1)[0])
    return parts, b"\n".join(lines) + b"\0"


def answer_maps(files, letter):
    maps = []
    for i, choice in enumerate(("yes", "no")):
        path = f"/duel2d/dlg_btn#_{choice}_2011.LZ5bg"
        localized = path.lower().replace("#", letter)
        if letter == "k":
            if localized in files:
                raise SystemExit("unexpected Korean response button")
            localized = path.lower().replace("#", "e")
        packed = files[localized]
        raw = ntbg.decode(packed)
        if max(len(raw), len(packed)) > 0x4000:
            raise SystemExit(f"oversized response button {localized}")
        maps.append((path, packed, raw, 0x023B0000 + i * 0x4000))
    return maps


class ResponseWindow:
    def __init__(self, buttons, cards, files, events):
        self.buttons = buttons
        self.cards = cards
        self.files = files
        self.events = events
        self.active = False
        self.owner = buttons.addresses["data_ov003_022952e4"]

    def read(self, path, dest, offset, length):
        cpu = self.buttons.cpu
        name = bytes(cpu.mem_read(path, 32)).split(b"\0", 1)[0].decode("ascii").lower()
        if name.startswith("bin2/dlg_"):
            return  # Run File_ReadPart and the localized open for both dialogue files.
        if name != self.font or not 0 < length <= len(self.files[name]) - offset:
            raise SystemExit(f"unexpected response font read {name} at {offset} for {length} bytes")
        cpu.mem_write(dest, self.files[name][offset:offset + length])
        cpu.reg_write(UC_ARM_REG_R0, 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    @contextmanager
    def open(self, language, side):
        from check_lesson import dialogue_graphics

        buttons = self.buttons
        cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
        owner = self.owner
        letter = LANGUAGES[language]
        self.font = {0: "font/fw_r1212a.bin", 6: "lcfont/lc_kor12.bin"}.get(language, "font/fw_r1212l.bin")
        parts, message = prompt_parts(self.cards, letter)
        maps = answer_maps(self.files, letter)
        order = [LAYOUT, "Text_ReadDialog", "Text_ReadDialog", BORDER]
        order += ["File_Load", "Heap_Alloc", "Heap_Alloc", "Display_LoadGraphics", TRANSFER] * 2 + [CONTROLS]
        calls = []
        releases = []
        offsets = (0xBA40, 0xC040)
        cpu.reg_write(UC_ARM_REG_R0, language)
        buttons.call(addr["func_02003468"] | 1)

        def observe(uc, pc, size, name):
            if len(calls) >= len(order) or name != order[len(calls)]:
                raise SystemExit(f"unexpected response operation {name} after {calls}")
            calls.append(name)
            a, b, c = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            if name in (LAYOUT, BORDER):
                check("response owner", a, owner)
                check("response layout or border", b, 1 if name == LAYOUT else 10)
                return
            if name == "Text_ReadDialog":
                check("dialogue ID", a, 204 if len(calls) == 2 else 206)
                return
            i = calls.count("File_Load") - 1
            path, packed, raw, member = maps[i]
            result = 0
            if name == "File_Load":
                if uc.mem_read(a, len(path) + 1) != path.encode() + b"\0" or (b, c) != (4, 0):
                    raise SystemExit(f"expected response button {path}")
                return
            if name == "Heap_Alloc":
                output = calls.count(name) % 2
                check("button allocation", a, len(raw) if output else len(packed))
                result = member if output else INPUT
            elif name == "Display_LoadGraphics":
                check("response graphic", word(a), member)
                check("response tile base", word(a + 12), offsets[i])
                check("response layer", word(a + 20) & 15, 3)
                return
            elif name == TRANSFER:
                start = bgmap.layout(raw).tile_start
                check("response tiles", a, member + start)
                check("response destination", b, offsets[i])
                check("response size", c, 0x600)
                if uc.mem_read(a, c) != raw[start:start + c]:
                    raise SystemExit("wrong answer tiles")
                releases.extend((("buffer", INPUT), ("buffer", member)))
            elif name == CONTROLS:
                check("response control", a, addr["data_ov003_02296df8"])
                check("response notification", b, 1)
            uc.reg_write(UC_ARM_REG_R0, result)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        self.active = True
        try:
            with (
                dialogue_graphics(cpu, addr, word, self.files, self.events, 10, order, observe),
                localized_files(buttons, maps, language, parts=parts, fallback=letter == "k"),
            ):
                yield
        finally:
            self.active = False
        if calls != order or self.events != releases:
            raise SystemExit(f"response operations {calls}, releases {self.events}")
        self.events.clear()
        query = addr["data_ov003_0229dd94"]
        fields = struct.unpack("<8I", cpu.mem_read(query + 0x2C, 32))
        if fields != (3, side, 0, 3, 0x100000CC, 0x20000000, 0x100000CE, 0):
            raise SystemExit(f"unexpected field check prompt {fields}")
        check("response side", word(query + 0x74), side)
        if cpu.mem_read(addr["sComposedText"], len(message)) != message:
            raise SystemExit(f"incorrect response dialogue for {letter}")
        check("response active", word(owner), 1)
        check("response type", word(owner + 4), 3)
        check("response height", word(addr["data_020b2534"] + 0x10), 27 if letter == "k" else 25)
        check("response rows", word(owner + 0x38), 6)
        check("response slots", word(owner + 0x26C), 2)
        for i, offset in enumerate(offsets):
            slot = owner + 0x270 + 0x2C * i
            fields = struct.unpack("<8I", cpu.mem_read(slot, 32))
            if fields != (1, 0, 4 + 2 * i, 10 + 8 * i, 6, offset, 0, 1 - i):
                raise SystemExit(f"response button {i} fields {fields}")

    def decline(self, calls):
        """Supply the open and closed fade endpoints and the outer frame countdown."""
        buttons = self.buttons
        cpu, addr, word, store = buttons.cpu, buttons.addresses, buttons.word, buttons.store
        keys = addr["gDuelSetup"] + 0x50
        saved = bytes(cpu.mem_read(keys, 8))
        delay = addr["data_ov003_022943f8"] + 0x124
        window = self.owner
        check("dialogue delay", word(delay), 8)
        check("initial opacity", word(window + 0x40), 0)
        store(window + 0x40, 16)
        store(window + 0x50, 0)
        store(delay, 0)
        restored = []
        answers = []
        answer = addr["data_ov003_0229dd94"] + 0x34

        def record(uc, access, location, size, value, unused):
            check("field check answer address", location, answer)
            answers.append((size, value))

        def restore(uc, pc, size, unused):
            restored.append(uc.reg_read(UC_ARM_REG_LR))
            uc.reg_write(UC_ARM_REG_PC, restored[-1])

        pc = addr["func_ov003_021467f0"]
        hook = cpu.hook_add(UC_HOOK_CODE, restore, begin=pc, end=pc)
        watch = cpu.hook_add(UC_HOOK_MEM_WRITE, record, begin=answer, end=answer + 3)
        try:
            for tick in range(1, 18):
                store(keys, 2 << 16 if tick == 1 else 2 if tick == 2 else 0)
                store(keys + 4, 2 if tick == 1 else 0)
                calls.clear()
                cpu.reg_write(UC_ARM_REG_R0, window)
                buttons.call(addr["func_ov003_02159f1c"])
                if calls != ([("sound", 74, 0xFFFFFFFF, 0, 1)] if tick == 1 else []):
                    raise SystemExit(f"response B input at {tick}: {calls}")
                if tick <= 16:
                    check("No selected", word(window + 0x14), 1)
                    check("No animation", word(window + 0x2B4), tick)
                    check("close requested", word(window + 0x4C), int(tick == 16))
                    check("selection delay", word(delay), 17 - tick if tick < 16 else 8)
                    store(delay, word(delay) - 1)
                if answers != ([(4, 0)] if tick >= 16 else []):
                    raise SystemExit(f"field check answer at {tick}: {answers}")
                if tick == 16:
                    store(window + 0x40, 0)
            check("response closed", word(window), 0)
            check("background restores", len(restored), 1)
            store(delay, 0)
        finally:
            cpu.hook_del(watch)
            cpu.hook_del(hook)
            cpu.mem_write(keys, saved)
