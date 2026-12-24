"""Exercise field inspection, payment and summon prompts in overlay 3."""

import struct
from contextlib import contextmanager

import bgmap
import card_prop
import ntbg
from check_display_cells import RETURN, STACK
from check_draw_icon import LANGUAGES, LOADER, draw_scans, icon_load
from check_shift import check
from check_turn_display import INPUT, localized_files
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

LAYOUT = "func_ov003_02156b90"
BORDER = "func_ov003_02155ce0"
CONTROLS = "func_ov003_0217a148"
TRANSFER = "GX_LoadBG3Char"


def response_record(side, inspect):
    """A direct pass is two bytes. Inspecting first adds a Yes and a one-byte field exit."""
    flag = side << 7
    visit = bytes((8 | flag, 1, 6 | flag)) if inspect else b""
    return visit + bytes((8 | flag, 0))


def prompt_parts(cards, letter, messages):
    """Derive the expected reads from consecutive offsets, including alignment padding."""
    index = cards[f"dlg_indx_{letter}.bin"]
    text = cards[f"dlg_text_{letter}.bin"]
    parts, lines = [], []
    for key in messages:
        start, end = struct.unpack_from("<II", index, 4 * key)
        if not 0 <= start < end <= len(text) or text[end - 1]:
            raise SystemExit(f"invalid dialogue range {letter}/{key}")
        parts.append(("bin2/DLG_Indx_#.bin", 4 * key, index[4 * key:4 * key + 8]))
        parts.append(("bin2/DLG_Text_#.bin", start, text[start:end]))
        lines.append(text[start:end].split(b"\0", 1)[0])
    return parts, b"\n".join(lines) + b"\0"


def answer_maps(files, letter, position):
    maps = []
    for i, choice in enumerate(("yes", "no")):
        path = "/duel2d/dlg_btn_space_2011.LZ5bg" if position else f"/duel2d/dlg_btn#_{choice}_2011.LZ5bg"
        localized = path.lower().replace("#", letter)
        if letter == "k" and not position:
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
        if name.startswith(("bin2/dlg_", "bin2/card_")):
            return  # Run File_ReadPart and the localized open for text and names.
        if name != self.font or not 0 < length <= len(self.files[name]) - offset:
            raise SystemExit(f"unexpected response font read {name} at {offset} for {length} bytes")
        cpu.mem_write(dest, self.files[name][offset:offset + length])
        cpu.reg_write(UC_ARM_REG_R0, 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def check_draw_countdown(self):
        """Probe the suppressed prompt and run the last tick before it can open."""
        buttons = self.buttons
        cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
        state = addr["data_ov003_022943f8"]
        counter = addr["data_ov003_0229dc94"] + 0x134
        saved = word(counter)
        check("turn countdown", word(state + 0x12C), 10800)
        check("turn countdown initial value", word(state + 0x130), 10800)
        # Skip the intervening frames outside the phase update.
        for remaining in (10800, 11):
            if remaining == 11:
                buttons.store(state + 0x12C, remaining)
            buttons.store(counter, 0xA5)
            for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3),
                                  (self.owner, 3, 1, 0)):
                cpu.reg_write(reg, value)
            buttons.call(addr["func_ov003_02153e70"])
            check("delayed response", word(self.owner), 0)
            check("suppressed prompt resets counter", word(counter), 0)
            check("unchanged countdown", word(state + 0x12C), remaining)
        buttons.store(counter, saved)
        # The lesson starts with the clock disabled. The update at 0x02145FDC
        # takes no arguments and reads the active player's input state itself.
        tick = addr["func_ov003_02143268"]
        game = addr["gGameState"]
        query = addr["data_ov003_0229dd94"]
        viewer = word(addr["data_ov003_02299114"] + 4) & 1
        check("lesson clock disabled", word(game + 0xBB4), 0)
        buttons.call(tick)
        check("disabled clock", word(state + 0x12C), 11)
        sites = (game + 0xBB4, game + 0x2C, query + 0x4C, query + 0x74, self.owner + 0x50)
        original = {site: word(site) for site in sites}
        try:
            buttons.store(game + 0xBB4, 1)
            buttons.store(query + 0x4C, 1)
            buttons.store(query + 0x74, viewer)
            for paused, extra, start, end in ((1, 0, 11, 11), (0, 1, 13, 11), (0, 0, 11, 10)):
                buttons.store(self.owner + 0x50, paused)
                buttons.store(game + 0x2C, extra)
                buttons.store(state + 0x12C, start)
                buttons.call(tick)
                check(f"response clock pause={paused} extra={extra}", word(state + 0x12C), end)
                check("original countdown retained", word(state + 0x130), 10800)
        finally:
            for site, value in original.items():
                buttons.store(site, value)

    def field_message(self, language, side, cid):
        """Derive the field notice and its reads from the localized dialogue and card tables."""
        letter = LANGUAGES[language]
        if not side:
            return prompt_parts(self.cards, letter, (326,))
        index = self.cards[f"card_indx_{letter}.bin"]
        names = self.cards[f"card_name_{letter}.bin"]
        record = struct.unpack_from("<H", self.cards["card_intid.bin"], 2 * (cid - card_prop.CID_FIRST))[0]
        offset = 8 * (record & card_prop.INDEX_MASK)
        start, _, end = struct.unpack_from("<III", index, offset)
        if not 0 <= start < end <= len(names) or names[end - 1]:
            raise SystemExit(f"invalid name range {letter}/{cid}")
        parts, fmt = prompt_parts(self.cards, letter, (327,))
        parts[:0] = [
            ("bin2/CARD_Indx_#.bin", offset, index[offset:offset + 12]),
            ("bin2/CARD_Name_#.bin", start, names[start:end]),
        ]
        # When passed a string pointer the constructor also compares it with message 58.
        comparison, _ = prompt_parts(self.cards, letter, (58,))
        return parts + comparison, fmt.replace(b"%s", names[start:end].split(b"\0", 1)[0], 1)

    def field_notice(self, poll, language, side, cid):
        """Pause the live type 7 poll between the window and cursor file operations."""
        from check_lesson import dialogue_graphics

        buttons = self.buttons
        cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
        owner = self.owner
        parts, message = self.field_message(language, side, cid)
        letter = LANGUAGES[language]
        # Here the source is the acting player's first card, so its instance equals the side.
        two_lines = letter != "k" if side else letter in "jf"
        rows = 5 if two_lines else 3
        text = addr["sCardTextBuffer"]
        backup = 0x023A0000
        saved = None
        source = text
        order = [LAYOUT, "Text_ReadDialog"]
        if side:
            order = ["Text_ReadDialog", "Heap_Alloc", "Text_ReadDialog", LAYOUT]
        order.extend((BORDER, LOADER))
        calls = []

        def observe(uc, pc, size, name):
            nonlocal saved, source
            calls.append(name)
            a, b, c = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            if name == "Text_ReadDialog":
                key = (327 if len(calls) == 1 else 58) if side else 326
                check("field dialogue ID", a, key)
            elif name == "Heap_Alloc":
                if (a, b, c) != (0x800, 4, 0):
                    raise SystemExit("unexpected field text backup allocation")
                saved = uc.mem_read(text, a)
                uc.reg_write(UC_ARM_REG_R0, backup)
                uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            elif name == LAYOUT:
                check("field text owner", a, owner)
                if side:
                    source = b
                    if saved is None or uc.mem_read(backup, 0x800) != saved or uc.mem_read(text, 0x800) != saved:
                        raise SystemExit("dialogue comparison did not preserve the text buffer")
                else:
                    check("field layout ID", b, 326)
            elif name == BORDER:
                check("field border owner", a, owner)
                check("field border height", b, rows + 1)
                if uc.mem_read(source, len(message)) != message:
                    raise SystemExit("incorrect field notice")
                check("field text end", word(addr["gTextPage"] + 0x44), source + len(message) - 1)
            elif name == LOADER:
                check("field icon owner", a, addr["data_ov003_022963f8"])
                check("field icon caller", uc.reg_read(UC_ARM_REG_LR), addr["func_ov003_02148aa0"] + 0xC6C)
                uc.emu_stop()
            else:
                raise SystemExit(f"unexpected field operation {name}")

        self.active = True
        try:
            with (
                localized_files(buttons, (), language, parts=parts),
                dialogue_graphics(cpu, addr, word, self.files, self.events, rows + 1, order, observe),
            ):
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
                cpu.emu_start(poll | 1, RETURN, count=3000000)
                check("field cursor loader", cpu.reg_read(UC_ARM_REG_PC), addr[LOADER])
            releases = [("buffer", backup)] if side else []
            if calls != order or self.events != releases:
                raise SystemExit(f"field operations {calls}, releases {self.events}")
            self.events.clear()
            check("field window active", word(owner), 1)
            check("field window type", word(owner + 4), 37)
            check("field instance", word(owner + 8), side)
            check("field text rows", word(owner + 0x38), rows)
            check("field buttons", word(owner + 0x26C), 0)
            check("field text height", word(addr["gTextPage"] + 0x10), 13 if two_lines else 1)
            # BG2 starts at column 3, row 1 in this display configuration.
            for row in range(18):
                first = 0x5081 + row * 26
                if cpu.mem_read(0x06001046 + row * 64, 52) != struct.pack("<26H", *range(first, first + 26)):
                    raise SystemExit(f"field notice text map row {row}")
            if not any(cpu.mem_read(0x06002040, 26 * 18 * 32)):
                raise SystemExit("blank field notice")
            # Leave LR and SP intact so the real mask builder and poll return normally.
            with icon_load(
                buttons, self.files, self.events, language, stream=bool(side), cursor=True, upload=True,
            ) as self.cursor_tiles:
                cpu.emu_start(addr[LOADER], RETURN, count=3000000)
                check("field poll return", cpu.reg_read(UC_ARM_REG_PC), RETURN)
                check("field poll stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
                check("field selection", cpu.reg_read(UC_ARM_REG_R0), 1)
        finally:
            self.active = False
        return message if side else 326

    def intercept_restore(self, restored):
        cpu, addr = self.buttons.cpu, self.buttons.addresses

        def restore(uc, pc, size, unused):
            restored.append(uc.reg_read(UC_ARM_REG_LR))
            uc.reg_write(UC_ARM_REG_PC, restored[-1])

        pc = addr["func_ov003_021467f0"]
        return cpu.hook_add(UC_HOOK_CODE, restore, begin=pc, end=pc)

    def close_field_notice(self):
        """Run cleanup after the last transparent frame, intercepting the background restore."""
        cpu, addr = self.buttons.cpu, self.buttons.addresses
        restored = []
        hook = self.intercept_restore(restored)
        try:
            cpu.reg_write(UC_ARM_REG_R0, self.owner)
            self.buttons.call(addr["func_ov003_02159f1c"])
        finally:
            cpu.hook_del(hook)
        check("field background restores", len(restored), 1)
        check("field window closed", self.buttons.word(self.owner), 0)
        check("field window type cleared", self.buttons.word(self.owner + 4), 0)

    @contextmanager
    def open(self, language, side, *, returning=False, effect=False, kind=3):
        from check_lesson import dialogue_graphics

        buttons = self.buttons
        cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
        owner = self.owner
        letter = LANGUAGES[language]
        self.font = {0: "font/fw_r1212a.bin", 6: "lcfont/lc_kor12.bin"}.get(language, "font/fw_r1212l.bin")
        # Type 3 joins two messages with a newline. Types 2 and 8 use a single message.
        position = kind == 8
        messages = {2: (83,), 3: (205 if effect else 204, 206), 8: (247,)}[kind]
        parts, message = prompt_parts(self.cards, letter, messages)
        if kind == 3:
            height, rows = (27 if letter == "k" else 25), 6
        else:
            short = letter in ("jisk" if position else "jk")
            height, rows = (1, 3) if short else (13, 5)
        layout = 1 if kind == 3 else messages[0]
        border = rows + (5 if position else 4)
        maps = answer_maps(self.files, letter, position)
        order = [LAYOUT] + ["Text_ReadDialog"] * len(messages) + [BORDER]
        order += ["File_Load", "Heap_Alloc", "Heap_Alloc", "Display_LoadGraphics", TRANSFER] * 2 + [CONTROLS]
        calls = []
        releases = []
        offsets = (0xBA40, 0xBA40 if position else 0xC040)
        cpu.reg_write(UC_ARM_REG_R0, language)
        buttons.call(addr["Font_SetLanguage"] | 1)

        def observe(uc, pc, size, name):
            if len(calls) >= len(order) or name != order[len(calls)]:
                raise SystemExit(f"unexpected response operation {name} after {calls}")
            calls.append(name)
            a, b, c = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            if name in (LAYOUT, BORDER):
                check("response owner", a, owner)
                check("response layout or border", b, layout if name == LAYOUT else border)
                return
            if name == "Text_ReadDialog":
                check("dialogue ID", a, messages[len(calls) - 2])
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
                check("response size", c, 0xC00 if position else 0x600)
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
                dialogue_graphics(cpu, addr, word, self.files, self.events, border, order, observe),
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
        # Reopening leaves the previous Yes in place until the new selection commits.
        tokens = (3, 0x10000000 | messages[0], 0x20000000, 0x100000CE, 0) if kind == 3 else (0,) * 5
        if fields != (kind, side, int(returning), *tokens):
            raise SystemExit(f"unexpected response prompt {fields}")
        check("response side", word(query + 0x74), side)
        text = addr["sComposedText" if kind == 3 else "sCardTextBuffer"]
        if cpu.mem_read(text, len(message)) != message:
            raise SystemExit(f"incorrect response dialogue for {letter}")
        if kind != 3:
            check("end of prompt", word(addr["gTextPage"] + 0x44), text + len(message) - 1)
        check("response active", word(owner), 1)
        check("response type", word(owner + 4), kind)
        check("response height", word(addr["gTextPage"] + 0x10), height)
        check("response rows", word(owner + 0x38), rows)
        check("response slots", word(owner + 0x26C), 2)
        for i, offset in enumerate(offsets):
            slot = owner + 0x270 + 0x2C * i
            fields = struct.unpack("<8I", cpu.mem_read(slot, 32))
            graphic = 7 if position else kind + 1 + 2 * i
            if fields != (1, 0, graphic, 10 + 8 * i, rows, offset, 0, i if position else 1 - i):
                raise SystemExit(f"response button {i} fields {fields}")

    def choose(self, calls, slot):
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
        position = word(window + 4) == 8
        key = 1 if position or slot == 0 else 2
        result = slot if position else 1 - slot

        def record(uc, access, location, size, value, unused):
            check("response address", location, answer)
            answers.append((size, value))

        hook = self.intercept_restore(restored)
        watch = cpu.hook_add(UC_HOOK_MEM_WRITE, record, begin=answer, end=answer + 3)
        try:
            if position:
                # B cannot dismiss this question. Right needs the repeat halfword too.
                for press, repeat in ((2, 0), (16, 0), (16, 16)) if slot else ((2, 0),):
                    store(keys, press << 16)
                    store(keys + 4, press | repeat << 16)
                    calls.clear()
                    cpu.reg_write(UC_ARM_REG_R0, window)
                    buttons.call(addr["func_ov003_02159f1c"])
                    check("position cursor", word(window + 0x14), int(bool(repeat)))
                    if answers or calls != ([("sound", 73, 0xFFFFFFFF, 0, 3)] if repeat else []):
                        raise SystemExit(f"position navigation {press}/{repeat}: {calls}, {answers}")
            for tick in range(1, 18):
                store(keys, key << 16 if tick == 1 else key if tick == 2 else 0)
                store(keys + 4, key if tick == 1 else 0)
                calls.clear()
                cpu.reg_write(UC_ARM_REG_R0, window)
                buttons.call(addr["func_ov003_02159f1c"])
                if calls != ([("sound", 74, 0xFFFFFFFF, 0, 1)] if tick == 1 else []):
                    raise SystemExit(f"response key {key} at {tick}: {calls}")
                if tick <= 16:
                    check("selected response", word(window + 0x14), slot)
                    for i in range(2):
                        check("button animation", word(window + 0x288 + 0x2C * i), tick if i == slot else 0)
                    check("close requested", word(window + 0x4C), int(tick == 16))
                    check("selection delay", word(delay), 17 - tick if tick < 16 else 8)
                    store(delay, word(delay) - 1)
                if answers != ([(4, result)] if tick >= 16 else []):
                    raise SystemExit(f"response at {tick}: {answers}")
                if tick == 16:
                    store(window + 0x40, 0)
            check("response closed", word(window), 0)
            check("background restores", len(restored), 1)
            store(delay, 0)
        finally:
            cpu.hook_del(watch)
            cpu.hook_del(hook)
            cpu.mem_write(keys, saved)

    def leave_field(self, calls, side):
        """Only the local side can leave with B, from lesson setup index 20 onward."""
        buttons = self.buttons
        cpu, addr, word, store = buttons.cpu, buttons.addresses, buttons.word, buttons.store
        keys = addr["gDuelSetup"] + 0x50
        lesson = addr["gGameState"] + 0xB88
        query = addr["data_ov003_0229dd94"]
        controls = addr["data_ov003_02296df8"]
        delay = addr["data_ov003_022943f8"] + 0x124
        saved = bytes(cpu.mem_read(keys, 8))
        local, index = word(buttons.player), word(lesson)
        try:
            # Local player, setup index, previous and current keys, expected exit.
            for player, setup, before, key, accepted in (
                (side ^ 1, 20, 0, 2, False),
                (side, 19, 0, 2, False),
                (side, 20, 0, 1, False),
                (side, 20, 1, 0, False),
                (side, 20, 0, 2, True),
            ):
                store(buttons.player, player)
                store(lesson, setup)
                store(keys, before | (key << 16))
                store(keys + 4, key)
                calls.clear()
                cpu.reg_write(UC_ARM_REG_R0, addr["data_ov003_022963f8"])
                buttons.call(addr["func_ov003_0216d624"])
                if calls != ([("action", 6, side, 0)] if accepted else []):
                    raise SystemExit(f"field exit for player {player}, setup {setup}, keys {before}->{key}: {calls}")
                check("field query", word(query + 0x4C), 0 if accepted else 4)
                check("field controls", word(controls), int(not accepted))
                check("field exit delay", word(delay), 8 if accepted else 0)
            check("exit control state", word(controls + 0x74), 4)
            check("exit control flag", word(controls + 0x80), 1)
            # The outer loop normally counts this down before the next prompt.
            store(delay, 0)
        finally:
            store(buttons.player, local)
            store(lesson, index)
            cpu.mem_write(keys, saved)

    def check_response(self, calls, update, scan, side, language, replay, output, *,
                       selector, order, inspect, effect=False):
        """Decline immediately or inspect the field and decline on return."""
        buttons = self.buttons
        cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
        query = addr["data_ov003_0229dd94"]
        state = addr["data_ov003_0229abfc"]
        step = state + 0x58
        # The World runs both responses from its own state machine.
        counter = addr["data_ov003_0229aafc"] + 0x60 if effect else state + 0x5C
        count = addr["data_ov003_022943f8"] + 0x1A0
        cursor = addr["data_020b9904"]
        record = response_record(side, inspect)
        # A phase selection precedes the first pass. Only the direct path reaches Main 2.
        before = word(count)
        if inspect:
            if before not in (1, 4, 7):
                raise SystemExit(f"unexpected inspection count {before}")
            start = output + 2 + (before - 1) // 3 * len(record)
        else:
            # A triggered effect adds two records before the end of Draw and Standby.
            counts = {27: (6, 7) if effect else (4, 5), 1: (6, 7, 8, 9), 2: (8, 9, 10, 11)}
            if before not in counts.get(selector, (1, 2, 3, 5)):
                raise SystemExit(f"unexpected pass count {before}")
            start = output + before * 2
        check("response start", word(cursor), start)
        prefix = bytes(cpu.mem_read(output - 1, start - output + 1))

        def log(entries, length):
            check("response count", word(count), before + entries)
            check("response cursor", word(cursor), start + length)
            expected = record if replay else record[:length]
            # The next action is untouched on live input and already present on playback.
            length_to_check = len(record) + int(not replay)
            if cpu.mem_read(output - 1, len(prefix)) != prefix:
                raise SystemExit("response changed earlier actions")
            if cpu.mem_read(start, length_to_check) != expected.ljust(length_to_check, b"\xCC"):
                raise SystemExit(f"wrong field record at byte {length}, replay={replay}")

        def advance(expected=()):
            update(expected=expected, limit=3000000)

        def prompt(returning):
            expected = scan(side, replay, returning=returning)
            yes = inspect and not returning
            prior = (2, 3) if returning else (0, 0)
            if replay:
                advance(expected)
                check("playback skips the prompt", word(self.owner), 0)
            else:
                with self.open(language, side, returning=returning, effect=effect):
                    advance(expected)
                log(*prior)
                advance()
                log(*prior)
                check("response still pending", word(query + 0x2C), 3)
                check("response still visible", word(self.owner), 1)
                self.choose(calls, 0 if yes else 1)
            check("response side", word(query + 0x74), side)
            check("waiting for response", word(step), 2)
            check("response order", word(counter), order)
            check("response enabled", word(state + 0x60), int(not effect))
            check("response selector", word(addr["data_ov003_0229ab9c"] + 0x18) & 0xFF, selector)
            check("response pair active", word(addr["data_ov003_0229ab7c"] + 0x30), int(not effect))
            if effect:
                check("ordinary responses complete", word(state + 0x5C), 4)
            log(*prior)
            value = int(yes)
            advance(() if replay else (("action", 8, side, value),))
            check("next response", word(counter), order + int(not yes))
            if effect:
                check("ordinary response order unchanged", word(state + 0x5C), 4)
            check("consumed response", word(query + 0x2C), 0)
            check("stored response", word(query + 0x34), value)

        prompt(False)
        log(1, 2)
        if not inspect:
            return
        check("begin inspection", word(step), 10)
        advance()
        check("inspection active", word(step), 11)
        check("inspection query", word(query + 0x4C), 4)
        check("inspection side", word(query + 0x74), side)
        check("inspection pending", word(query + 0x54), 0)
        if replay:
            advance((("action", 6, side, 0),))
        else:
            expected = (("notify", 4, 4, 0, 0), *draw_scans(buttons, side))
            with icon_load(buttons, self.files, self.events, 1, stream=bool(side), cursor=True):
                advance(expected)
            for offset in (0x8B0, 0x8B4):
                check("empty field mask", word(addr["data_ov003_022963f8"] + offset), 0)
            advance()
            check("inspection ready", word(query + 0x54), 1)
            log(1, 2)
            self.leave_field(calls, side)
            log(2, 3)
            advance()
        check("return from field", word(step), 5)
        check("inspection ended", word(query + 0x4C), 0)
        check("inspection request cleared", word(query + 0x6C), 0)
        log(2, 3)
        prompt(True)
        log(3, 5)
