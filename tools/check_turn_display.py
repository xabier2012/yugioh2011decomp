"""Follow notification 6 from End through the localized turn banner and into Draw."""

import struct
from contextlib import contextmanager

import bgmap
import bgtiles
import ntbg
from check_draw_icon import LANGUAGES
from check_phase_display import (
    MAIN_OBJ,
    MAIN_PALETTE,
    MAIN_TILES,
    MAP,
    SCRATCH,
    display_uploads,
    phase_transfers,
)
from check_shift import check
from duel_state import query_state, turn_state
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
)

INPUT = 0x023C8000
PALETTE = 0x050002E0
BANNER = "func_ov003_02160fcc"


def turn_transfers(files, maps, windows):
    # Both maps are live at once. The decoder releases each compressed input immediately.
    for path, packed, raw, member in maps:
        yield "File_Load", path, member, None
        yield "Heap_Alloc", member, len(raw)
        yield "Heap_Alloc", INPUT, len(packed)
        yield "release", INPUT
    for i, (_, _, raw, member) in enumerate(maps):
        grid = bgmap.layout(raw)
        if (grid.width, grid.height, grid.depth) != (32, 4, 8):
            raise SystemExit("unexpected turn map dimensions")
        cells = struct.unpack_from("<128H", raw, grid.start)
        base = (0x10C0, 0x1240)[i]
        yield "Heap_Alloc", SCRATCH, 0x2000
        yield ("GX_LoadBG2Scr", MAP)[i], SCRATCH, 0, struct.pack("<128H", *(base + v for v in cells))
        yield "release", SCRATCH
        block, length = ntbg.blocks(raw)[b"BGDT"]
        tiles = raw[grid.tile_start:block + length]
        yield ("GX_LoadBG2Char", MAIN_TILES)[i], member + grid.tile_start, (0x3000, 0x9000)[i], tiles
        yield "release", member

    for path, raw, member in windows:
        yield "File_Load", path, member, raw
    for i, (_, raw, member) in enumerate(windows):
        if i == 0:
            sheet, pos = bgtiles.object_layout(raw, *ntbg.blocks(raw)[b"OBJD"])
            check("turn window tiles", sheet.byte_count, 0x1000)
            yield MAIN_PALETTE, member + 0x1C, 0xE0, raw[0x1C:0x3C]
            yield MAIN_OBJ, member + pos, 0x15D80, raw[pos:pos + sheet.byte_count]
        yield MAIN_PALETTE, member + 0x1C, 0x100 + 32 * i, raw[0x1C:0x3C]
        yield "release", member
    yield from phase_transfers(0, files, False, restore_only=True)


@contextmanager
def localized_files(buttons, maps, language, *, parts=(), fallback=False):
    """Supply text ranges and compressed graphics after language substitution."""
    cpu, addr = buttons.cpu, buttons.addresses
    profile = addr["gSaveProfile"] + 0x2438
    saved = buttons.word(profile)
    requests = []
    for path, offset, data in parts:
        dest = addr["sCardNameBuffer" if path.startswith("bin2/CARD_") else "sCardTextBuffer"]
        requests.extend((
            ("RomFile_Init", None), ("RomFile_Open", path.replace("#", LANGUAGES[language])),
            ("RomFile_Seek", offset), ("DC_FlushRange", (dest, len(data))),
            ("RomFile_Read", (dest, data)), ("RomFile_Close", None),
        ))
    for path, packed, _, _ in maps:
        requests.extend((
            ("RomFile_Init", None), ("RomFile_Open", path.replace("#", LANGUAGES[language])),
        ))
        if fallback and "#" in path:
            requests.append(("RomFile_Open", path.replace("#", "e")))
        requests.extend((
            ("RomFile_GetSize", len(packed)), ("RomFile_Read", (None, packed[:4])),
            ("func_0207c488", len(packed)), ("RomFile_Seek", 0),
            ("RomFile_Read", (INPUT, packed)), ("RomFile_Close", None),
        ))
    handle = None

    def intercept(uc, pc, size, name):
        nonlocal handle
        a, b, c = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == "DC_FlushRange" and (not requests or requests[0][0] != name):
            return
        if name != "DC_StoreRange":
            if not requests or requests[0][0] != name:
                raise SystemExit(f"unexpected localized file operation {name}")
            _, value = requests.pop(0)
            if name == "RomFile_Init":
                handle = a
            elif name == "DC_FlushRange":
                check("text buffer", a, value[0])
                check("text flush length", b, value[1])
            elif name == "func_0207c488":
                check("graphics heap alignment", b, 4)
                result = value
            elif a != handle:
                raise SystemExit("changed localized file handle")
            elif name == "RomFile_Open":
                if uc.mem_read(b, len(value) + 1) != value.encode() + b"\0":
                    raise SystemExit(f"expected localized path {value}")
                result = int(requests[0][0] != "RomFile_Open")
            elif name == "RomFile_GetSize":
                result = value
            elif name == "RomFile_Seek":
                check("absolute seek", c, 0)
                check("file offset", b, value)
            elif name == "RomFile_Read":
                dest, payload = value
                check("localized read length", c, len(payload))
                if dest is not None:
                    check("localized destination", b, dest)
                uc.mem_write(b, payload)
                result = c
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    try:
        buttons.store(profile, (saved & ~0x700) | language << 8)
        for name in {op for op, _ in requests} | {"DC_StoreRange"}:
            pc = addr[name]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))
        yield
        if requests:
            raise SystemExit(f"missing localized file operation {requests[0][0]}")
        for path, _, raw, member in maps:
            if cpu.mem_read(member, len(raw)) != raw:
                raise SystemExit(f"graphics decompression mismatch for {path}")
    finally:
        buttons.store(profile, saved)
        for handle_id in hooks:
            cpu.hook_del(handle_id)


def mix_palette(first, second, step, *, duration=8):
    """Interpolate each RGB555 channel with signed division toward zero."""
    # Index zero stays transparent and is never written by the blend loop.
    colors = [struct.unpack_from("<H", first)[0]]
    entries = struct.Struct(f"<{len(first) // 2}H")
    for a, b in zip(entries.unpack(first)[1:], entries.unpack(second)[1:], strict=True):
        color = 0
        for shift in (0, 5, 10):
            start, end = (a >> shift) & 31, (b >> shift) & 31
            color |= (start + int((end - start) * step / duration)) << shift
        colors.append(color)
    return entries.pack(*colors)


@contextmanager
def palette_writes(cpu):
    """Include neighboring banks so an extra write of the existing color also fails."""
    writes = []

    def observe(uc, access, address, size, value, data):
        writes.append((address, size))

    hook = cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=0x05000200, end=0x050003FF)
    try:
        yield writes
    finally:
        cpu.hook_del(hook)


def check_frame(buttons, tick, sprites, palettes, writes):
    cpu, word = buttons.cpu, buttons.word
    state = buttons.start_state
    hud = buttons.addresses["data_ov003_022972d4"]
    check("turn banner state", word(state), 5 if tick <= 56 else 0)
    check("turn banner clock", word(state + 8), tick if tick <= 56 else 0)
    check("turn side timer", word(hud + 28), 256 - 4 * tick)
    check("turn phase timer", word(hud + 32), max(256 - 8 * tick, 0))
    expected = [(PALETTE + 2 * i, 2) for i in range(1, 16)] if 17 <= tick <= 24 else []
    if writes != expected:
        raise SystemExit(f"turn palette writes at tick {tick}: {writes}")
    check("turn sprite count", len(sprites), 4 if 1 <= tick <= 55 else 0)
    for i, (attr0, attr1, attr2) in enumerate(sprites):
        check("turn window mode", attr0, 0x4050 if 17 <= tick <= 40 else 0x4450)
        check("turn window x", attr1, 0xC000 + 64 * i)
        check("turn window tile", attr2, 0x76BB + 8 * i)

    if tick > 56:
        check("turn backgrounds off", word(0x04000000) & 0xC00, 0)
        check("turn blend disabled", word(0x04000050) & 0xFFFF, 0)
        return
    layers = 4 if tick < 16 else 12 if tick < 40 else 8
    check("turn backgrounds", word(0x04000000) & 0xC00, layers << 8)
    step = min(8, max(0, tick - 16))
    alpha = tick if tick <= 16 else 16 - 2 * step if tick < 40 else 56 - tick
    blend = 0x3F44 if tick < 40 else 0x3F48
    check("turn blend", word(0x04000050), blend | alpha << 16 | (16 - alpha) << 24)
    if cpu.mem_read(PALETTE, 32) != mix_palette(*palettes, step):
        raise SystemExit(f"turn palette mismatch at tick {tick}")

    # The two layers move together around the same fixed point at (128, 16).
    if tick == 0:
        scale, y = 0x240, 22
    elif tick <= 16:
        scale, y = 0x1C0 - 12 * tick, -203 + 124 * tick // 16
    else:
        elapsed = max(0, tick - 40)
        scale, y = 0x100 + 12 * elapsed, -79 + 123 * elapsed // 16
    matrix = struct.pack("<4h2i", scale, 0, 0, scale, 128 * (256 - scale), 4096 + (y - 16) * scale)
    for name in ("data_ov003_02294484", "data_ov003_02294494"):
        if cpu.mem_read(buttons.addresses[name], 16) != matrix:
            raise SystemExit(f"turn transform mismatch at {name}, tick {tick}")


@contextmanager
def turn_scans(buttons, other):
    """Watch the empty-field scan at the indirect call and check its argument order."""
    cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
    scan = addr["func_ov003_022481c0"]
    table = addr["data_ov003_02275510"]
    duel = turn_state(addr)
    pending = query_state(addr) + 0x18
    visits = []

    def observe(uc, pc, size, data):
        if pc == scan:
            visits.append((word(pending), word(duel + 0x38), word(buttons.start_state), []))
        else:
            visits[-1][3].append((uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R0)))

    rows = list(struct.iter_unpack("<II", cpu.mem_read(table, 181 * 8)))
    check("turn scan callbacks", len({target for target, _ in rows}), 67)
    if any(not target & 1 for target, _ in rows):
        raise SystemExit("turn scan lost a Thumb target")
    hooks = []
    try:
        for pc in (scan, scan + 0x54):
            hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc))
        yield
        # The controlled field starts with side zero at +0x38. Only matching sides scan.
        if visits != [(1, 0, 5, [] if other else rows), (1, other, 0, rows), (0, other, 0, [])]:
            raise SystemExit(f"turn scan mismatch: {[(a, b, c, len(v)) for a, b, c, v in visits]}")
    finally:
        for hook in hooks:
            cpu.hook_del(hook)


def turn_display(buttons, update, files, events, player, language):
    """Play the switch to the opposing side and poll command 2 until Draw."""
    addr, word = buttons.addresses, buttons.word
    queue = addr["data_ov003_02299b68"]
    active = addr["data_ov003_02299b60"]
    other = player ^ 1
    with turn_scans(buttons, other):
        play_banner(buttons, update, files, events, player, language)
        update(1, 0, phase=7)
        check("completed wait", word(active), 2 | other << 15)
        update(1, 1, phase=7, queued=1)
        check("queued Draw", word(queue), 10 | other << 15)
        check("Draw arguments", word(queue + 4), 0)


def play_banner(buttons, update, files, events, player, language):
    cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
    hud = addr["data_ov003_022972d4"]
    duel = turn_state(addr)
    queue = addr["data_ov003_02299b68"]
    active = addr["data_ov003_02299b60"]
    other = player ^ 1
    maps, windows = [], []
    for i, suffix in enumerate("ab"):
        path = f"/duel2d/nextturn_#_{suffix}_2011.LZ5bg"
        packed = files[path.lower().replace("#", LANGUAGES[language])]
        raw = ntbg.decode(packed)
        if max(len(raw), len(packed)) > 0x4000:
            raise SystemExit(f"oversized turn map {path}")
        maps.append((path, packed, raw, 0x023B0000 + i * 0x4000))
        path = f"/duel2d/nextturn_wnd_{suffix}.LZ5bg"
        windows.append((path, ntbg.decode(files[path.lower()]), 0x023B8000 + i * 0x4000))

    palettes = [raw[0x1C:0x3C] for _, raw, _ in windows]
    transfers = list(turn_transfers(files, maps, windows))
    offsets = [0xD8, 0xE8, 0x1FC, 0x20C]
    check("turn starts at End", word(hud + 16), 5)
    check("outgoing player", word(hud + 12), player)
    uploads = display_uploads(buttons, events, transfers, BANNER, offsets)
    with uploads as (_, sprites), palette_writes(cpu) as writes:
        with localized_files(buttons, maps, language):
            update(0, 1, phase=7, queued=1, limit=550000, expected=(
                ("notify", 6, other, 0, 0), ("sound", 96, 0xFFFFFFFF, 0, 1),
            ))
        check("turn command", word(active), 4 | player << 15)
        check("turn arguments", word(active + 4), 0)
        check("queued wait", word(queue), 2 | other << 15)
        check("wait arguments", word(queue + 4), 0)
        check("next player", word(duel + 0x34), other)
        check("next turn", word(duel + 0x40), 2)
        check("turn owner", word(buttons.owner), other)
        check("turn HUD owner", word(hud + 12), other)
        check("turn HUD phase", word(hud + 16), 7)
        check("previous HUD phase", word(hud + 20), 5)
        check_frame(buttons, 0, sprites, palettes, writes)
        for tick in range(1, 65):
            writes.clear()
            update(0, 1, phase=7, busy=1)
            check("active wait", word(active), 2 | other << 15)
            check("active wait arguments", word(active + 4), 0)
            sprites.clear()
            for owner, name in ((hud, "func_ov003_02185690"), (buttons.start_state - 0xCE8, "func_ov003_02168820")):
                cpu.reg_write(UC_ARM_REG_R0, owner)
                buttons.call(addr[name], limit=150000)
            check_frame(buttons, tick, sprites, palettes, writes)
