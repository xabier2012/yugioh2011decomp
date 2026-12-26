"""Follow live Draw, Main and Battle prompts through icon loading and field selection."""

from contextlib import contextmanager

import bgtiles
import ntbg
from check_phase_display import MAIN_OBJ, MAIN_PALETTE
from check_shift import check
from duel_state import query_state
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R5,
    UC_ARM_REG_R8,
)

LOADER = "func_ov003_0216d1b4"
ICON = "/Duel2D/draw_icon_#_2011.LZ5bg"
CURSOR = "/Duel2D/cursor_sel_2011.LZ5bg"
LANGUAGES = "jegfisk"
OUTPUT = 0x023B0000
INPUT = 0x023B4000


def draw_scans(buttons, player):
    """The live zone test scans positions 12 through 14 for the acting side."""
    table = buttons.addresses["data_ov003_0228ddf8"]
    for zone, rows in ((12, ()), (13, range(6)), (14, (*range(6, 9), *range(15, 60)))):
        for flag in (0x100, 0x200):
            mask = flag | zone
            yield "dispatch", player, 0xFFFE, mask, 0x56B
            yield "scan", player, 0, mask
            for row in rows:
                yield "speed", buttons.word(table + 16 * row)


@contextmanager
def icon_load(buttons, files, events, language, stream, *, cursor=False, upload=False):
    """Run File_Load and both LZ paths with ROM members at the RomFile boundary."""
    cpu, addr = buttons.cpu, buttons.addresses
    path = CURSOR if cursor else ICON
    paths = [path.replace("#", LANGUAGES[language])]
    # The European archive lacks the Japanese icon. The linked loader must retry in English.
    if not cursor and language == 0:
        if paths[0].lower() in files:
            raise SystemExit("unexpected Japanese draw icon")
        paths.append(path.replace("#", "e"))
    packed = files[paths[-1].lower()]
    raw = ntbg.decode(packed)
    sheet, pos = bgtiles.object_layout(raw, *ntbg.blocks(raw)[b"OBJD"])
    check("draw tile size", sheet.byte_count, 0x800)
    check("draw tile depth", sheet.depth, 4 if cursor else 8)
    tiles = raw[pos:pos + sheet.byte_count]
    capacity = 256 if stream else len(packed)
    if max(len(raw), capacity) + 32 > INPUT - OUTPUT:
        raise SystemExit("oversized draw asset")
    guard = b"\xA5" * 16
    destination = 0x06400000 + 0x15D80
    if upload:
        cpu.mem_write(destination - 16, guard + b"\xCC" * len(tiles) + guard)
    for dest, size in ((OUTPUT, len(raw)), (INPUT, capacity)):
        cpu.mem_write(dest - 16, guard + b"\xCC" * size + guard)

    # The full decoder rewinds to the header. Streaming resumes after it.
    reads = [(0, 4)]
    reads.extend((start, min(capacity, len(packed) - start))
                 for start in range(4 if stream else 0, len(packed), capacity))
    allocations = [(len(raw), OUTPUT), (capacity, INPUT)]
    calls = []
    offset = 0
    handle = None

    def intercept(uc, pc, size, name):
        nonlocal offset, handle
        a, b, c = (uc.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == "File_Load":
            check("draw load caller", uc.reg_read(UC_ARM_REG_LR), addr[LOADER] + 0x38)
            if uc.mem_read(a, len(path) + 1) != path.encode() + b"\0" or (b, c) != (4, 0):
                raise SystemExit(f"expected draw asset {path} with alignment 4 and group 0")
            calls.append(name)
            return
        if name.startswith("RomFile_"):
            if name == "RomFile_Init":
                handle = a
            if a != handle:
                raise SystemExit("uninitialized or changed draw file handle")
            if name == "RomFile_Open":
                target = bytes(uc.mem_read(b, 40)).split(b"\0", 1)[0].decode("ascii")
                if not paths or target != paths.pop(0):
                    raise SystemExit(f"unexpected draw path {target}")
                result = int(target.lower() in files)
            elif name == "RomFile_GetSize":
                result = len(packed)
            elif name == "RomFile_Seek":
                check("absolute draw seek", c, 0)
                offset = b
            elif name == "RomFile_Read":
                if not reads or reads.pop(0) != (offset, c):
                    raise SystemExit(f"unexpected draw read of {c} at {offset}")
                if offset or c != 4:
                    check("draw input address", b, INPUT)
                uc.mem_write(b, packed[offset:offset + c])
                offset += c
                result = c
            elif name == "RomFile_Close":
                calls.append(name)
        elif name == "Heap_Alloc":
            if not allocations or (b, c) != (4, 0):
                raise SystemExit("unexpected draw allocation")
            length, result = allocations.pop(0)
            check("draw allocation size", a, length)
        elif name == "func_0207c488":
            check("draw heap alignment", b, 4)
            result = capacity
        elif name == MAIN_PALETTE:
            raise SystemExit("unexpected draw palette upload")
        elif name == MAIN_OBJ:
            check("draw tile source", a, OUTPUT + pos)
            check("draw tile destination", b, 0x15D80)
            check("draw tile length", c, len(tiles))
            if uc.mem_read(a, c) != tiles or events != [("buffer", INPUT)]:
                raise SystemExit("draw tile bytes or compressed buffer lifetime")
            calls.append(name)
            if upload:
                return  # The hand fixture maps OBJ VRAM and selects the CPU transfer.
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    profile = addr["gSaveProfile"] + 0x2438
    saved = buttons.word(profile)
    try:
        buttons.store(profile, (saved & ~0x700) | language << 8)
        for name in (
            "File_Load", "RomFile_Init", "RomFile_Open", "RomFile_GetSize", "RomFile_Seek",
            "RomFile_Read", "RomFile_Close", "Heap_Alloc", "func_0207c488", "DC_StoreRange",
            "DC_FlushRange", MAIN_PALETTE, MAIN_OBJ,
        ):
            pc = addr[name]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))
        yield tiles
        if paths or reads or allocations or calls != ["File_Load", "RomFile_Close", MAIN_OBJ]:
            raise SystemExit(f"incomplete draw load for {path}: {calls}")
        if events != [("buffer", INPUT), ("buffer", OUTPUT)]:
            raise SystemExit(f"draw releases {events}")
        events.clear()
        if upload and cpu.mem_read(destination - 16, len(tiles) + 32) != guard + tiles + guard:
            raise SystemExit("draw icon VRAM transfer or bounds")
        if cpu.mem_read(OUTPUT - 16, len(raw) + 32) != guard + raw + guard:
            raise SystemExit("draw decompression or buffer bounds")
        if cpu.mem_read(INPUT - 16, 16) != guard or cpu.mem_read(INPUT + capacity, 16) != guard:
            raise SystemExit("draw compressed buffer bounds")
    finally:
        buttons.store(profile, saved)
        for hook in hooks:
            cpu.hook_del(hook)


def phase_prompt(buttons, update, player, phase, files, events):
    """Main and Battle clear the field masks without selecting another zone."""
    cpu, addr, word, store = buttons.cpu, buttons.addresses, buttons.word, buttons.store
    controls = addr["data_ov003_02296df8"]
    query = query_state(addr)
    field = addr["data_ov003_022963f8"]
    state = addr["data_ov003_022943f8"]
    kind, step, mask = {2: (2, 3, 0x28), 3: (3, 22, 0x30), 4: (2, 3, 0x20)}[phase]
    check("controls before prompt", word(controls), 0)
    check("pending phase query", word(query + 0x4C), kind)
    check("phase query side", word(query + 0x74), player)
    check("phase query before notification", word(query + 0x54), 0)
    selection = word(field + 0x8B8)
    # Seed stale values so even the first prompt must reset the controls and both masks.
    store(state + 0x1B8, 0)
    for side in range(2):
        store(field + 0x8B0 + side * 4, 1 << side)
        store(controls + 0x78 + side * 4, side + 1)
    for i in range(7):
        store(controls + 0x48 + i * 4, i)

    seen = []

    def observe(uc, pc, size, name):
        seen.append((name, uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)))

    hooks = []
    try:
        for name, pc in (
            ("enable", addr["func_ov003_0217a078"]),
            ("load", addr[LOADER]),
            ("field", addr["func_ov003_0216d24c"]),
            ("zone", addr["func_ov003_0224bc40"]),
        ):
            hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))
        with icon_load(buttons, files, events, 1, stream=bool(player), cursor=True):
            update(3, step, phase=phase, expected=(("notify", 4, kind, 0, 0),))
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
    if seen != [("enable", controls, 1), ("load", field, 0), ("field", field, 1)]:
        raise SystemExit(f"unexpected phase prompt calls {seen}")
    check("phase controls enabled", word(controls), 1)
    check("phase control flags", word(controls + 12) & 0x3E, 0x3E)
    check("phase input active", word(state + 0x1B8), 1)
    for side in range(2):
        check("phase field mask", word(field + 0x8B0 + side * 4), 0)
        check("phase control reset", word(controls + 0x78 + side * 4), 0)
    for i in range(7):
        check("phase control entry", word(controls + 0x48 + i * 4), 0xFFFFFFFF)
    check("phase field selection", word(field + 0x8B8), selection)
    check("phase query ready", word(query + 0x54), 1)
    buttons.call(addr["func_ov003_0224c448"] | 1)
    check("phase buttons available", cpu.reg_read(UC_ARM_REG_R0), 1)
    buttons.call(addr["func_ov003_0224c46c"] | 1)
    check("phase button mask", cpu.reg_read(UC_ARM_REG_R0), mask)


def draw_prompt(buttons, update, player, files, events):
    """Let notification 4 enable the controls, load the icon and select the new player's deck."""
    addr, word, store = buttons.addresses, buttons.word, buttons.store
    controls = addr["data_ov003_02296df8"]
    query = query_state(addr) + 0x4C
    field = addr["data_ov003_022963f8"]
    expected = (("notify", 4, 1, 0, 0xFFFFFFFF), *draw_scans(buttons, player))
    check("controls before draw", word(controls), 0)
    # With a nonempty zone 12 the query returns bit 1 alone. The field must
    # discard that bit before deciding which position gets the cursor.
    count = addr["gDuelState"] + player * 0xB3C + 0x18
    check("initial zone 12 count", word(count), 0)
    seen = []

    def zone_result(uc, pc, size, data):
        side, zone, flags = (uc.reg_read(reg) for reg in (UC_ARM_REG_R8, UC_ARM_REG_R5, UC_ARM_REG_R0))
        seen.append((side, zone, flags))

    result = addr["func_ov003_0216d24c"] + 0x84
    hook = buttons.cpu.hook_add(UC_HOOK_CODE, zone_result, begin=result, end=result)
    try:
        store(count, 1)
        with icon_load(buttons, files, events, 0, stream=bool(player)):
            update(1, 7, phase=0, expected=expected)
    finally:
        store(count, 0)
        buttons.cpu.hook_del(hook)
    flags = {(player, 12): 2, (player, 13): 0x1000}
    zones = [(side, zone) for side in range(2) for zone in range(15) if zone != 11]
    if sorted(seen) != [(side, zone, flags.get((side, zone), 0)) for side, zone in zones]:
        raise SystemExit(f"unexpected draw zone flags {seen}")
    check("controls after draw", word(controls), 1)
    check("draw query type", word(query), 1)
    for side in range(2):
        check("draw field mask", word(field + 0x8B0 + side * 4), 1 << 13 if side == player else 0)
    zone = 13 << 1 | player
    check("draw deck selection", word(field + 0x8B8), zone << 16 | 0x4000 | zone)

    # Exercise the remaining languages and each false arm of the icon predicate.
    def reload_icon():
        buttons.cpu.reg_write(UC_ARM_REG_R0, field)
        # Streaming crosses the default instruction limit in the linked LZ decoder.
        buttons.call(addr[LOADER], limit=200000)

    try:
        for language in range(1, len(LANGUAGES)):
            with icon_load(buttons, files, events, language, stream=bool(player)):
                reload_icon()
        for enabled, kind in ((0, 1), (1, 2)):
            store(controls, enabled)
            store(query, kind)
            with icon_load(buttons, files, events, 0, stream=bool(player), cursor=True):
                reload_icon()
    finally:
        store(controls, 1)
        store(query, 1)
