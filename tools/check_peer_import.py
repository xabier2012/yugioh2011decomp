"""Run the four-peer import loop and save a result from the resulting list."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import ARGS, expect
from check_download_results import (
    COUNTS,
    DATA,
    TAG,
    cartridge,
    record,
    reload_records,
    request_download,
    resolve,
    seed,
)
from check_rpg_paths import STACK
from check_shift import destination, overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)

DUELIST = 0x64
DECK = 0xDC
IMPORT = "Duelist_ImportPeer"


def load_overlay(root, table, save, name):
    start = table[name][1]
    code = (root / f"build/arm9_{name}.bin").read_bytes()
    save.cpu.mem_write(start, code)
    save.cpu.ctl_remove_cache(start, start + len(code))


def imported(slot, source, counts=(0, 0, 0), tag=0):
    """Mode 3 expires at the last second of 2099."""
    image = bytearray(len(source))
    image[0] = slot
    expiry = 12 | (31 << 4) | (23 << 9) | (59 << 14) | (59 << 20)
    struct.pack_into("<II", image, 4, expiry, 99)
    image[DATA:TAG] = source[DATA:TAG]
    image[COUNTS:COUNTS + 3] = bytes(counts)
    image[TAG] = tag
    return bytes(image)


def check_local(root, table):
    """Exercise the separate local setup callback with the connection state supplied."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        cpu, addr = save.cpu, save.addr
        duelists = addr["data_ov006_02255978"]
        decks = addr["data_ov006_02255b08"]
        expect("setup callback", save.word(addr["data_ov006_021d0d90"]), addr["Duelist_PrepareLocalPeer"])
        events = []

        def intercept(cpu, pc, size, name):
            arg = cpu.reg_read(UC_ARM_REG_R0)
            if name == "DuelSetup_SetPlayer":
                events.append(("setup", arg))
            elif name == "Link_Send":
                peer, kind, buf, size = (cpu.reg_read(reg) for reg in ARGS)
                expect("local destination", (peer, kind), (4, 2))
                events.append(("send", bytes(cpu.mem_read(buf, size))))
            cpu.reg_write(UC_ARM_REG_R0, replies.get(name, 0))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        for name in ("func_020101f8", "func_02011b08", "DuelSetup_SetPlayer", "Link_Send"):
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        for ready, role, slot in ((0, 0, None), (1, 0, 1), (1, 1, 0)):
            replies = {"func_020101f8": ready, "func_02011b08": role}
            events.clear()
            cpu.mem_write(ARGUMENT, bytes(0x4C))
            cpu.mem_write(save.profile + 0xE0, b"\x51")
            cpu.mem_write(duelists, b"\xcc" * (4 * DUELIST))
            cpu.mem_write(decks, b"\xcc" * (4 * DECK))
            expect("setup return", save.call("Duelist_PrepareLocalPeer", ARGUMENT, thumb=False), 1)
            expect("setup events", [e[0] for e in events], [] if not ready else ["setup", "send"])
            if ready:
                expect("configured slot", events[0][1], slot)
                packet = events[1][1]
                expect("local profile field and code", packet[0x33:0x35], b"\x51\0")
                expect("no saved limit list", save.word(ARGUMENT + 0x44) & 0xFFFF, 0xFFFF)
            expect("local slot", save.word(ARGUMENT + 0x10), slot or 0)
            step = cpu.mem_read(addr["data_ov006_021d0da8"], 8) if ready else bytes(8)
            expect("next step", cpu.mem_read(ARGUMENT + 0x38, 8), step)
            for i in range(4):
                profile = cpu.mem_read(duelists + i * DUELIST, DUELIST)
                deck = cpu.mem_read(decks + i * DECK, DECK)
                if i == slot:
                    expect("local field and code", profile[0x32:0x34], b"\x51\0")
                    expect("deck copied", deck[0], 0)
                else:
                    expect("untouched profile", profile, b"\xcc" * DUELIST)
                    expect("untouched deck", deck, b"\xcc" * DECK)


def named_deck(slot, second):
    """Use distinct values in all three card arrays, including unused side and extra entries."""
    deck = bytearray(DECK)
    base = 4000 + 500 * second + slot * 100
    count = (59, 40, 40, 60)[slot]
    deck[0] = 2
    deck[1:4] = f"D{slot}{int(second)}".encode()
    struct.pack_into("<HB", deck, 0x16, base, int(slot != 1))
    struct.pack_into("<3I", deck, 0x1C, count, 1, 1)
    struct.pack_into(f"<{count}H", deck, 0x28, *range(base, base + count))
    struct.pack_into("<30H", deck, 0xA0, *range(base + 60, base + 90))
    return bytes(deck)


def receive_decks(save):
    """Pass message 4 from the linked sender to the receiver in a different order."""
    cpu, addr = save.cpu, save.addr
    order = (3, 1, 0, 2)
    packets = []
    blocks = []
    first, second = deck_tables(save)
    state = ARGUMENT + 0x4000
    cpu.mem_write(state, bytes(0x100))
    save.store(state + 8, 4)
    save.store(addr["gGameState"] + 0xBB0, 0)

    def radio(cpu, pc, size, name):
        if name == "PeerStream_WriteBlock":
            blocks.append(cpu.reg_read(ARGS[2]))
            return
        peer, kind, buf, length = (cpu.reg_read(reg) for reg in ARGS)
        if name == "Link_Send":
            expect("deck destination", (peer, kind), (0, 2))
            packets.append(bytes(cpu.mem_read(buf, length)))
            result = 1
        else:
            expect("deck request", (kind, length), (2, 1024))
            packet = packets[order[peer]]
            cpu.mem_write(buf, packet)
            result = len(packet)
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    with ExitStack() as hooks:
        for name in ("Link_Send", "Link_Receive", "PeerStream_WriteBlock"):
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, radio, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        for slot in range(4):
            save.store(state + 0x10, slot)
            cpu.mem_write(ARGUMENT, named_deck(slot, False))
            save.call("DuelSetup_SetDeck", slot, ARGUMENT)
            cpu.mem_write(save.call("Save_GetMode1Deck"), named_deck(slot, True))
            blocks.clear()
            expect("send decks", save.call("func_ov006_021580c0", state, thumb=False), 1)
            count = named_deck(slot, False)[0x1C]
            expect("two sets of deck blocks", blocks[:8], [21, 2 * count, 30, 30] * 2)
        expect("sent decks", len(packets), 4)
        cpu.mem_write(STACK - 0x1000, bytes(0x1000))
        expect("receive decks", save.call("func_ov006_0215a350", state, thumb=False), 1)
    expect("processed decks", save.word(state + 0x48), 4)

    # The receiver reuses the same two stack buffers across all four messages.
    for table, other in ((first, False), (second, True)):
        previous = bytes(DECK)
        for slot in order:
            deck = named_deck(slot, other)
            end = 0x28 + deck[0x1C] * 2
            expected = deck[:end] + previous[end:0xA0] + deck[0xA0:]
            actual = cpu.mem_read(table + slot * DECK, DECK)
            expect(f"received deck {slot}, second={other}", actual, expected)
            previous = expected
    return bytes(cpu.mem_read(first, 4 * DECK)), bytes(cpu.mem_read(second, 4 * DECK))


def deck_tables(save):
    return save.addr["data_ov006_02255b08"], save.addr["data_ov006_02255e78"]


def receive_peers(save, peers, clear):
    """Use a local message as the envelope for supplied profiles, then exchange both decks."""
    cpu, addr = save.cpu, save.addr
    messages = []
    received = []
    duelists = addr["data_ov006_02255978"]
    save.store(ARGUMENT + 8, 4)
    save.store(ARGUMENT + 0x44, 3)
    cpu.mem_write(duelists, bytes(4 * DUELIST))

    def radio(cpu, pc, size, name):
        peer, kind, buf, length = (cpu.reg_read(reg) for reg in ARGS)
        result = 1
        if name == "Link_Send":
            expect("outgoing message", (peer, kind, length), (3, 2, 103))
            messages.append(bytes(cpu.mem_read(buf, length)))
        elif name == "Link_Receive":
            expect("incoming request", (peer, kind, length), (len(received), 2, 1024))
            received.append(peer)
            packet = messages[0][:1] + peers[peer][DATA:DATA + DUELIST] + messages[0][-2:]
            cpu.mem_write(buf, packet)
            result = len(packet)
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    with ExitStack() as hooks:
        for name in ("Link_Send", "Link_Receive", "func_ov006_02156ac4"):
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, radio, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        cpu.mem_write(save.profile + 0xE0, b"\x51")
        expect("send profile", save.call("func_ov006_02158458", ARGUMENT, thumb=False), 1)
        expect("sent profiles", len(messages), 1)
        packet = messages[0]
        expect("message framing", packet[:1] + packet[-2:], b"\x80\xe4\x02")
        expect("local field and code", packet[0x33:0x35], b"\x51\0")
        expect("receive profiles", save.call("func_ov006_0215a350", ARGUMENT, thumb=False), 1)
        expect("received slots", received, list(range(4)))

    first, second = receive_decks(save)
    decoded = []
    for i, peer in enumerate(peers):
        profile = bytearray(peer[DATA:DATA + DUELIST])
        profile[0x27] = 0  # The receiver skips this byte in the cleared destination.
        expect(f"received profile {i}", cpu.mem_read(duelists + i * DUELIST, DUELIST), profile)
        deck = named_deck(i, False) if clear else first[i * DECK:(i + 1) * DECK]
        decoded.append(peer[:DATA] + profile + deck + peer[TAG:])
    return decoded, (first, second)


def check_loop(root, table, strict, separate, protect, clear):
    reject = strict or protect
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        cpu, addr = save.cpu, save.addr
        load_overlay(root, table, save, "ov006")
        seed(save, [])
        loop = addr["func_ov006_02164020"]
        for pc in (addr["func_ov006_0215dba8"] + 0x2B8, loop + 0xB4):
            expect("peer call", destination("arm_call", pc, save.word(pc)), addr[IMPORT])

        # Two different identities, a local peer to skip, then a different
        # identity for code 10. Only peer 1 passes the action 0x2001 filter.
        peers = [
            record(0, 10, 123, (8, 9, 10)), record(1, 0, 456, (11, 12, 13)),
            record(0, 20, 789, (14, 15, 16)), record(0, 10, 456, (17, 18, 19)),
        ]
        duelists = addr["data_ov006_02255978"]
        decks = addr["data_ov006_02255b08"]
        peers, received = receive_peers(save, peers, clear)

        calls = []
        written = []

        def observe(cpu, pc, size, name):
            args = tuple(cpu.reg_read(reg) for reg in ARGS)
            calls.append((name, args[1:3] if name == IMPORT else args[1:]))
            if name == "Save_WriteDownload" and args[2] == 3:
                written.append(bytes(cpu.mem_read(args[0] + DUELIST, DECK)))

        for name in (IMPORT, "Save_WriteDownload"):
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        save.store(ARGUMENT + 0x2078, ARGUMENT + 0x3000)
        save.store(ARGUMENT + 0x3010, 2)

        def skip_prompt(cpu, pc, size, name):
            cpu.reg_write(UC_ARM_REG_R0, 0)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        with ExitStack() as prompt:
            for name in ("GameText_Get", "func_ov006_02191f94"):
                pc = addr[name]
                hook = cpu.hook_add(UC_HOOK_CODE, skip_prompt, name, begin=pc, end=pc)
                prompt.callback(cpu.hook_del, hook)
            cpu.mem_write(ARGUMENT + 0x2027, b"\x01")
            cpu.reg_write(UC_ARM_REG_R10, ARGUMENT)
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            save.replay.run(loop + 0x2C, loop + 0xC4, limit=8000000)
        save.check_io("peer loop")
        expected = []
        for i in (0, 1, 3):
            expected.append((IMPORT, (duelists + i * DUELIST, decks + i * DECK)))
            if i != 3 or not reject:
                expected.append(("Save_WriteDownload", (0, 3, 0)))
        expect("loop calls", calls, expected)
        for slot, data in zip((0, 1) if reject else (0, 1, 3), written, strict=True):
            deck = peers[slot][DATA + DUELIST:TAG]
            expect(f"saved deck {slot} size", len(data), len(deck))
            for offset, (got, want) in enumerate(zip(data, deck)):
                if got != want:
                    raise SystemExit(f"saved deck {slot} byte {offset:#x}: got {got:#x}, expected {want:#x}")
        for site, data in zip(deck_tables(save), received):
            expect("received decks unchanged", cpu.mem_read(site, len(data)), data)
        size = 0x12C + 28 * strict + 68 * protect + (36 - 4 * protect) * clear
        expect("import size", addr["func_ov006_02155e20"] - addr[IMPORT], size)
        records = [imported(0, peers[0 if reject else 3]), imported(1, peers[1])]
        generation = 3 if reject else 4
        reload_records(root, save.backup, records, generation)

        # The result dialog reads ID 1, but the writer searches again.
        load_overlay(root, table, save, "ov007")
        request_download(save, 0x2001, [(1, records[1])])
        resolve(save, 1, 7, 1)
        expect("result write", calls[len(expected):], [("Save_WriteDownload", (0, 2, 0))])
        target = int(reject or separate)
        update = bytearray(records[target])
        update[DATA:TAG] = records[1][DATA:TAG]
        update[COUNTS] += 1
        records[target] = bytes(update)
        reload_records(root, save.backup, records, generation + 2)
        print(f"{root} peer loop: {generation - 1} writes, two records, win saved to ID {target}")


def check_owner(root, table, protect, code, *, duplicate=False):
    """The first coded destination can differ from the first matching identity."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        records = [record(0, code, 123, (8, 9, 10))]
        if duplicate:
            records.append(record(1, code, 789, (5, 6, 7)))
        seed(save, records)
        before = save.backup.copy()
        incoming = record(1, code, 789, (98, 99, 254))
        save.cpu.mem_write(ARGUMENT, incoming[DATA:TAG])
        result = save.call(IMPORT, 0, ARGUMENT, ARGUMENT + DUELIST, 0, thumb=False)
        generation = 1 + len(records)
        if protect and code:
            expect("different code owner", result, 0xFFFFFFFF)
            expect("owner rejection leaves save intact", save.backup == before, True)
        else:
            expect("different identities", result, 0)
            generation += 1
            if code:
                counts = (5, 6, 7) if duplicate else (0, 0, 0)
                records[0] = imported(0, incoming, counts, records[0][TAG])
            else:
                records.append(imported(1, incoming))
        reload_records(root, save.backup, records, generation)


def check_pair(root, table, strict, old, new):
    """The first identity match supplies counters even if a different code would append."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        counts = (8, 9, 10)
        previous = record(0, old, 123, counts)
        incoming = record(1, new, 123, (98, 99, 254))
        save.cpu.mem_write(save.profile + 0x88, struct.pack("<3I", 3 << 11, 456, 0))
        seed(save, [previous])
        before = save.backup.copy()

        def run(peer):
            save.cpu.mem_write(ARGUMENT, peer[DATA:TAG])
            return save.call(IMPORT, 0, ARGUMENT, ARGUMENT + DUELIST, 0, thumb=False)

        expect("own identity", run(record(1, new, 456, counts)), 0xFFFFFFFF)
        expect("self leaves save intact", save.backup == before, True)
        rejected = strict and old != new
        expect(f"code {old} to {new}", run(incoming), 0xFFFFFFFF if rejected else 0)
        if rejected:
            expect("rejection leaves save intact", save.backup == before, True)
            reload_records(root, save.backup, [previous], 2)
        elif new and new != old:
            reload_records(root, save.backup, [previous, imported(1, incoming, counts)], 3)
        else:
            reload_records(root, save.backup, [imported(0, incoming, counts, previous[TAG])], 3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--clear-unused", action="store_true", help="expect zeroed unused main cards on import")
    parser.add_argument("--protect-owner", action="store_true", help="reject a code owned by another identity")
    parser.add_argument("--same-code", action="store_true", help="expect rejection of mismatched peer codes")
    parser.add_argument("--separate-coded", action="store_true", help="expect separate mode 2 result keys")
    args = parser.parse_args()
    for link in args.links:
        table = overlays((link / "yugioh2011_eur.nds").read_bytes())
        check_local(link, table)
        check_owner(link, table, args.protect_owner, 10)
        check_owner(link, table, args.protect_owner, 10, duplicate=True)
        check_owner(link, table, args.protect_owner, 0)
        check_loop(link, table, args.same_code, args.separate_coded, args.protect_owner, args.clear_unused)
        for old, new in ((10, 0), (0, 10), (10, 20), (10, 10), (0, 0)):
            check_pair(link, table, args.same_code, old, new)
        print(f"{link} OK: local setup, profiles, paired decks, clear unused {args.clear_unused}, "
              "code owners, self, five code pairs, counters, tags, expiry and reload")
