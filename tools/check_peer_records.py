"""Check overlay 6 type 3 record growth, close and cartridge reload on ARM."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_download_results import cartridge, seed
from check_peer_import import fill_to, load_overlay
from check_shift import overlays
from check_story_save import ARGUMENT
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1

STATE = ARGUMENT
BUFFER = ARGUMENT + 0x3000
CONTEXT = ARGUMENT + 0x6000
SIZE = 128
SLOTS = 64
EMPTY = bytes(SLOTS * SIZE)


def record(generation):
    row = bytearray(SIZE)
    struct.pack_into("<I", row, 12, generation)
    row[0x5C] = 1
    row[0x5E:0x61] = bytes([generation, 4, 5])
    return bytes(row)


def no_writes(save, before):
    expect("no cartridge writes", all(kind == "read" for kind, _, _ in save.transfers), True)
    expect("unchanged cartridge", save.backup == before, True)


def reload_records(root, backup, image, free, generation):
    with ExitStack() as hooks:
        reader = cartridge(root, hooks)
        # An exact block payload has a zero-length tail before the CRC.
        reader.allow_empty_reads = True
        reader.backup[:] = backup
        expect("load", reader.call("Save_Load"), 1)
        no_writes(reader, backup)
        expect("directory generation", reader.word(reader.addr["gSaveDirectoryGeneration"]) & 0xFFFF, generation)
        expect("remaining blocks", reader.call("Save_CountAvailableBlocks"), free)
        count = sum(image[0x5C::SIZE])
        reader.call("Save_GetType3Usage", STATE, STATE + 4)
        expect("stored records", reader.word(STATE), count)
        expect("blocks including checksums", reader.word(STATE + 4), 2 * count)
        reader.cpu.mem_write(BUFFER, b"\xff" * len(EMPTY))
        expect("read records", reader.call("Save_ReadRecords3", BUFFER), int(count > 0))
        expect("all slots after reload", reader.cpu.mem_read(BUFFER, len(EMPTY)) == image, True)
        no_writes(reader, backup)


def check_save(root, table, margin, free, count, *, existing=False, connected=True):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        save.allow_empty_reads = True
        load_overlay(root, table, save, "ov006")
        seed(save, [])
        original = record(1) + EMPTY[SIZE:] if existing else EMPTY
        if existing:
            save.cpu.mem_write(BUFFER, original)
            expect("seed existing record", save.call("Save_WriteRecords3", BUFFER), 1)
        generation = fill_to(save, free)
        before = save.backup.copy()
        # A connection with no identity changes still compacts the last slot.
        save.store(save.addr["data_020ac1d0"] + 4, 0x80000001)
        save.store(save.addr["data_020b4c0c"] + 0x18, CONTEXT if connected else 0)
        save.store(save.addr["data_020b4d30"], 0)
        save.store(CONTEXT + 0x128, 0x1A5)
        save.cpu.mem_write(STATE, struct.pack("<II", 1, BUFFER) + b"\xff" * SLOTS)
        rows = b"".join(record(i + 2) for i in range(count))
        image = rows[:-SIZE] + bytes((SLOTS - count) * SIZE) + rows[-SIZE:]
        save.cpu.mem_write(BUFFER, image + bytes(SIZE))
        growth = count - int(existing)
        accepted = growth <= 0 or free >= 2 * growth + margin
        result = save.call("PeerRecords_Save", STATE, thumb=False)
        expect(f"{free} available, growth {growth}", result, int(accepted))
        if not accepted:
            no_writes(save, before)
        expect("pending", save.word(STATE), int(not accepted))
        expect("context flags", save.word(CONTEXT + 0x128), 0xA5 if accepted and connected else 0x1A5)
        if connected and count:
            image = rows + EMPTY[len(rows):]
            expect("last slot remap", save.cpu.mem_read(STATE + 8 + SLOTS - 1, 1)[0], count - 1)
        expect("in-memory slots", save.cpu.mem_read(BUFFER, len(EMPTY)) == image, True)
        reload_records(root, save.backup, image if accepted else original,
                       free - 2 * growth if accepted else free, generation + int(accepted))


def check_close(root, table, free):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        seed(save, [])
        generation = fill_to(save, free)
        save.store(save.addr["data_020ac1d0"] + 4, 0x80000001)
        before = save.backup.copy()
        save.cpu.mem_write(STATE, bytes(8 + SLOTS))
        expect("missing table", save.call("PeerRecords_Save", STATE, thumb=False), 0)
        no_writes(save, before)
        for pending in (0, 1):
            save.store(STATE, pending)
            save.call("PeerRecords_Reset", STATE, thumb=False)
            buffer = save.word(STATE + 4)
            expect("allocated", buffer != 0, True)
            save.cpu.mem_write(buffer, b"\xff" * len(EMPTY))
            save.call("PeerRecords_Reset", STATE, thumb=False)
            expect("reuse", save.word(STATE + 4), buffer)
            expect("reset all slots", save.cpu.mem_read(buffer, len(EMPTY)) == EMPTY, True)
            save.cpu.mem_write(buffer, record(7))
            save.call("PeerRecords_Close", STATE, thumb=False)
            if pending and free >= 3:
                reload_records(root, save.backup, record(7) + EMPTY[SIZE:], free - 2, generation + 1)
            else:
                no_writes(save, before)
            expect("pending after close", save.word(STATE), 0)
            expect("released table", save.word(STATE + 4), 0)
            save.call("PeerRecords_Free", STATE, thumb=False)


def setup_session(save, count):
    session = ARGUMENT + 0x10000
    statuses, messages = session + 0x594, session + 0x694
    save.store(save.addr["data_020b69e4"], session)
    save.store(session + 0x580, 2 | (count << 24))
    save.store(session + 0x58C, statuses)
    save.store(session + 0x590, messages)
    return session, statuses, messages


def check_session(root, table):
    """Check the sender boundary and the span of a sparse list with no saved table."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        save.store(save.addr["data_02130bd8"] + 12, 0)
        expect("offline send", save.call("Link_SendProfile", BUFFER), 0)

        def send(cpu, pc, size, data):
            expect("profile address", cpu.reg_read(UC_ARM_REG_R0), BUFFER)
            expect("profile size", cpu.reg_read(UC_ARM_REG_R1), 48)
            cpu.reg_write(UC_ARM_REG_R0, 1)
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        target = save.addr["func_0205dc6c"]
        hooks.callback(save.cpu.hook_del, save.cpu.hook_add(UC_HOOK_CODE, send, begin=target, end=target))
        expect("sender result", save.call("Link_SendProfile", BUFFER), 1)
        save.store(save.addr["data_020b69e4"], 0)
        expect("no session", save.call("Link_GetProfileSpan"), 0)
        state = save.call("PeerRecords_GetState", thumb=False)
        save.store(state + 4, 0)
        session, statuses, messages = setup_session(save, 4)
        # One missing status, then a state override and an invalid trailing message.
        for i, (status, size) in enumerate(((1, 48), (0, 48), (6, 48), (1, 47))):
            save.cpu.mem_write(statuses + 4 * i, bytes([63, status, 2, 1]))
            save.store(messages + 0x104 * i, 1)
            save.store(messages + 0x104 * i + 0x100, size)
        expect("span includes hole", save.call("Link_GetProfileSpan"), 3)
        for index, result, word in ((0, 1, 1), (1, 0, 0), (2, 1, 6), (3, 0, 0), (4, 0, 0)):
            save.store(BUFFER, 99)
            expect("profile status", save.call("Link_ReadPeerProfile", index, BUFFER), result)
            expect("first word", save.word(BUFFER), word)
        save.cpu.mem_write(statuses + 11, b"\x02")
        expect("equal status counters", save.call("Link_ReadPeerProfile", 2, BUFFER), 1)
        expect("state retained", save.word(BUFFER), 1)
        save.store(session + 0x590, 0)
        expect("no message storage", save.call("Link_GetProfileSpan"), 0)


def read_list(save, hooks, timeout=120):
    """Use the mode 2 scan and list builder, skipping the final UI notification."""
    exchange, view = ARGUMENT + 0x1000, ARGUMENT + 0x8000
    save.store(save.addr["data_020b4bf0"], 2)
    save.store(exchange + 0x14, 2)

    def notify(cpu, pc, size, data):
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    target = save.addr["func_ov006_02156ac4"]
    hooks.callback(save.cpu.hook_del, save.cpu.hook_add(UC_HOOK_CODE, notify, begin=target, end=target))
    expect("mode 2 scan", save.call("func_ov006_02158720", exchange, thumb=False), 1)
    expect("list span", save.word(exchange + 4), 1)
    expect("scan span", save.word(exchange + 0x54), 1)
    node = view + 0x1914
    save.cpu.mem_write(view, bytes(0x2100))
    save.store(view + 0x2078, exchange)
    save.call("PeerList_Init", view, thumb=False)
    save.call("PeerList_Update", view, thumb=False)
    expect("list count", save.word(view + 0x1904), 1)
    expect("list head", save.word(view + 0x190C), node)
    expect("index and timer", save.word(node + 0x30), timeout << 16)
    return node


def check_list_timeout(root, table, timeout):
    """Age an actual mode 2 entry without resetting its list between updates."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        cpu = save.cpu
        save.store(save.call("PeerRecords_GetState", thumb=False) + 4, 0)
        _, statuses, message = setup_session(save, 1)
        cpu.mem_write(statuses, bytes([63, 1, 0, 0]))
        profile = struct.pack("<I", 1) + bytes(range(4, 48))
        cpu.mem_write(message, profile)
        save.store(message + 0x100, len(profile))
        first = read_list(save, hooks, timeout)
        view = first - 0x1914
        exchange = save.word(view + 0x2078)
        profiles = save.addr["gPeerProfiles"]
        pool = [first + i * 0x38 for i in range(32)]

        def update(span):
            save.store(exchange + 4, span)
            save.call("PeerList_Update", view, thumb=False)

        def chain(offset):
            nodes = []
            node = save.word(view + offset)
            while node:
                if node not in pool or node in nodes:
                    raise SystemExit(f"invalid or repeated node {node:#x}")
                nodes.append(node)
                node = save.word(node + 0x34)
            return nodes

        def check_order(active, free):
            expect("active count", save.word(view + 0x1904), len(active))
            expect("active order", chain(0x190C), active)
            expect("free order", chain(0x1910), free)
            for i, node in enumerate(active):
                expect("list position", save.call("PeerList_At", view, i, thumb=False), node)

        def check_first(remaining, state):
            expect("profile and timer", cpu.mem_read(first, 52),
                   struct.pack("<I", state) + profile[4:] + struct.pack("<hh", 0, remaining))

        check_order(pool[:1], pool[1:])
        check_first(timeout, 1)
        # A refresh with one update left must not recycle the node.
        for remaining in range(timeout - 1, 0, -1):
            update(0)
            check_first(remaining, 7)
        update(1)
        check_first(timeout, 1)
        check_order(pool[:1], pool[1:])
        for remaining in reversed(range(timeout)):
            update(0)
            check_first(remaining, 7)
        check_order(pool[:1], pool[1:])
        update(0)
        check_order([], pool[1:] + pool[:1])
        expect("released state", save.word(first), 0)
        expect("released index and timer", save.word(first + 0x30), 0xFFFFFFFF)

        # The next free nodes take slots 0 and 2. State 5 bypasses the countdown.
        cpu.mem_write(profiles, profile + bytes(48) + struct.pack("<I", 5) + profile[4:])
        update(3)
        check_order(pool[1:3], pool[3:] + pool[:1])
        expect("sparse index", save.word(pool[2] + 0x30), timeout << 16 | 2)
        update(0)
        check_order(pool[1:2], pool[3:] + [first, pool[2]])
        expect("neighbor still present", save.word(pool[1] + 0x30), (timeout - 1) << 16)
        # Fill the other 31 slots, then refresh a full list without reordering it.
        full = b"".join(struct.pack("<II", 1, i) + profile[8:] for i in range(32))
        cpu.mem_write(profiles, full)
        order = [pool[1], *pool[3:], first, pool[2]]
        for _ in range(2):
            update(32)
            check_order(order, [])
            for i, node in enumerate(order):
                expect("full list profile", cpu.mem_read(node, 52),
                       full[i * 48:(i + 1) * 48] + struct.pack("<hh", i, timeout))
        expect("source message unchanged", cpu.mem_read(message, 48), profile)
        expect("no cartridge transfers", save.transfers, [])


def check_profile(root, table, renames, change, keep_options):
    """Feed main one received profile, follow it into overlay 6, close and reload."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        save.allow_empty_reads = True
        load_overlay(root, table, save, "ov006")
        seed(save, [])
        # Start with a sparse list. Refresh compacts slot 63 before checking the profile.
        old = bytearray(record(3))
        old[0x10:0x26] = b"\x01" + b"Original\0".ljust(21, b".")
        old[0x58:0x5C] = b"ABCD"
        old[0x62] = 9
        original = EMPTY[:-SIZE] + old
        save.cpu.mem_write(BUFFER, original + bytes(SIZE))
        expect("seed slot 63", save.call("Save_WriteRecords3", BUFFER), 1)
        generation = save.word(save.addr["gSaveDirectoryGeneration"]) & 0xFFFF
        free = save.call("Save_CountAvailableBlocks")
        before = save.backup.copy()

        state = save.call("PeerRecords_GetState", thumb=False)
        save.cpu.mem_write(state, bytes(8) + b"\xff" * SLOTS)
        save.call("PeerRecords_Reset", state, thumb=False)
        buffer = save.word(state + 4)
        expect("load peer table", save.call("Save_ReadRecords3", buffer), 1)
        save.store(save.addr["data_020ac1d0"] + 4, 0x80000001)
        save.store(save.addr["data_020b4c0c"] + 0x18, CONTEXT)
        save.store(save.addr["data_020b4d30"], 0)
        save.store(CONTEXT + 0x128, 0xA5)
        save.store(CONTEXT + 0xF0, CONTEXT + 0x200)
        save.cpu.mem_write(CONTEXT + 0x200, bytes(SLOTS * 12))

        # The receiver stores 0x30 bytes of profile in a 0x104-byte message.
        _, status, message = setup_session(save, 1)
        save.cpu.mem_write(status, bytes([62 if change == "unmapped" else 63, 1, 0, 0]))
        profile = bytearray(0x30)
        profile[0] = 1
        profile[0x2B:] = b"wxyz!"
        profile[0x14] = 2 if change == "language" else 1
        names = {"short": b"New", "limit": b"01234567890123456789", "unterminated": b"X" * 21}
        name = names.get(change, b"Original")
        profile[0x16:0x2B] = name.ljust(21, b"\0")
        appearance = {"appearance": 8, "face": 12, "third": 14}
        if change in appearance:
            profile[appearance[change]] = 1
        save.cpu.mem_write(message, bytes(profile) + bytes(0xD0) + struct.pack("<I", len(profile)))
        if change in ("options", "unmapped", "face"):
            out = read_list(save, hooks)
        else:
            out = ARGUMENT + 0xB00
            expect("receive profile", save.call("Link_ReadPeerProfile", 0, out), 1)
        expect("message intact", save.cpu.mem_read(message, len(profile)), profile)
        no_writes(save, before)
        expect("slot 63 maps to 0", save.cpu.mem_read(state + 8 + 63, 1)[0], 0)
        updated = old.copy()
        if change not in ("unterminated", "unmapped"):
            updated[0x10] = profile[0x14]
            updated[0x11:0x12 + len(name)] = name + b"\0"
            updated[0x34:0x3C] = profile[8:16]
            if not keep_options:
                profile[0x2B:0x2F] = old[0x58:0x5C]
            profile[0x2F] = old[0x62]
        expect("receiver output", save.cpu.mem_read(out, len(profile)), profile)
        expect("compacted table", save.cpu.mem_read(buffer, len(EMPTY)) == updated + EMPTY[SIZE:], True)
        pending = change in appearance or (renames and change in ("short", "limit"))
        expect(f"{change} pending", save.word(state), int(pending))
        expect("connection bit", save.word(CONTEXT + 0x128), 0x1A5 if pending else 0xA5)
        save.call("PeerRecords_Close", state, thumb=False)
        if not pending:
            no_writes(save, before)
        expect("closed", save.word(state + 4), 0)
        expect("connection restored", save.word(CONTEXT + 0x128), 0xA5)
        reload_records(root, save.backup, updated + EMPTY[SIZE:] if pending else original,
                       free, generation + int(pending))


def check_invalid_profile(root, table):
    """Reject invalid indices and lengths without a connection or implicit compaction."""
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        load_overlay(root, table, save, "ov006")
        save.store(save.addr["data_020b4c0c"] + 0x18, 0)
        save.store(save.addr["data_020b4d30"], 0)
        save.cpu.mem_write(BUFFER, record(1))
        save.cpu.mem_write(CONTEXT, bytes(0x104))
        for index, mapped, size in ((-1, 0, 48), (64, 0, 48), (0, -1, 48), (0, 64, 48),
                                    (0, 0, 47), (0, 0, 49)):
            save.cpu.mem_write(STATE, struct.pack("<IIb", 0, BUFFER, mapped))
            save.store(CONTEXT + 0x100, size)
            expect("invalid profile", save.call("PeerRecords_ApplyProfile", STATE, index, CONTEXT, thumb=False), 0)
            expect("no pending change", save.word(STATE), 0)
            expect("record unchanged", save.cpu.mem_read(BUFFER, SIZE), record(1))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--margin", type=int, choices=(0, 1), default=0)
    parser.add_argument("--save-renames", action="store_true", help="expect name changes to request a save")
    parser.add_argument("--profiles-only", action="store_true", help="skip the capacity and allocation checks")
    parser.add_argument("--keep-options", action="store_true", help="expect all four received option bytes")
    parser.add_argument("--options-only", action="store_true", help="check the session and mode 2 list only")
    parser.add_argument("--list-timeout", type=int, choices=(60, 120), help="only check list refresh and expiry")
    args = parser.parse_args()
    if args.list_timeout and (args.margin or args.save_renames or args.profiles_only
                              or args.keep_options or args.options_only):
        parser.error("--list-timeout checks the list alone")
    for link in args.links:
        overlays_by_name = overlays((link / "yugioh2011_eur.nds").read_bytes())
        if args.list_timeout:
            check_list_timeout(link, overlays_by_name, args.list_timeout)
            print(f"{link} OK: renewal, {args.list_timeout} missing updates, expiry, state 5 and 32 slots")
            continue
        check_session(link, overlays_by_name)
        for case in ("options", "unmapped", "face"):
            check_profile(link, overlays_by_name, args.save_renames, case, args.keep_options)
        print(f"{link} OK: profile span, mode 2 list, keep options {args.keep_options}, close and reload")
        if args.options_only:
            continue
        check_invalid_profile(link, overlays_by_name)
        for case in ("short", "limit", "same", "language", "appearance", "third"):
            check_profile(link, overlays_by_name, args.save_renames, case, args.keep_options)
        if args.save_renames:
            check_profile(link, overlays_by_name, True, "unterminated", args.keep_options)
        print(f"{link} OK: peer profiles, save renames {args.save_renames}, slot remap, close and reload")
        if args.profiles_only:
            continue
        for available, new_count in ((1, 1), (2, 1), (3, 1), (3, 2), (4, 2), (5, 2)):
            check_save(link, overlays_by_name, args.margin, available, new_count)
        check_save(link, overlays_by_name, args.margin, 3, 1, connected=False)
        check_save(link, overlays_by_name, args.margin, 0, 1, existing=True)
        check_save(link, overlays_by_name, args.margin, 0, 0, existing=True)
        check_save(link, overlays_by_name, args.margin, 3, 2, existing=True)
        for free in (0, 3):
            check_close(link, overlays_by_name, free)
        print(f"{link} OK: type 3 growth, margin {args.margin}, update, removal, reload and close")
