"""Run linked tutorial frames through the first dialogue and the following command."""

import struct
from contextlib import contextmanager

import bgmap
import bgtiles
import check_lesson_oam as oam
import check_lesson_phase as phase
import ntbg
from check_shift import check
from duel_state import turn_state
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
)


def overlay(address):
    if address == 0x02151EAC:
        return "DuelHand_GetSlotCount"
    if address == 0x0216E444:
        return "DuelField_Draw"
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
    "CardInfo_SetEnabled", overlay(0x0218C6A0),
)


def check_duel_start(cpu, addresses, call, word, files, events, store):
    """Advance the two mode 9 callbacks in isolation before driving the command queue."""
    owner = addresses["data_ov003_022956c4"]
    state = addresses["data_ov003_022943f8"]
    update = addresses[overlay(0x02168820)]
    draw = addresses[overlay(0x021688DC)]
    main, sub = 0x04000000, 0x04001000
    sound = "func_02034b80"
    finish = (
        (overlay(0x02184064), addresses["data_ov003_022972d4"], 1),
        (overlay(0x02148670), word(addresses["data_ov003_02299114"] + 4) & 1, 0),
        (overlay(0x021467F0),),
        (overlay(0x0216E690), addresses["data_ov003_022963f8"]),
    )
    calls = []

    def stub(uc, pc, size, name):
        if name == oam.SUBMIT:
            raise SystemExit(f"duel start submitted a sprite at tick {tick}")
        regs = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
        calls.append((name, *(uc.reg_read(reg) for reg in regs[:arity[name]])))
        if name == overlay(0x021467F0):
            return
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    arity = {sound: 4, oam.SUBMIT: 0, **{name: len(args) for name, *args in finish}}
    hooks = []
    for name in arity:
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address))

    check("duel start backgrounds", word(main + 12), 0x44814280)
    # Distinguish the final two 4 KiB clears from the smaller initialization fills.
    maps = 0x06001000
    before, after = maps - 4, maps + 0x2000
    guards = bytes(cpu.mem_read(before, 4)), bytes(cpu.mem_read(after, 4))
    marker = b"\xA5" * 4
    cpu.mem_write(before, marker * 2050)
    bg2 = bg3 = 0
    control, other = 0, 0xF3
    brightness = other_brightness = 16
    for tick in range(1, 70):
        calls.clear()
        cpu.reg_write(UC_ARM_REG_R0, owner)
        call(update)
        check("duel start state", word(owner + 0xCE8), 3)
        check("duel start clock", word(owner + 0xCF0), tick - 1)
        check("duel start pending", word(state + 0x14C), 0)
        if tick == 69 and cpu.mem_read(maps, 0x2000) != marker * 2048:
            raise SystemExit("duel start cleared a background too early")
        cpu.reg_write(UC_ARM_REG_R0, owner)
        if tick == 69:
            check_background(cpu, addresses, files, events, word, store,
                             lambda: call(draw, limit=200000), closing=False)
        else:
            call(draw)
        if tick <= 8:
            bg2 = (-32 * tick) & 511
        elif 15 <= tick <= 22:
            bg3 = 32 * (tick - 14)
        elif 31 <= tick <= 42:
            control = 0x8C
            brightness = (tick - 30) * 10 // 6 if tick <= 36 else 10 - (tick - 36) * 10 // 6
        elif tick == 54:
            control = other = 0xD3
            brightness = other_brightness = 16
        elif 55 <= tick <= 68:
            n = tick - 54
            x, y = 256 - n * 8 // 14, n * 96 // 14
            bg2, bg3 = y << 16 | (-x & 511), (-y & 511) << 16 | x
            if n < 7:
                brightness = other_brightness = 16 - n * 16 // 7
            else:
                control = 0x334C
                alpha = 8 - (n - 7) * 8 // 7
                check("duel start alpha", word(main + 0x50) >> 16, (16 - alpha) << 8 | alpha)
        elif tick == 69:
            control = other = 0
            bg3 = 0

        expected = ()
        if tick in (1, 15, 36):
            expected = ((sound, 0x5E if tick == 36 else 0x5D, 0xFFFFFFFF, 0, 1),)
        elif tick == 69:
            expected = finish
        if tuple(calls) != expected:
            raise SystemExit(f"duel start tick {tick} calls {calls}, expected {expected}")
        check("duel start BG2", word(main + 0x18), bg2)
        check("duel start BG3", word(main + 0x1C), bg3)
        planes = 0xC00 if tick < 54 else 0x1F00
        check("duel start main planes", word(main) & 0x1F00, 0x1700 if tick == 69 else planes)
        check("duel start sub planes", word(sub) & 0x1F00, 0x1000 if tick < 54 else 0x1300)
        for engine, blend, level in ((main, control, brightness), (sub, other, other_brightness)):
            check(f"duel start blend {tick}", word(engine + 0x50) & 0xFFFF, blend)
            check(f"duel start brightness {tick}", word(engine + 0x54) & 0xFFFF, level)
    for hook in hooks:
        cpu.hook_del(hook)
    check("duel start finished", word(state + 0x14C), 1)
    check("duel start idle", word(owner + 0xCE8), 0)
    check("duel start clock reset", word(owner + 0xCF0), 0)
    if cpu.mem_read(before, 0x2008) != marker + bytes(0x2000) + marker:
        raise SystemExit("duel start BG2/BG3 clear or bounds")
    cpu.mem_write(before, guards[0])
    cpu.mem_write(after, guards[1])


def check_background(cpu, addresses, files, events, word, store, run_frame, *, closing=True):
    """Run the BG3 reset and compare the payloads at the SDK transfer calls."""
    path = b"/duel2d/thinking_bg.LZ5bg\0"
    raw = ntbg.decode(files[path[:-1].decode().lower()])
    grid = bgmap.layout(raw)
    member, scratch = 0x023C0000, 0x023D0000
    cells = struct.unpack_from("<768H", raw, grid.start)
    # Palette bank 15 and the tile base at byte offset 0x5000.
    screen = struct.pack("<768H", *(cell + 0xF280 for cell in cells))
    transfers = {
        "GX_LoadBGPltt": (member + 0x1C, 0x1E0, raw[0x1C:0x3C]),
        "GX_LoadBG3Scr": (scratch, 0, screen),
        "GX_LoadBG3Char": (member + grid.tile_start, 0x5000, raw[grid.tile_start:grid.tile_start + 22 * 32]),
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
    if closing:
        store(0x0400001C, 0x12345678)
        store(0x04000050, 0x98761234)
    releases = [("buffer", MESSAGE_COPY)] if closing else []
    releases.extend([("buffer", scratch), ("buffer", member)])
    run_frame()
    for hook in hooks:
        cpu.hook_del(hook)
    if calls != expected or events != releases:
        raise SystemExit(f"tutorial background calls {calls}, releases {events}")
    events.clear()
    check("BG3 scroll", word(0x0400001C), 0)
    check("blend control", word(0x04000050), 0x98760000 if closing else 0x10000000)
    check("BG3 control", word(0x0400000C) >> 16, 0x300)


# Baseline layout heights by lesson, rotating the seven language tables.
OPENING_HEIGHTS = (25, 13, 73, 73, 13, 37, 14, 13, 37, 25, 61, 61, 13, 40, 13, 13, 25, 25)
# Message 469 in file 10, the only 0x4001 record with the card state icon.
CARD_STATE_HEIGHTS = (25, 25, 37, 37, 37, 37, 26)
# Byte offsets in message 20 in Japanese, English, German, French, Italian, Spanish and Korean.
PAGE_BREAKS = (283, 259, 252, 264, 270, 255, 231)
SECOND_HEIGHTS = (25, 49, 61, 85, 49, 73, 40)
MESSAGE_COPY = 0x023B2000


@contextmanager
def font_reads(cpu, addresses, files, language):
    """Supply glyphs to both the constructor and the continuation renderer."""
    font = {0: "font/fw_r1212a.bin", 6: "lcfont/lc_kor12.bin"}.get(language, "font/fw_r1212l.bin")
    count = 0

    def read(uc, pc, size, unused):
        nonlocal count
        arg = uc.reg_read(UC_ARM_REG_R0)
        path = bytes(uc.mem_read(arg, 32)).split(b"\0", 1)[0].decode("ascii").lower()
        offset = uc.reg_read(UC_ARM_REG_R2)
        length = uc.reg_read(UC_ARM_REG_R3)
        if path != font or not 0 < length <= len(files[font]) - offset:
            raise SystemExit(f"unexpected font read {path} at {offset} for {length} bytes")
        uc.mem_write(uc.reg_read(UC_ARM_REG_R1), files[font][offset:offset + length])
        count += 1
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    address = addresses["File_ReadPart"]
    handle = cpu.hook_add(UC_HOOK_CODE, read, begin=address, end=address)
    try:
        yield
    finally:
        cpu.hook_del(handle)
    if not count:
        raise SystemExit(f"dialogue skipped {font}")


@contextmanager
def dialogue_graphics(cpu, addresses, word, files, events, rows, expected, trace):
    """Run the border builder, including the row count used for touch coordinates."""
    owner = addresses["data_ov003_022952e4"]
    member, scratch, screen = 0x023C0000, 0x023D0000, 0x06030000
    raw = ntbg.decode(files["/duel2d/dialog_base_2011.lz5bg"])
    grid = bgmap.layout(raw)
    entries = struct.unpack_from("<96H", raw, grid.start)
    tiles = struct.pack("<96H", *(entry + 0x2289 for entry in entries))
    border = tiles[:64] + tiles[64:128] * (rows - 2) + tiles[128:]
    cpu.mem_write(screen, bytes(len(border) + 64))
    order = ["File_Load", "Display_LoadGraphics", "Heap_Alloc", "DC_FlushRange", "DC_FlushRange",
             "GX_LoadBG3Char"] + ["G2_GetBG3ScrPtr"] * rows
    calls = []
    active = False

    def hook(uc, pc, size, name):
        nonlocal active
        if not active:
            if name in expected:
                active = name == overlay(0x02155CE0)
                trace(uc, pc, size, name)
            return
        calls.append(name)
        arg, second, third = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == "File_Load":
            path = b"/duel2d/dialog_base_2011.LZ5bg\0"
            if uc.mem_read(arg, len(path)) != path or (second, third) != (4, 0):
                raise SystemExit("wrong dialogue border asset")
            uc.mem_write(member, raw)
            result = member
        elif name == "Display_LoadGraphics":
            check("border source", word(arg), member)
            check("border map", word(arg + 8), owner + 0x16C)
            check("border tile offset", word(arg + 12), 0xA240)
            check("border layer", word(arg + 20) & 15, 3)
            return
        elif name == "Heap_Alloc":
            check("border scratch size", arg, 0x2000)
            result = scratch
        elif name == "GX_LoadBG3Char":
            check("border tile source", arg, member + grid.tile_start)
            check("border destination", second, 0xA240)
            check("border tile bytes", third, 0x1800)
            if uc.mem_read(arg, third) != raw[grid.tile_start:]:
                raise SystemExit("wrong dialogue border tiles")
        elif name == "G2_GetBG3ScrPtr":
            if calls.count(name) == 1:
                if events[-2:] != [("buffer", scratch), ("buffer", member)]:
                    raise SystemExit(f"border releases {events}")
                del events[-2:]
            result = screen
            active = len(calls) < len(order)
        elif name != "DC_FlushRange":
            raise SystemExit(f"unexpected border call {name}")
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    for name in set(expected) | set(order):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address))
    try:
        yield
    finally:
        for handle in hooks:
            cpu.hook_del(handle)
    if calls != order or cpu.mem_read(screen, len(border) + 64) != border + bytes(64):
        raise SystemExit(f"incorrect {rows}-row dialogue border, calls {calls}")
    check("border rows", word(owner + 0x3C), rows)


def object_tiles(raw, depth, size):
    sheet, start = bgtiles.object_layout(raw, *ntbg.blocks(raw)[b"OBJD"])
    check("dialogue object depth", sheet.depth, depth)
    check("dialogue object bytes", sheet.byte_count, size)
    return start, raw[start:start + size]


def check_window(cpu, addresses, word, events, files, language, style, height, run_frame, split=None):
    """Run the type 0x23 constructor and its linked text layout."""
    owner = addresses["data_ov003_022952e4"]
    state = addresses["data_ov003_022943f8"]
    text = addresses["data_ov003_02298628"]
    page = addresses["gTextPage"]
    more = split is not None
    row = ((height + (8 if more else 20)) >> 3) + 1
    message = b""
    scratch, buffer, graphic = 0x023B0000, 0x023B1000, 0x023C0000
    saved = b"original\0"
    cpu.mem_write(buffer, saved)
    graphics = [("dlg_btn_ok", 0xBA40, 3), ("dlg_btn_right", 0xC040, 2)]
    transfers = {3: "GX_LoadBG3Char", 2: "GX_LoadBG2Char", 4: "GX_LoadOBJ"}
    payloads = {}
    if style:
        graphics.append(("card_state", 0x16D80, 4))
    calls = []
    loaded = []
    layout, border, notify = map(overlay, (0x02156B90, 0x02155CE0, 0x0217A148))

    def stub(uc, pc, size, name):
        nonlocal message
        arg, second, third = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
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
            return
        elif name == "File_Load":
            if len(loaded) >= len(graphics) or (second, third) != (4, 0):
                raise SystemExit("unexpected dialogue graphic request")
            asset, offset, layer = graphics[len(loaded)]
            path = f"/duel2d/{asset}_2011.LZ5bg".encode() + b"\0"
            if uc.mem_read(arg, len(path)) != path:
                raise SystemExit(f"expected dialogue graphic {asset}")
            raw = ntbg.decode(files[path[:-1].decode().lower()])
            if layer == 4:
                payloads[layer] = object_tiles(raw, 8, 0x600)
            else:
                grid = bgmap.layout(raw)
                if (grid.width, grid.height, grid.depth, grid.tiles) != (4, 6, 8, 24):
                    raise SystemExit(f"unexpected button layout for {asset}")
                payloads[layer] = grid.tile_start, raw[grid.tile_start:]
            uc.mem_write(graphic, raw)
            loaded.append((offset, layer))
            result = graphic
        elif name == "Display_LoadGraphics":
            offset, layer = loaded[-1]
            check("dialogue graphic", word(arg), graphic)
            check("dialogue offset", word(arg + 12), offset)
            check("dialogue layer", word(arg + 20) & 15, layer)
            if layer == 4:
                check("skip card state palette", word(arg + 16) & 0xFFFF, 0xFFFF)
            return
        elif name in transfers.values():
            offset, layer = loaded[-1]
            start, tiles = payloads[layer]
            check("dialogue tile source", arg, graphic + start)
            check("dialogue tile destination", second, offset)
            check("dialogue tile bytes", third, 0x600)
            if uc.mem_read(arg, third) != tiles:
                raise SystemExit(f"incorrect dialogue tiles for layer {layer}")
        elif name == notify:
            check("dialogue notification", second, 1)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    expected = ["Text_GetBufferSize", "Heap_Alloc", "Text_GetBuffer", "Text_Get", "Text_GetBuffer",
                layout, "Heap_Alloc", border]
    for _, _, layer in graphics:
        expected.extend(("File_Load", "Display_LoadGraphics", transfers[layer]))
    expected.append(notify)
    with (
        dialogue_graphics(cpu, addresses, word, files, events, row + 4, expected, stub),
        font_reads(cpu, addresses, files, language),
    ):
        run_frame()
    if calls != expected or events != [("buffer", scratch)] + [("buffer", graphic)] * len(graphics):
        raise SystemExit(f"dialogue constructor calls {calls}, releases {events}")
    events.clear()
    if cpu.mem_read(buffer, len(saved)) != saved:
        raise SystemExit("dialogue did not restore the text buffer")
    check("dialogue status", word(owner), 1)
    check("dialogue type", word(owner + 4), 0x23)
    check("dialogue style", word(owner + 8), style)
    check("dialogue copy", word(owner + 0x84), MESSAGE_COPY)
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


@contextmanager
def dialogue_sprites(cpu, addresses, word, files, events, style, managers):
    """Check the cursor load and each sprite submitted by the type 0x23 window."""
    owner = addresses["data_ov003_022952e4"]
    path = b"/duel2d/btn_cur_2011.LZ5bg\0"
    member = 0x023C0000
    raw = ntbg.decode(files[path[:-1].decode().lower()])
    start, tiles = object_tiles(raw, 4, 0x800)
    palette = raw[0x1C:0x3C]
    palette_ram = 0x050002E0
    saved = bytes(cpu.mem_read(palette_ram, 32))
    loader = overlay(0x02153AE8)
    order = [loader, "File_Load", "Display_LoadGraphics", "GX_LoadOBJPltt", "GX_LoadOBJ"]
    calls = []

    def hook(uc, pc, size, name):
        # Other frames use the same file and graphics calls to rebuild the border and BG3.
        if name != oam.SUBMIT and name != loader and not calls:
            return
        a, b, c = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == oam.SUBMIT:
            managers.submit(a, b, c)
            return
        else:
            calls.append(name)
            if name == loader:
                check("cursor owner", a, owner)
                return
            if name == "File_Load":
                if uc.mem_read(a, len(path)) != path or (b, c) != (4, 0):
                    raise SystemExit("unexpected tutorial cursor request")
                uc.mem_write(member, raw)
                result = member
            elif name == "Display_LoadGraphics":
                check("cursor source", word(a), member)
                check("cursor layer", word(a + 20) & 15, 4)
                return
            elif name == "GX_LoadOBJPltt":
                check("cursor palette source", a, member + 0x1C)
                check("cursor palette offset", b, 0xE0)
                check("cursor palette bytes", c, 32)
                uc.mem_write(palette_ram, bytes(uc.mem_read(a, c)))
            elif name == "GX_LoadOBJ":
                check("cursor tile source", a, member + start)
                check("cursor tile offset", b, 0x15D80)
                check("cursor tile bytes", c, len(tiles))
                if uc.mem_read(a, c) != tiles:
                    raise SystemExit("incorrect cursor tiles")
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def check_frame(opacity, visible, row, center, tick, timers, buttons):
        # Opening passes 3, 6, 9. Closing passes 10, 8, 6 without reloading.
        loading = opacity == 9
        if calls != (order if loading else []):
            raise SystemExit(f"cursor calls at opacity {opacity}: {calls}")
        if loading:
            if events != [("buffer", member)] or cpu.mem_read(owner + 0x14C, 32) != palette:
                raise SystemExit(f"cursor palette copy or release failed: {events}")
            events.clear()
        y = center - 4 * (row + 4) + row * 8
        tile = (0x15D80 + (0 if tick & 16 else 0x400)) // 128
        expected = [(0x4000 | (y - 1), 0xC000 | 111, 0x7000 | tile)] if visible else []
        if style:
            expected.append((0x2400 | y, 0x4000 | 32, 0x4000 | (0x16D80 // 128)))
        managers.check_frame(expected + buttons, timers)
        calls.clear()

    hooks = []
    for name in (*order, oam.SUBMIT):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address))
    try:
        yield check_frame
    finally:
        for handle in hooks:
            cpu.hook_del(handle)
        cpu.mem_write(palette_ram, saved)


@contextmanager
def button_maps(cpu, addresses, word, store):
    """Keep transient button writes even when a later draw overwrites the same cells."""
    saved = word(0x04000000), word(0x04000008), word(0x0400000C)
    # Give BG3, BG2 and BG0 separate screen blocks at 0x06030000.
    store(0x04000000, 0x18000000)
    store(0x04000008, (saved[1] & ~0x1F00) | 0x200)
    store(0x0400000C, 0x100)
    start = addresses[overlay(0x02153420)]
    end = addresses[overlay(0x0215359C)] + 0x10C
    writes = []

    def record(uc, access, address, size, value, user):
        # A page turn also writes the border and the next page of text.
        if start <= uc.reg_read(UC_ARM_REG_PC) < end:
            writes.append((address, size, value))

    hook = cpu.hook_add(UC_HOOK_MEM_WRITE, record, begin=0x06000000, end=0x0607FFFF)
    try:
        yield writes
    finally:
        cpu.hook_del(hook)
        store(0x04000000, saved[0])
        store(0x04000008, saved[1])
        store(0x0400000C, saved[2])


def check_button_maps(writes, row, arrow, highlight, tick, turn):
    expected = []

    def button(right, first=None):
        screen = 0x06030800 if right else 0x06030000
        for i in range(12):
            cell = (row + i // 4) * 32 + 14 + i % 4
            expected.append((screen + cell * 2, 2, 0x2080 if first is None else first + i))

    if not arrow and tick == 16:
        button(False)
        button(True)
    # Each 32x24 frame uses twelve 8bpp tiles with screen entry bits 12-15 set to 2.
    pressed = not (tick & 4) if tick else highlight
    button(arrow, (0x2301 if arrow else 0x22E9) + 12 * pressed)
    if turn:
        button(True)
    check("button write count", len(writes), len(expected))
    for i, (actual, wanted) in enumerate(zip(writes, expected)):
        if actual != wanted:
            raise SystemExit(f"tutorial button write {i} {actual}, expected {wanted}")
    writes.clear()


@contextmanager
def tutorial_panel(cpu, addresses, call, store):
    """Supply raw samples to Touch_Update with four raw units per pixel."""
    touch = addresses["gTouch"]
    params = addresses["data_02140000"]
    saved = bytes(cpu.mem_read(touch, 0x3C)), bytes(cpu.mem_read(params, 28))
    cpu.mem_map(0x02FFF000, 0x1000)
    cpu.mem_write(touch, bytes(0x3C))
    cpu.mem_write(params, bytes(28))
    for offset in (8, 20):
        store(params + offset, 1 << 18)
    store(params + 24, 1)
    raw = b""

    def panel(uc, pc, size, name):
        if name == "TP_WaitRawResult":
            uc.mem_write(uc.reg_read(UC_ARM_REG_R0), raw)
            uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def sample(x, y, contact):
        nonlocal raw
        raw = struct.pack("<4H", x * 4, y * 4, contact, 0)
        call(addresses["Touch_Update"] | 1)

    hooks = []
    for name in ("TP_RequestSamplingAsync", "TP_WaitRawResult"):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, panel, name, begin=address, end=address))
    try:
        yield sample
    finally:
        for handle in hooks:
            cpu.hook_del(handle)
        cpu.mem_write(touch, saved[0])
        cpu.mem_write(params, saved[1])
        cpu.mem_unmap(0x02FFF000, 0x1000)


class ControlDraw:
    """Check the BG0 control drawn between dialogue and the next duel callback."""

    def __init__(self, cpu, addresses, word, store, replay):
        self.cpu = cpu
        self.word = word
        self.store = store
        self.replay = replay
        self.panel = addresses["data_ov003_02296df8"]
        self.window = addresses["data_ov003_022952e4"]
        self.frames = 0
        self.tiles = []

    def start(self, arg, buttons):
        check("draw controls owner", arg, self.panel)
        # The input update is skipped. Exercise selection, hold and release in replays.
        self.selected = self.replay and self.frames % 4 in (1, 2)
        check("initial control selection", self.word(self.panel + 0x74), 0)
        if self.selected:
            self.store(self.panel + 0x74, 5)
        self.tiles.clear()
        closing = self.word(self.window + 0x4C) and self.word(self.window + 0x40)
        self.query = not (closing or self.word(self.window + 0x50))
        self.screen = 0x06031000 if buttons else 0x06000000
        self.expected = self.cpu.mem_read(self.screen, 0x840)
        first = 0x70AF if self.selected else 0x70A9
        last = 0x70BE if self.selected else 0x70B5
        for row, tile in enumerate((first, first + 3, last)):
            struct.pack_into("<3H", self.expected, 0x7A + row * 64, tile, tile + 1, tile + 2)

    def finish(self):
        if self.tiles != [(7, 1), (5, 0), (6, 0), (3, int(self.selected))]:
            raise SystemExit(f"tutorial control tile calls: {self.tiles}")
        if self.cpu.mem_read(self.screen, 0x840) != self.expected:
            raise SystemExit(f"tutorial BG0 control tiles or bounds at {self.screen:#x}")
        self.frames += 1
        for offset in range(0x2C, 0x48, 4):
            check("control frame counter", self.word(self.panel + offset), self.frames)
        if self.selected:
            self.store(self.panel + 0x74, 0)


class DuelDraw:
    """Follow the rotation setup and both side queries after the BG0 controls."""

    ROTATE = overlay(0x0214F0C4)
    MATRIX = "func_0203f540"
    QUERY = overlay(0x02151EAC)
    MARKER = "DuelField_SetHandMarkers"
    PASSES = tuple(map(overlay, (0x0216EA6C, 0x0216F678, 0x0216EB90, 0x0216F0BC, 0x0216FA00, 0x0216FB74)))
    HOOKS = (ROTATE, MATRIX, *PASSES, QUERY, MARKER)
    SCREEN = 0x06031000

    def __init__(self, cpu, addresses, word, store, replay):
        self.cpu = cpu
        self.word = word
        self.store = store
        self.replay = replay
        self.owner = addresses["data_ov003_022963f8"]
        self.game = addresses["gGameState"]
        self.player = addresses["data_ov003_02299114"] + 4
        self.manager = addresses["data_ov003_0229444c"]
        self.indices = addresses["data_ov003_02295140"]
        self.window = addresses["data_ov003_022952e4"]
        self.saved = {}
        self.active = False

    def start(self, arg):
        check("duel draw owner", arg, self.owner)
        self.active = True
        self.calls = []
        self.expected = [(self.ROTATE, arg), (self.MATRIX, self.manager), (self.MATRIX, self.manager)]
        for name in self.PASSES:
            if name != overlay(0x0216EB90) or not self.word(self.window):
                self.expected.append((name, arg))
        self.cpu.mem_write(self.indices, b"\xff" * 8)
        self.queried = False

    def prepare_sides(self):
        """Vary the two records only during the final loop, after all earlier draws."""
        self.background = self.cpu.mem_read(self.SCREEN, 0x800)
        self.tiles = self.background.copy()
        self.flags = [0, 0]
        for side in range(2):
            check("initial marker", self.word(self.owner + 0x970 + 4 * side), 0)
        if self.replay:
            self.inject_sides()
        player = self.word(self.player) & 1
        for side in range(2):
            self.expected.append((self.QUERY, self.owner + 0x610 + side * 0x144))
            slot = player ^ side
            enabled = self.flags[slot]
            if self.word(self.owner + 0x970 + 4 * slot) == enabled:
                continue
            self.expected.append((self.MARKER, self.owner, slot, enabled))
            for row in range(2):
                offset = (row + (1 if slot else 23)) * 64
                left = 0x9191 + 2 * row
                tiles = (left, left + 1, left + 0x401, left + 0x400) if enabled else (0x706F,) * 4
                for column, tile in zip((3, 4, 27, 28), tiles):
                    struct.pack_into("<H", self.tiles, offset + 2 * column, tile)

    def inject_sides(self):
        def inject(address, value):
            self.saved[address] = self.word(address)
            self.store(address, value)

        tick = self.word(self.game + 0x38)
        player, selected = tick & 1, (tick >> 1) & 1
        # Cross the > 7 threshold, vary the tag and include an unchanged pair.
        # Count, mode, tag, expected marker and whether the flags already agree.
        cases = (
            (8, 9, 11, 1, False), (7, 9, 11, 0, False), (7, 10, 11, 1, False),
            (8, 9, 10, 0, False), (8, 9, 11, 1, True), (6, 10, 11, 0, False),
        )
        count, mode, tag, marker, unchanged = cases[(tick // 4) % len(cases)]
        inject(self.player, player)
        inject(self.game + 0xB80, mode)
        inject(self.owner + 0x8B8, (tag << 1) | selected)
        for side in range(2):
            inject(self.owner + 0x610 + side * 0x144 + 0x11C, count if side == selected else 9)
            slot = player ^ side
            enabled = marker if side == selected else 0
            self.flags[slot] = enabled
            inject(self.owner + 0x970 + 4 * slot, enabled if unchanged else 1 - enabled)

    def observe(self, name, arg, second, third):
        if name == self.QUERY and not self.queried:
            self.queried = True
            self.prepare_sides()
        self.calls.append((name, arg, second, third) if name == self.MARKER else (name, arg))

    def finish(self):
        self.active = False
        if not self.queried or self.calls != self.expected:
            raise SystemExit(f"duel draw calls {self.calls}, expected {self.expected}")
        for i in range(2):
            check("rotation matrix index", self.word(self.indices + 4 * i), i)
            check("duel marker flag", self.word(self.owner + 0x970 + 4 * i), self.flags[i])
        if self.cpu.mem_read(self.SCREEN, 0x800) != self.tiles:
            raise SystemExit("duel BG0 side marker tiles or bounds")
        if self.replay:
            self.cpu.mem_write(self.SCREEN, bytes(self.background))
            for address, value in self.saved.items():
                self.store(address, value)
            self.saved.clear()


def check_lesson_frames(cpu, addresses, index, call, word, store, files, events,
                        replay_language=None, stylus=False):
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
    replay = replay_language is not None
    managers = oam.LessonOam(cpu, addresses)
    timers = oam.TimerDraw(addresses, word, store, replay)
    controls = ControlDraw(cpu, addresses, word, store, replay)
    duel = DuelDraw(cpu, addresses, word, store, replay)
    buttons = phase.PhaseButtons(cpu, addresses, word, store, call)
    duel_draw = overlay(0x0216E444)
    tile_draw = overlay(0x02178B6C)
    timer_draw = overlay(0x0216E41C)
    timer_calls = {overlay(a): a for a in (0x021466D8, 0x0216D59C, 0x02170860, 0x021BAD9C)}
    if index == 0 and not replay:
        managers.check_capacity(call)
    paged = replay and index == 0
    language = replay_language if replay else index % 7
    settings = addresses["data_0212606c"] + 0x438
    saved = word(settings)
    store(settings, (saved & ~0x700) | (language << 8))
    if stylus:
        store(settings, (word(settings) & ~0x1000) | ((language & 1) << 12))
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
        if name == tile_draw:
            check("control tile owner", arg, controls.panel)
            controls.tiles.append((second, third))
            return
        if name == overlay(0x0217B758):
            controls.start(arg, overlay(0x0215DA58) in linked)
        elif name == duel_draw:
            controls.finish()
            if name in linked:
                duel.start(arg)
        elif name == phase.DRAW and duel.active:
            duel.finish()
            buttons.start(arg)
        elif name == phase.ADVANCE:
            buttons.advances.append((arg, second))
            return
        elif name == overlay(0x02187BF0) and phase.DRAW in linked:
            buttons.finish()
        if name in duel.HOOKS:
            if duel.active:
                duel.observe(name, arg, second, third)
            return
        if name in timer_calls:
            if timer_draw in linked:
                address = timer_calls[name]
                timers.calls.append((address, arg) if address == 0x021BAD9C else address)
            return
        if timer_draw in linked:
            if name == timer_draw:
                timers.start(arg)
            elif name == overlay(0x021688DC):
                timers.finish()
        if name in (overlay(0x02168820), overlay(0x021688DC)):
            check("duel start owner", arg, addresses["data_ov003_022956c4"])
            check("duel start idle", word(arg + 0xCE8), 0)
        if name in oam.FRAME and name in linked:
            managers.observe(name, arg)
            return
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
        0x02168820, 0x021688DC, 0x0217B758,
        0x0219513C, 0x0219D470, 0x021958EC, 0x0219639C, 0x021963EC, 0x02158904,
        0x02153390, 0x02153A6C, 0x021467F0, 0x02158770, 0x021585D0, 0x02159398, 0x0215309C,
        0x02158A64, 0x02153000, 0x02153260, 0x02153420, 0x0215359C, 0x0215D098,
    )}
    observed = linked | {overlay(a) for a in (*UPDATES, *DRAWS, 0x0214586C, 0x021459B0)} | {"Script_Update"}
    observed.update(("CardInfo_DrawPanel", overlay(0x0218C758)))
    observed.add("func_02034b80")
    io = ("RomFile_Init", "RomFile_Open", "RomFile_Seek", "RomFile_Read", "RomFile_Close")
    hooks = []
    for name in observed | set(CARD_CALLS) | {
        tile_draw,
        phase.ADVANCE,
        *duel.HOOKS,
        *oam.FRAME,
        *timer_calls,
        *io,
        overlay(0x0214B490), overlay(0x021C3C3C), overlay(0x0214CC10), overlay(0x0219D320),
        overlay(0x02153E70), overlay(0x021848F8),
    }:
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address))

    def dismiss(value, cursor, writes, check_sprites):
        """Drive the first active choice through opening, selection and fade-out."""
        keys = addresses["gDuelSetup"] + 0x50
        saved_keys = word(keys), word(keys + 4)
        window_calls = (overlay(0x02159F1C), overlay(0x0215DA58))
        linked.update(window_calls)
        linked.update((timer_draw, duel_draw, phase.DRAW))
        linked.update(oam.FRAME)
        # Vary the result independently of the constructor's zero default.
        store(owner + 0x28C, value)
        store(counter, 0xABCDEF)
        check("initial window opacity", word(owner + 0x40), 0)
        check("initial window tick", word(owner + 0x288), 0)
        check("initial delay", word(state + 0x124), 7)
        slots = (0x02153390, 0x02153390)
        update = (*slots, 0x02158770, 0x02158904)
        poll = (*update, 0x021585D0, 0x02158904, 0x02159398)
        row = word(owner + 0x38)
        erase = (0x0215359C, 0x02153260)
        previous = 0
        clock = game + 0x38
        saved_clock = word(clock)
        center = 88 if word(settings) & 0x1000 else 104
        frame_number = 0

        def step(held, calls, opacity, tick, delay, closing=False, *, direction=0, turn=False, drag_out=False):
            nonlocal previous, frame_number
            # The replay calls the stage directly, outside the main frame loop.
            store(clock, frame_number)
            # Previous, held and newly pressed buttons in the duel input snapshot.
            store(keys, previous | (held << 16))
            store(keys + 4, (held & ~previous) | (direction << 16))
            previous = held
            arrow = bool(word(owner + 0x88))
            # Only the enabled slot asks for its dimensions.
            draw = [0x02153420, 0x02153420]
            draw.insert(2 if arrow else 1, 0x02153260)
            visible = opacity >= 8 and not arrow and not drag_out
            if visible:
                draw.insert(0, 0x02153260)
            drawing = (0x0215D098, *draw)
            if not closing:
                drawing = (0x02158770, *drawing)
            if turn:
                drawing = (*drawing, *erase)
            frame(lesson="waiting", window=calls, draw=drawing, turn=turn)
            check_sprites(opacity, visible, row, center, frame_number, timers.expected, buttons.expected)
            frame_number += 1
            highlight = word(owner + (0x2A0 if arrow else 0x274))
            animation = word(owner + 0x2B4) if arrow else tick
            if turn:
                animation = 16  # The continuation already reset the arrow tick.
            check_button_maps(writes, row, arrow, highlight, animation, turn)
            check("window opacity", word(owner + 0x40), opacity)
            check("blend coefficients", word(0x04000050) >> 16, opacity | ((16 - opacity) << 8))
            check("window tick", word(owner + 0x288), tick)
            check("close requested", word(owner + 0x4C), int(closing))
            check("selection delay", word(state + 0x124), delay)
            check("selected value", word(counter), value if closing else 0xABCDEF)
            check("pending message", word(tutorial) & 0xFFFF, 3)
            check("pending cursor", word(tutorial + 8), cursor)
            check("pending counter", word(tutorial + 0x2C), 0xDEADBEEF)

        def tap(arrow):
            # The 19-row window is centered at y=88 or 104. Both buttons occupy row 15.
            top = 132 if language & 1 else 148
            slot = owner + (0x29C if arrow else 0x270)
            hits = (0x02153000,) * (2 if arrow else 1)
            touch = (*poll[:-1], 0x02158A64, *hits, 0x02153260)
            with tutorial_panel(cpu, addresses, call, store) as sample:
                # Drag out and release, then enter from outside and release just inside.
                for x, y, held, highlight in (
                    (112, top, 1, 1), (111, top - 1, 1, 0), (111, top - 1, 0, 0),
                    (144, top + 24, 1, 0), (143, top + 23, 1, 1),
                ):
                    sample(x, y, held)
                    # A miss on OK also checks the disabled arrow slot.
                    scan = touch if arrow or highlight else (*touch, 0x02153000)
                    step(0, scan, 16, 0, 0, drag_out=held and not highlight)
                    check("button highlight", word(slot + 4), highlight)
                    check("idle button tick", word(slot + 24), 0)
                sample(143, top + 23, 0)
                step(0, (*touch, 0x0215309C, "func_02034b80"), 16,
                     0 if arrow else 1, 2 if arrow else 16)
                check("released highlight", word(slot + 4), 0)
                check("selected slot", word(owner + 0x14), int(arrow))

        # Isolate the opacity guard from the opening delay in three lessons.
        early = index in (3, 4, 5)
        if early:
            store(state + 0x124, 0)
        # Press A at opacity 9, hold it across 12, then release and press again.
        for delay, held, opacity in zip(range(6, 0, -1), (0, 0, 0, 1, 1, 0), (3, 6, 9, 12, 15, 16)):
            step(0 if stylus else held, poll if early else update, opacity, 0, 0 if early else delay)
        if stylus:
            tap(True)
        elif paged:
            # A cannot select OK while the arrow owns the only active slot.
            step(1, poll, 16, 0, 0)
            step(0, poll, 16, 0, 0)
            # The right edge alone at +0x54 does not trigger the +0x56 direction test.
            step(0x10, poll, 16, 0, 0)
            step(0, poll, 16, 0, 0)
            check("idle arrow", word(owner + 0x2B4), 0)
            step(0x10, (*poll, 0x0215309C, "func_02034b80"), 16, 0, 2, direction=0x10)
        if paged:
            check("arrow tick", word(owner + 0x2B4), 15)
            check("page still pending", word(owner + 0x88), MESSAGE_COPY + PAGE_BREAKS[language])
            check_next_page(cpu, addresses, word, files, events, language, table,
                            lambda: step(0, update, 16, 0, 1, turn=True))
        if stylus:
            tap(False)
        else:
            step(1, (*poll, 0x0215309C, "func_02034b80"), 16, 1, 16)
        for tick in range(2, 16):
            step(0, update, 16, tick, 17 - tick)
        step(0, (*update, 0x02153A6C, 0x02158904, *erase, *erase), 14, 16, 8, True)
        for delay in range(7, 0, -1):
            step(0, slots, 2 * (delay - 1), 0, delay, True)
        store(clock, saved_clock)
        linked.difference_update((timer_draw, duel_draw, phase.DRAW))
        linked.difference_update(oam.FRAME)
        check_background(cpu, addresses, files, events, word, store,
                         lambda: frame(lesson="waiting", window=(0x021467F0,)))
        linked.difference_update(window_calls)
        store(keys, saved_keys[0])
        store(keys + 4, saved_keys[1])

    def frame(*, ready=False, lesson=None, window=(), draw=(), turn=False):
        calls.clear()
        polls.clear()
        call(word(game), limit=10000000 if opening or turn else 100000)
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
                expected.append("CardInfo_DrawPanel")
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
                if address == 0x0217B758 and controls.query:
                    expected.append(overlay(0x02158904))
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
        check("main phase", word(turn_state(addresses) + 0x48), 2)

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
        if replay:
            # Jump to a real record after queue drain, bypassing the preceding commands.
            check("replay lesson", index, 0 if paged else 10)
            record = 38 if paged else 15
            check("replay message", word(commands + record * 8) >> 16, 20 if paged else 469)
            store(tutorial + 8, commands + record * 8)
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
        call(addresses["Font_SetLanguage"] | 1)
        height = OPENING_HEIGHTS[index]
        if paged:
            check("multi-page style", style, 0)
            height = 105 if language == 6 else 109
        elif replay:
            check("card state style", style, 1)
            height = CARD_STATE_HEIGHTS[language]
        check_window(cpu, addresses, word, events, files, language, style, height,
                     lambda: read_message(record), PAGE_BREAKS[language] if paged else None)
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
        if index < 3 and not paged:
            store(owner + 4, (0x0D, 0x20, 0x25)[index])
            frame(lesson="waiting")
        else:
            buttons.load(files, events)
            if paged and language == 0 and not stylus:
                buttons.hit_test()
            buttons.prepare(replay_language)
            with button_maps(cpu, addresses, word, store) as writes, dialogue_sprites(
                cpu, addresses, word, files, events, style, managers
            ) as check_sprites:
                dismiss(value, cursor, writes, check_sprites)
            check("closed status", word(owner), 0)
            check("closed type", word(owner + 4), 0)
        check("dismissed message state", word(tutorial) & 0xFFFF, 1)
        check("dismissed message cursor", word(tutorial + 8), cursor)
        check("dismissed message counter", word(tutorial + 0x2C), (value + 1) & 0xFFFFFFFF)
        store(counter, saved_counter)

        if replay and not paged:
            check("after card state message", word(cursor) >> 16, 470)
            read_message(record)
        elif paged or index in (2, 5, 8, 10, 16):
            opcode = word(cursor) & 0xFFFF
            frame(lesson="command")
            if paged:
                check("after multi-page message", opcode, 0x27)
                check("queued follow-up", word(active) & 0xFFFF, opcode)
            elif index in (2, 10):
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


def check_next_page(cpu, addresses, word, files, events, language, table, run_frame):
    """Trace the arrow from the last update tick to the second layout and OK."""
    owner = addresses["data_ov003_022952e4"]
    page = addresses["gTextPage"]
    offset, length = struct.unpack_from("<II", table, 20 * 8)
    message = table[offset:offset + length].split(b"\0", 1)[0]
    split = PAGE_BREAKS[language]
    if not split < len(message) < length <= 1024 or offset + length > len(table):
        raise SystemExit("invalid two-page tutorial message 20")
    draw = overlay(0x0215DA58)
    border, advance = overlay(0x02155CE0), overlay(0x02157994)
    expected = [draw, border, advance, "TextPage_DrawFW8bppOutlined", "GX_LoadBGPltt"]
    calls = []

    def trace(uc, pc, size, name):
        calls.append(name)
        arg, second, third = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        if name == draw:
            check("page request", word(owner + 0x90), 1)
            return
        if name == border:
            check("redraw owner", arg, owner)
            check("redraw border row", second, 19)
            check("last arrow tick", word(owner + 0x2B4), 16)
            check("page request consumed", word(owner + 0x90), 0)
            return
        elif name == advance:
            check("continuation owner", arg, owner)
            check("continuation copy", word(owner + 0x84), MESSAGE_COPY)
            return
        elif name == "TextPage_DrawFW8bppOutlined":
            check("second layout", arg, page)
            check("first unread byte", second, MESSAGE_COPY + split)
            check("text tile destination", third, 0x06002040)
            if uc.mem_read(second, len(message) - split + 1) != message[split:] + b"\0":
                raise SystemExit("continuation text differs from the original message")
            return
        else:
            check("text palette", arg, addresses["gTextGrayPalette"])
            check("palette offset", second, 0)
            check("palette size", third, 32)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    with (
        dialogue_graphics(cpu, addresses, word, files, events, 19, expected, trace),
        font_reads(cpu, addresses, files, language),
    ):
        run_frame()
    if calls != expected:
        raise SystemExit(f"continuation calls {calls}, expected {expected}")
    check("second page height", word(page + 0x10), SECOND_HEIGHTS[language])
    check("second page end", word(page + 0x44), MESSAGE_COPY + len(message))
    check("no more pages", word(owner + 0x88), 0)
    check("OK index", word(owner + 0x14), 0)
    check("OK enabled", word(owner + 0x270), 1)
    check("arrow disabled", word(owner + 0x29C), 0)
    check("arrow reset", word(owner + 0x2B4), 0)
