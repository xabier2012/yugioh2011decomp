"""Follow the opposing field effect from command 0x29 to its linked record."""

import bgtiles
import ntbg
from check_effect_display import play_effect
from check_phase_display import SUB_OBJ, display_transfers, display_uploads
from check_shift import check
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3


def check_nested_effects(buttons, calls, files, events):
    """Drive the linked notification pair directly, separate from the single-effect draw."""
    addr, cpu, word, store = buttons.addresses, buttons.cpu, buttons.word, buttons.store
    field = addr["data_ov003_022963f8"]
    guard = addr["data_ov003_0228fa60"]
    state = addr["data_ov003_022943f8"]
    display = buttons.start_state
    check("initial display mode", word(guard), 9)
    check("initial pending display", word(state + 0x150), 0)
    check("deferred display gate", word(state + 0x14C), 0)
    check("initial effect level", word(field + 0x90C), 0)
    store(buttons.player, 0)
    store(field + 0x72C, 9)
    store(field + 0x730, 2)
    store(field + 0x8EC, 0xFFFFFFFF)
    store(field + 0x8F0, 0xA5A5A5A5)

    def notify(number, side, slot, level, *, sound=False):
        calls.clear()
        args = (number, side, slot, level)
        for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            cpu.reg_write(reg, value)
        buttons.call(addr["func_ov003_0219c99c"] | 1)
        check("effect notification", cpu.reg_read(UC_ARM_REG_R0), 1)
        expected = [("notify", *args)]
        if sound:
            expected.append(("sound", 0x199, 0xFFFFFFFF, 0, 1))
        if calls != expected:
            raise SystemExit(f"effect chain {calls}, expected {expected}")
        check("effect list guard", word(field + 0x8F0), 0xA5A5A5A5)

    notify(51, 0, 4, 1)
    check("first source", word(field + 0x8EC), 0xFFFF0008)
    check("single effect level", word(field + 0x90C), 0)
    notify(51, 1, 11, 2, sound=True)
    check("second source maps slot 11 to 16", word(field + 0x8EC), 0x00210008)
    check("nested effect level", word(field + 0x90C), 2)
    check("nested effect count", word(field + 0x96C), 2)
    check("opening motion", word(field + 0x910), 16)

    # A mismatched level selects the source without popping the top entry.
    notify(52, 0, 4, 1)
    check("early selection", word(field + 0x8B8), 0x00084008)
    check("unchanged level", word(field + 0x90C), 2)
    check("unchanged motion", word(field + 0x910), 16)
    check("no pending display", word(state + 0x150), 0)
    notify(52, 1, 11, 2, sound=True)
    # The visible hand uses the local player and index 2 + floor(min(9, 7) / 2).
    check("hand selection and source", word(field + 0x8B8), 0x01600156)
    check("hand selection copy", word(field + 0x8BC) & 0xFFFF, 0x156)
    check("remaining level", word(field + 0x90C), 1)
    check("closing motion", word(field + 0x910), 0xFFFFFFF0)
    check("chain display", word(display), 6)
    check("chain display argument", word(display + 4), 5)
    check("pending display", word(state + 0x150), 6)

    # Mode 5 suppresses the deferred request, but the display still starts.
    store(display, 0)
    store(state + 0x150, 0)
    card_mode = addr["sCardInfoDisplay"] + 0x30
    panel = addr["sCardInfoPanel"] + 4
    saved = {site: word(site) for site in (guard, card_mode, panel, addr["gLastTileSize"])}
    store(guard, 5)
    try:
        notify(52, 0, 4, 1, sound=True)
        check("last selection", word(field + 0x8B8), 0x00084008)
        check("empty chain", word(field + 0x90C), 0)
        check("saved effect count", word(field + 0x96C), 2)
        check("saved sources", word(field + 0x8EC), 0x00210008)
        check("last display", word(display), 6)
        check("suppressed request", word(state + 0x150), 0)

        # With the gate open, closing level two in mode 4 reloads the sub OBJ numbers.
        store(guard, 4)
        store(card_mode, 4)
        store(panel, 0)
        store(state + 0x14C, 1)
        notify(51, 1, 11, 2, sound=True)
        path = "/Duel2D/num_font0_128.LZ5bg"
        raw = ntbg.decode(files[path.lower()])
        sheet, offset = bgtiles.object_layout(raw, *ntbg.blocks(raw)[b"OBJD"])
        check("number tiles", sheet.byte_count, 0x700)
        buffer = 0x023B0000
        transfers = [
            ("File_Load", path, buffer, raw),
            (SUB_OBJ, buffer + offset, 0x8B80, raw[offset:]),
            ("release", buffer),
        ]
        with display_uploads(buttons, events, transfers, "func_ov003_0214656c", []):
            notify(52, 1, 11, 2, sound=True)
        check("display mode after reload", word(guard), 5)
        check("card mode after reload", word(card_mode), 5)
        check("number tile upload", word(addr["gLastTileSize"]), sheet.byte_count)
        check("immediate request", word(state + 0x150), 0)
    finally:
        for site, value in saved.items():
            store(site, value)


def resolve_draw_effect(buttons, update, passes, player, slot, files, events):
    addr, word, cpu = buttons.addresses, buttons.word, buttons.cpu
    queue = addr["data_ov003_02299b68"]
    active = addr["data_ov003_02299b60"]
    control = addr["data_ov003_0229a360"]
    effects = addr["data_ov003_0229a9fc"]
    dispatch = addr["data_ov003_0229aafc"]
    entry = addr["data_ov003_0229a7fc"]
    window = addr["data_ov003_0229ab7c"] + 0x18
    table = addr["data_ov003_0229d33c"]
    players = addr["data_ov003_0229ac94"]
    side = player ^ 1
    source = (side << 15) | (slot << 16)
    icons = ("notify", 38, 0, 0, 0)
    genre = ("genre", 0x5580)

    def command(base, number, arguments):
        check("effect command", word(base), number)
        check("effect arguments", word(base + 4), arguments)

    def poll(*calls, queued=0, busy=0):
        update(1, 8, phase=0, expected=calls, queued=queued, busy=busy, limit=500000)
        check("effect window", word(window), 1)
        check("pending effect consumed", word(effects + 0x54), 0)

    def handlers(response, resolution):
        check("effect response handler", word(dispatch + 0x5C), response)
        check("effect resolution handler", word(dispatch + 0x64), resolution)

    # Move the pending effect to the active list, then display its source.
    handlers(0, 0)
    with display_transfers(buttons, files, events, player):
        poll(icons, genre)
    handlers(1, 0)
    command(active, source | 0x29, 0x1001B)
    check("effect card and slot", word(entry), 0x1DA5 | side << 16 | slot << 24)
    check("initial effect state", word(entry + 4), 0x101)
    check("initial effect count", word(entry + 8), 0)
    poll()
    poll(queued=1)
    check("current effect", word(effects + 0x50), entry)
    command(queue, source | 0x0800002D, 0x1DA5)
    poll(busy=1)
    command(active, source | 0x0800002D, 0x1DA5)
    check("effect display step", word(control + 16), 1)
    poll(("notify", 71, side, 0x8000, 4), ("artwork", 0), busy=1)
    check("effect display step", word(control + 16), 2)
    # The notification uses a generic location (0x20) for side one in this setup.
    location = 0x21 if side else slot << 1
    poll(("notify", 34, 0x4000 | location, 0x1DA5, 0), busy=1)
    check("effect display step", word(control + 16), 3)
    play_effect(buttons, poll, side, slot, files, events)
    poll()
    poll()
    check("active effect state", word(entry + 4), 0x01000101)
    check("active effect count", word(entry + 8), 1)

    # The effect opens its own response pair before the regular step 9 scans.
    poll(queued=1)
    command(queue, source | 0x10, 0x10000)
    # Watch writes even when the new value equals the original (side zero, slot zero).
    field = addr["data_ov003_022963f8"]
    position = side | slot << 1
    selected = 0x17 if side else 0x4000 | location
    writes = []

    def observe(uc, access, site, size, value, data):
        writes.append((site - field, size, value))

    def notify(number, expected, *extra, busy=0):
        writes.clear()
        handle = cpu.hook_add(UC_HOOK_MEM_WRITE, observe, begin=field + 0x8B8, end=field + 0x910 + 3)
        try:
            poll(("notify", number, side, slot, 1), *extra, busy=busy)
        finally:
            cpu.hook_del(handle)
        if writes != expected:
            raise SystemExit(f"effect {number} writes {writes}, expected {expected}")
        check("saved effect position", word(field + 0x8EC) & 0xFFFF, position)
        check("single effect level", word(field + 0x90C), 0)

    def selection(visible, source):
        check("visible selection and source", word(field + 0x8B8), visible | source << 16)
        check("copied selection", word(field + 0x8BC) & 0xFFFF, visible)

    selection(selected, location)
    notify(51, [(0x8EC, 2, position)], busy=1)
    selection(selected, location)
    command(active, source | 0x10, 0x10000)
    poll(genre)
    passes(1, 8, 6, effect=True)
    handlers(0, 1)
    check("response handler final step", word(dispatch + 0x60), 15)
    poll()
    poll(queued=1)
    command(queue, source | 0x11, 0x11DA5)
    selection(selected, location)
    check("position across both responses", word(field + 0x8EC) & 0xFFFF, position)
    restored = 0x4000 | position
    notify(52, [(0x8B8, 2, restored), (0x8BA, 2, position), (0x8BC, 2, restored)], genre)
    selection(restored, position)
    command(active, source | 0x11, 0x11DA5)
    for _ in range(3):
        poll()
    poll(queued=2)
    check("resolution queue step", word(dispatch + 0x68), 100)
    command(queue, source | 0x12, 0x10000)
    command(queue + 8, 0x010B0035, 0x1FA5)

    # Command 0x35 always targets side zero, slot 11 here. Its chain
    # already contains record 1 when that side drew the card.
    head = players + 11 * 0x14 + 0x3E
    first = bytes(cpu.mem_read(table + 10, 10))
    check("existing effect record", word(table + 10), 0x11911)
    check("slot 11 head", word(head) & 0xFFFF, int(player == 0))
    check("first record tail", word(table + 18) & 0xFFFF, 0)
    with display_transfers(buttons, files, events, player):
        poll(icons, queued=1)
    command(active, source | 0x12, 0x10000)
    command(queue, 0x010B0035, 0x1FA5)
    with display_transfers(buttons, files, events, player):
        poll(icons)
    command(active, 0x010B0035, 0x1FA5)
    check("updated slot 11 head", word(head) & 0xFFFF, 1 if player == 0 else 2)
    if cpu.mem_read(table + 10, 8) != first[:8]:
        raise SystemExit("existing effect record changed")
    check("next effect record", word(table + 18) & 0xFFFF, 2 if player == 0 else 0)
    if cpu.mem_read(table + 20, 10) != b"\xA5\x1F\x01" + bytes(7):
        raise SystemExit("unexpected effect record for 0x1FA5")
    poll(genre)
    poll()
    poll()
    handlers(0, 0)
    check("resolution final step", word(dispatch + 0x68), 104)
