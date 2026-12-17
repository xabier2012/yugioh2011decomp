"""Follow the opposing field effect from command 0x29 to its linked record."""

from check_effect_display import play_effect
from check_phase_display import display_transfers
from check_shift import check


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
    poll(("notify", 51, side, slot, 1), busy=1)
    command(active, source | 0x10, 0x10000)
    poll(genre)
    passes(1, 8, 6, effect=True)
    handlers(0, 1)
    check("response handler final step", word(dispatch + 0x60), 15)
    poll()
    poll(queued=1)
    command(queue, source | 0x11, 0x11DA5)
    poll(("notify", 52, side, slot, 1), genre)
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
