"""Run linked tutorial frames through the first dialogue and the following command."""

import struct

import bgmap
import ntbg
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
)


def overlay(address):
    return f"func_ov003_{address:08x}"


# These updates and draws need graphics and engine state omitted by the setup test.
UPDATES = (
    0x02143268, 0x0214EFC4, 0x02168820, 0x02159F1C, 0x0217EDD0, 0x0216D624,
    0x0217A6F8, 0x02185690, 0x0218CBE4, 0x02172214, 0x0218D324, 0x021947EC,
)
DRAWS = (
    0x0216E41C, 0x021688DC, 0x0215DA58, 0x0217B758, 0x0216E444, 0x0217F068,
    0x02187BF0, 0x0218CBF0, 0x02172218,
)
# Control the card queries for command 0x4009 and skip its visual effects.
CARD_CALLS = (
    overlay(0x0218CC90), overlay(0x0214656C), "Card_GetInternalIdBit15", "Card_IsTrap",
    "Card_GetIcon", "CardInfo_SetSlot", overlay(0x0216A36C), overlay(0x02143194),
    "func_0202094c", overlay(0x0218C6A0),
)


def check_background(cpu, addresses, files, events, word, store, run_frame):
    """Run the BG3 reset and compare the payloads at the SDK transfer calls."""
    path = b"/duel2d/thinking_bg.LZ5bg\0"
    raw = ntbg.decode(files[path[:-1].decode().lower()])
    grid = bgmap.layout(raw)
    member, scratch = 0x023C0000, 0x023D0000
    cells = struct.unpack_from("<768H", raw, grid.start)
    # Palette bank 15 and the tile base at byte offset 0x5000.
    screen = struct.pack("<768H", *(cell + 0xF280 for cell in cells))
    transfers = {
        "func_02083250": (member + 0x1C, 0x1E0, raw[0x1C:0x3C]),
        "func_020835e0": (scratch, 0, screen),
        "func_02083800": (member + grid.tile_start, 0x5000, raw[grid.tile_start:grid.tile_start + 22 * 32]),
    }
    calls = []

    def stub(uc, pc, size, name):
        src, offset, length = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        calls.append(name)
        if name == "File_Load":
            if uc.mem_read(src, len(path)) != path or (offset, length) != (4, 0):
                raise SystemExit("unexpected tutorial background request")
            uc.mem_write(member, raw)
            result = member
        elif name == "Heap_Alloc":
            if (src, offset, length) != (0x2000, 4, 0):
                raise SystemExit("unexpected tutorial screen allocation")
            result = scratch
        elif name in transfers:
            address, dest, payload = transfers[name]
            check(name + " source", src, address)
            check(name + " destination", offset, dest)
            check(name + " length", length, len(payload))
            if uc.mem_read(src, length) != payload:
                raise SystemExit(f"tutorial background mismatch at {name}")
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    flush = "DC_FlushRange"
    palette, tilemap, tiles = transfers
    expected = ["File_Load", flush, palette, "Heap_Alloc", flush, flush, tilemap, flush, tiles]
    hooks = []
    for name in set(expected):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address))
    store(0x0400001C, 0x12345678)
    store(0x04000050, 0x98761234)
    run_frame()
    for hook in hooks:
        cpu.hook_del(hook)
    if calls != expected or events != [("buffer", MESSAGE_COPY), ("buffer", scratch), ("buffer", member)]:
        raise SystemExit(f"tutorial background calls {calls}, releases {events}")
    events.clear()
    check("BG3 scroll", word(0x0400001C), 0)
    check("blend control", word(0x04000050), 0x98760000)
    check("BG3 control", word(0x0400000C) >> 16, 0x300)


# Baseline layout heights by lesson, rotating the seven language tables.
OPENING_HEIGHTS = (25, 13, 73, 73, 13, 37, 14, 13, 37, 25, 61, 61, 13, 40, 13, 13, 25, 25)
# Byte offsets in message 20 in Japanese, English, German, French, Italian, Spanish and Korean.
PAGE_BREAKS = (283, 259, 252, 264, 270, 255, 231)
MESSAGE_COPY = 0x023B2000


def check_window(cpu, addresses, word, events, files, language, style, height, run_frame, split=None):
    """Run the type 0x23 constructor and its linked text layout."""
    owner = addresses["data_ov003_022952e4"]
    state = addresses["data_ov003_022943f8"]
    text = addresses["data_ov003_02298628"]
    page = addresses["data_020b2534"]
    more = split is not None
    row = ((height + (8 if more else 20)) >> 3) + 1
    font = {0: "font/fw_r1212a.bin", 6: "lcfont/lc_kor12.bin"}.get(language, "font/fw_r1212l.bin")
    message = b""
    font_reads = 0
    scratch, buffer, graphic = 0x023B0000, 0x023B1000, 0x023C0000
    saved = b"original\0"
    cpu.mem_write(buffer, saved)
    graphics = [("dlg_btn_ok", 0xBA40, 3), ("dlg_btn_right", 0xC040, 2)]
    if style:
        graphics.append(("card_state", 0x16D80, 4))
    calls = []
    loaded = []
    layout, border, notify = map(overlay, (0x02156B90, 0x02155CE0, 0x0217A148))

    def stub(uc, pc, size, name):
        nonlocal message, font_reads
        arg, second, third = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        if name == "File_ReadPart":
            font_reads += 1
            path = bytes(uc.mem_read(arg, 32)).split(b"\0", 1)[0].decode("ascii").lower()
            length = uc.reg_read(UC_ARM_REG_R3)
            if path != font or not 0 < length <= len(files[font]) - third:
                raise SystemExit(f"unexpected font read {path} at {third} for {length} bytes")
            uc.mem_write(second, files[font][third:third + length])
            uc.reg_write(UC_ARM_REG_R0, 0)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            return
        calls.append(name)
        result = 0
        if name == "Text_GetBufferSize":
            result = len(saved)
        elif name == "Heap_Alloc":
            if layout in calls:
                check("message copy length", arg, len(message))
                result = MESSAGE_COPY
            else:
                check("text backup length", arg, len(saved))
                result = scratch
        elif name == "Text_GetBuffer":
            result = buffer
        elif name == "Text_Get":
            check("window comparison text", arg, 0x3A)
            uc.mem_write(buffer, b"other\0")
            result = buffer
        elif name == layout:
            check("layout owner", arg, owner)
            check("layout message", second, text)
            message = bytes(uc.mem_read(text, 1024)).split(b"\0", 1)[0] + b"\0"
            return
        elif name == border:
            check("border owner", arg, owner)
            check("border row", second, row + 4)
        elif name == "File_Load":
            if len(loaded) >= len(graphics) or (second, third) != (4, 0):
                raise SystemExit("unexpected dialogue graphic request")
            asset, offset, layer = graphics[len(loaded)]
            path = f"/duel2d/{asset}_2011.LZ5bg".encode() + b"\0"
            if uc.mem_read(arg, len(path)) != path:
                raise SystemExit(f"expected dialogue graphic {asset}")
            loaded.append((offset, layer))
            result = graphic
        elif name == "Display_LoadGraphics":
            offset, layer = loaded[-1]
            check("dialogue graphic", word(arg), graphic)
            check("dialogue offset", word(arg + 12), offset)
            check("dialogue layer", word(arg + 20) & 15, layer)
        elif name == notify:
            check("dialogue notification", second, 1)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    expected = ["Text_GetBufferSize", "Heap_Alloc", "Text_GetBuffer", "Text_Get", "Text_GetBuffer",
                layout, "Heap_Alloc", border, *(["File_Load", "Display_LoadGraphics"] * len(graphics)), notify]
    hooks = []
    for name in set(expected) | {"File_ReadPart"}:
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address))
    run_frame()
    for hook in hooks:
        cpu.hook_del(hook)
    if calls != expected or events != [("buffer", scratch)] + [("buffer", graphic)] * len(graphics):
        raise SystemExit(f"dialogue constructor calls {calls}, releases {events}")
    events.clear()
    if cpu.mem_read(buffer, len(saved)) != saved:
        raise SystemExit("dialogue did not restore the text buffer")
    check("dialogue status", word(owner), 1)
    check("dialogue type", word(owner + 4), 0x23)
    check("dialogue style", word(owner + 8), style)
    check("dialogue copy", word(owner + 0x84), MESSAGE_COPY)
    if not font_reads:
        raise SystemExit(f"dialogue skipped {font}")
    if cpu.mem_read(MESSAGE_COPY, len(message)) != message:
        raise SystemExit("dialogue did not preserve the message")
    check("layout width", word(page), 26)
    check("layout rows", word(page + 8), 14)
    check("layout height", word(page + 0x10), height)
    check("layout end", word(page + 0x44), MESSAGE_COPY + (split if more else len(message) - 1))
    check("dialogue continuation", word(owner + 0x88), MESSAGE_COPY + split if more else 0)
    check("dialogue row", word(owner + 0x38), row)
    check("dialogue index", word(owner + 0x14), 0xFFFFFFFF if more else 0)
    check("dialogue slots", word(owner + 0x26C), 2)
    for i, (button, offset) in enumerate(((1, 0xBA40), (21, 0xC040))):
        slot = owner + 0x270 + i * 0x2C
        fields = struct.unpack("<8I", cpu.mem_read(slot, 32))
        if fields != (int(i == more), 0, button, 14, row, offset, 0, 0):
            raise SystemExit(f"dialogue button {i} fields {fields}")
    check("opening delay", word(state + 0x124), 8)


def check_lesson_frames(cpu, addresses, index, call, word, store, files, events):
    """Continue from stage 1, exercise dialogue dismissal and take the short exit."""
    game = addresses["gGameState"]
    state = addresses["data_ov003_022943f8"]
    tutorial = addresses["data_ov003_022985f4"]
    commands = word(tutorial + 4)
    queue = addresses["data_ov003_02299b68"]
    active = addresses["data_ov003_02299b60"]
    control = addresses["data_ov003_0229a360"]
    count = word(control + 8)
    records = bytes(cpu.mem_read(queue, count * 8))
    text = addresses["data_ov003_02298628"]
    owner = addresses["data_ov003_022952e4"]
    counter = addresses["data_ov003_0229dc94"] + 0x134
    language = index % 7
    settings = addresses["data_0212606c"] + 0x438
    saved = word(settings)
    store(settings, (saved & ~0x700) | (language << 8))
    path = f"tutorial/tuto_text_{'jegfisk'[language]}.bin"
    table = files[path]
    operations = []
    reads = []
    calls = []
    polls = []
    messages = []
    position = None
    busy = True
    exit_frame = False
    opening = False

    def stub(uc, pc, size, name):
        nonlocal position
        arg = uc.reg_read(UC_ARM_REG_R0)
        second = uc.reg_read(UC_ARM_REG_R1)
        third = uc.reg_read(UC_ARM_REG_R2)
        result = 0
        if name == overlay(0x0214B490):
            polls.append(arg)
            result = int(busy and arg == 78)
        elif name == overlay(0x021C3C3C):
            # Acknowledge one queued record without applying its duel effects.
            check("active command flag", word(control + 12), 1)
            store(control + 12, 0)
        elif name == "RomFile_Open":
            actual = bytes(uc.mem_read(second, len(path) + 1))
            if actual != path.encode() + b"\0":
                raise SystemExit(f"tutorial {index} opened {actual!r}, expected {path}")
            result = 1
        elif name == "RomFile_Seek":
            check("absolute lesson seek", third, 0)
            position = second
        elif name == "RomFile_Read":
            if position is None or position + third > len(table) or not 0 < third <= 1024:
                raise SystemExit(f"tutorial {index} invalid read at {position} of {third} bytes")
            if reads:
                check("dialogue destination", second, text)
            else:
                check("dialogue index size", third, 8)
            reads.append((position, third))
            uc.mem_write(second, table[position:position + third])
            position = None
            result = third
        elif name == overlay(0x02153E70):
            check("message owner", arg, owner)
            check("message type", second, 0x23)
            check("message pointer", third, text)
            messages.append(uc.reg_read(UC_ARM_REG_R3))
            if opening:
                return
            # Only the first window runs the complete constructor.
            store(owner, 1)
            store(owner + 4, second)
        elif name == overlay(0x02158904):
            check("queried message owner", arg, owner)
        elif name == overlay(0x0218C758):
            check("lesson effect owner", arg, addresses["data_ov003_02297740"])
            check("lesson effect argument", second, 1)
        elif name == "Card_GetIcon":
            result = 2
        elif name == overlay(0x0214586C):
            result = int(exit_frame)
        if name.startswith("RomFile_"):
            operations.append(name)
        if name in observed:
            calls.append(name)
            if name in linked:
                return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    linked = {overlay(a) for a in (
        0x0219513C, 0x0219D470, 0x021958EC, 0x0219639C, 0x021963EC, 0x02158904,
        0x02153390, 0x02153A6C, 0x021467F0, 0x02158770, 0x021585D0, 0x02159398, 0x0215309C,
    )}
    observed = linked | {overlay(a) for a in (*UPDATES, *DRAWS, 0x0214586C, 0x021459B0)} | {"Script_Update"}
    observed.update(("func_02022380", overlay(0x0218C758)))
    observed.update((overlay(0x0215359C), overlay(0x0215D098), overlay(0x02153420), "func_02034b80"))
    io = ("RomFile_Init", "RomFile_Open", "RomFile_Seek", "RomFile_Read", "RomFile_Close")
    hooks = []
    for name in observed | set(CARD_CALLS) | {
        "func_0203fa64", "func_0203f5fc", "func_0203f924",
        *io,
        overlay(0x0214B490), overlay(0x021C3C3C), overlay(0x0214CC10), overlay(0x0219D320),
        overlay(0x02153E70), overlay(0x021848F8),
    }:
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address))

    def dismiss(value, cursor):
        """Drive the first active choice through opening, selection and fade-out."""
        keys = addresses["gDuelSetup"] + 0x50
        saved_keys = word(keys), word(keys + 4)
        window_calls = (overlay(0x02159F1C), overlay(0x0215DA58))
        linked.update(window_calls)
        # Vary the result independently of the constructor's zero default.
        store(owner + 0x28C, value)
        store(counter, 0xABCDEF)
        check("initial window opacity", word(owner + 0x40), 0)
        check("initial window tick", word(owner + 0x288), 0)
        check("initial delay", word(state + 0x124), 7)
        slots = (0x02153390, 0x02153390)
        update = (*slots, 0x02158770, 0x02158904)
        poll = (*update, 0x021585D0, 0x02158904, 0x02159398)
        draw = (0x0215D098, 0x02153420, 0x02153420)
        previous = 0

        def step(held, calls, opacity, tick, delay, closing=False):
            nonlocal previous
            # Previous, held and newly pressed buttons in the duel input snapshot.
            store(keys, previous | (held << 16))
            store(keys + 4, held & ~previous)
            previous = held
            frame(lesson="waiting", window=calls, draw=draw if closing else (0x02158770, *draw))
            check("window opacity", word(owner + 0x40), opacity)
            check("blend coefficients", word(0x04000050) >> 16, opacity | ((16 - opacity) << 8))
            check("window tick", word(owner + 0x288), tick)
            check("close requested", word(owner + 0x4C), int(closing))
            check("selection delay", word(state + 0x124), delay)
            check("selected value", word(counter), value if closing else 0xABCDEF)
            check("pending message", word(tutorial) & 0xFFFF, 3)
            check("pending cursor", word(tutorial + 8), cursor)
            check("pending counter", word(tutorial + 0x2C), 0xDEADBEEF)

        # Isolate the opacity guard from the opening delay in three lessons.
        early = index in (3, 4, 5)
        if early:
            store(state + 0x124, 0)
        # Press A at opacity 9, hold it across 12, then release and press again.
        for delay, held, opacity in zip(range(6, 0, -1), (0, 0, 0, 1, 1, 0), (3, 6, 9, 12, 15, 16)):
            step(held, poll if early else update, opacity, 0, 0 if early else delay)
        step(1, (*poll, 0x0215309C, "func_02034b80"), 16, 1, 16)
        for tick in range(2, 16):
            step(0, update, 16, tick, 17 - tick)
        step(0, (*update, 0x02153A6C, 0x02158904, 0x0215359C, 0x0215359C), 14, 16, 8, True)
        for delay in range(7, 0, -1):
            step(0, slots, 2 * (delay - 1), 0, delay, True)
        check_background(cpu, addresses, files, events, word, store,
                         lambda: frame(lesson="waiting", window=(0x021467F0,)))
        linked.difference_update(window_calls)
        store(keys, saved_keys[0])
        store(keys + 4, saved_keys[1])

    def frame(*, ready=False, lesson=None, window=(), draw=()):
        calls.clear()
        polls.clear()
        call(word(game), limit=10000000 if opening else 100000)
        expected = [overlay(0x0214586C)]
        if not exit_frame:
            for address in UPDATES:
                expected.append(overlay(address))
                if address == 0x02159F1C:
                    expected.extend(overlay(a) if isinstance(a, int) else a for a in window)
            expected.extend(("Script_Update", overlay(0x0219513C)))
            if lesson in ("command", "message", "effect then message"):
                expected.append(overlay(0x0219639C))
            if lesson == "effect then message":
                expected.append(overlay(0x0218C758))
            if lesson == "waiting":
                expected.append("func_02022380")
            if opening:
                expected.append(overlay(0x02158904))
            expected.append(overlay(0x0219D470))
            if ready or lesson:
                expected.append(overlay(0x021958EC))
            if lesson in ("waiting", "message", "effect then message"):
                expected.extend((overlay(0x021963EC), overlay(0x02158904)))
            expected.append(overlay(0x021459B0))
            for address in DRAWS:
                expected.append(overlay(address))
                if address == 0x0215DA58:
                    expected.extend(map(overlay, draw))
        if calls != expected:
            raise SystemExit(f"tutorial {index} frame calls {calls}, expected {expected}")
        check("duel frame stage", word(state), 3 if exit_frame else 2)
        check("duel frame timer", word(state + 4), 0)

    for i in range(count):
        frame(ready=i == count - 1)
        check("remaining commands", word(control + 8), count - i - 1)
        if cpu.mem_read(active, 8) != records[8 * i:8 * i + 8]:
            raise SystemExit(f"tutorial {index} dequeued wrong record {i}")
        remaining = records[8 * (i + 1):]
        if remaining and cpu.mem_read(queue, len(remaining)) != remaining:
            raise SystemExit(f"tutorial {index} corrupted queue after record {i}")
        check("waiting lesson", word(tutorial) & 0xFFFF, 2)
        check("waiting cursor", word(tutorial + 8), commands)
    # The queue checks slot 0 first. Only the scripted path then scans 0..78.
    scan = [0, *range(79)] if commands else [0]
    if polls != scan:
        raise SystemExit(f"tutorial {index} busy scan {polls}")
    busy = False
    frame(ready=True)
    if polls != scan:
        raise SystemExit(f"tutorial {index} ready scan {polls}")
    check("ready lesson", word(tutorial) & 0xFFFF, 1 if commands else 2)
    check("ready cursor", word(tutorial + 8), commands)

    def check_phase():
        check("queued phase command", word(active) & 0xFFFF, 12)
        check("main phase", word(addresses["data_ov003_0229dd14"] + 0x48), 2)

    def read_message(record, *, effect=False):
        opcode, message, style, _ = struct.unpack("<4H", cpu.mem_read(commands + record * 8, 8))
        check("lesson message opcode", opcode, 0x4001)
        offset, length = struct.unpack_from("<II", table, message * 8)
        frame(lesson="effect then message" if effect else "message")
        if operations != [*io[:4], *io[2:]]:
            raise SystemExit(f"tutorial {index} file operations {operations}")
        if reads != [(message * 8, 8), (offset, length)] or messages != [style]:
            raise SystemExit(f"tutorial {index} message {message} reads {reads}, styles {messages}")
        if cpu.mem_read(text, length) != table[offset:offset + length]:
            raise SystemExit(f"tutorial {index} message {message} content mismatch")
        check("lesson message state", word(tutorial) & 0xFFFF, 3)
        check("next lesson record", word(tutorial + 8), commands + (record + 1) * 8)
        operations.clear()
        reads.clear()
        messages.clear()

    if commands:
        # 0x400D continues into the message. 0x4009 and 0x4011 + 0x0C yield first.
        record = {2: 1, 4: 1, 12: 2}.get(index, 0)
        if index in (4, 12):
            frame(lesson="command")
            if index == 4:
                check("queued lesson card", word(active + 4) & 0xFFFF, 0x18A6)
            else:
                check("lesson flag", word(tutorial + 0x18) & 8, 8)
                check("lesson mode", word(game + 0xB8C), 2)
                check_phase()
            check("first message cursor", word(tutorial + 8), commands + record * 8)
        opening = True
        style = word(commands + record * 8 + 4) & 0xFFFF
        cpu.reg_write(UC_ARM_REG_R0, language)
        call(addresses["func_02003468"] | 1)
        check_window(cpu, addresses, word, events, files, language, style, OPENING_HEIGHTS[index],
                     lambda: read_message(record))
        opening = False
        if index == 2:
            check("lesson setting", word(addresses["data_ov003_0229dc94"] + 0xC0), 2)
        record += 1
        cursor = commands + record * 8
        saved_counter = word(counter)
        value = (0, 0x12345678, 0xFFFFFFFF)[index % 3]
        store(counter, value)
        store(tutorial + 0x2C, 0xDEADBEEF)
        frame(lesson="waiting")
        check("held message state", word(tutorial) & 0xFFFF, 3)
        check("held message cursor", word(tutorial + 8), cursor)
        check("held message counter", word(tutorial + 0x2C), 0xDEADBEEF)

        # Three window types report closed even with a nonzero first word.
        if index < 3:
            store(owner + 4, (0x0D, 0x20, 0x25)[index])
            frame(lesson="waiting")
        else:
            dismiss(value, cursor)
            check("closed status", word(owner), 0)
            check("closed type", word(owner + 4), 0)
        check("dismissed message state", word(tutorial) & 0xFFFF, 1)
        check("dismissed message cursor", word(tutorial + 8), cursor)
        check("dismissed message counter", word(tutorial + 0x2C), (value + 1) & 0xFFFFFFFF)
        store(counter, saved_counter)

        if index in (2, 5, 8, 10, 16):
            opcode = word(cursor) & 0xFFFF
            frame(lesson="command")
            if index in (2, 10):
                check("phase opcode", opcode, 12)
                check_phase()
            else:
                check("card opcode", opcode, 0x4009)
                check("queued lesson card", word(active + 4) & 0xFFFF, word(cursor) >> 16)
            check("resumed lesson state", word(tutorial) & 0xFFFF, 1)
            check("resumed lesson cursor", word(tutorial + 8), cursor + 8)
        elif index == 4:
            check("effect opcode", word(cursor) & 0xFFFF, 0x400F)
            read_message(record + 1, effect=True)
        else:
            read_message(record)
    if operations or messages:
        raise SystemExit(f"tutorial {index} unexpectedly requested dialogue")

    exit_frame = True
    frame()
    store(settings, saved)
    for hook in hooks:
        cpu.hook_del(hook)


def check_page_break(cpu, addresses, language, call, word, store, files, events):
    """Probe a multi-page message after cleanup, before the next RAM snapshot."""
    settings = addresses["data_0212606c"] + 0x438
    store(settings, (word(settings) & ~0x700) | (language << 8))
    cpu.reg_write(UC_ARM_REG_R0, language)
    call(addresses["func_02003468"] | 1)
    text = addresses["data_ov003_02298628"]
    table = files[f"tutorial/tuto_text_{'jegfisk'[language]}.bin"]
    offset, length = struct.unpack_from("<II", table, 20 * 8)
    if not 0 < length <= 1024 or offset + length > len(table):
        raise SystemExit("invalid tutorial message 20")
    cpu.mem_write(text, table[offset:offset + length])

    def open_long_message():
        cpu.reg_write(UC_ARM_REG_R0, addresses["data_ov003_022952e4"])
        cpu.reg_write(UC_ARM_REG_R1, 0x23)
        cpu.reg_write(UC_ARM_REG_R2, text)
        cpu.reg_write(UC_ARM_REG_R3, 0)
        call(addresses[overlay(0x02153E70)], limit=10000000)

    check_window(cpu, addresses, word, events, files, language, 0, 105 if language == 6 else 109,
                 open_long_message, PAGE_BREAKS[language])
