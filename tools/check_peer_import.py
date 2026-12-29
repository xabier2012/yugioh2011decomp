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
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_R9,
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


def check_loop(root, table, strict, separate):
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        cpu, addr = save.cpu, save.addr
        load_overlay(root, table, save, "ov006")
        seed(save, [])
        expect("import size", addr["func_ov006_02155e20"] - addr[IMPORT], 0x148 if strict else 0x12C)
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
        for i, peer in enumerate(peers):
            cpu.mem_write(duelists + i * DUELIST, peer[DATA:DATA + DUELIST])
            cpu.mem_write(decks + i * DECK, peer[DATA + DUELIST:TAG])

        calls = []

        def observe(cpu, pc, size, name):
            args = tuple(cpu.reg_read(reg) for reg in ARGS)
            calls.append((name, args[1:3] if name == IMPORT else args[1:]))

        for name in (IMPORT, "Save_WriteDownload"):
            pc = addr[name]
            hook = cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
            hooks.callback(cpu.hook_del, hook)
        save.store(ARGUMENT + 0x2078, ARGUMENT + 0x3000)
        save.store(ARGUMENT + 0x3010, 2)
        cpu.reg_write(UC_ARM_REG_R7, duelists)
        cpu.reg_write(UC_ARM_REG_R8, decks)
        cpu.reg_write(UC_ARM_REG_R9, 0)
        cpu.reg_write(UC_ARM_REG_R10, ARGUMENT)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        save.replay.run(loop + 0x80, loop + 0xC4, limit=8000000)
        save.check_io("peer loop")
        expected = []
        for i in (0, 1, 3):
            expected.append((IMPORT, (duelists + i * DUELIST, decks + i * DECK)))
            if i != 3 or not strict:
                expected.append(("Save_WriteDownload", (0, 3, 0)))
        expect("loop calls", calls, expected)
        records = [imported(0, peers[0 if strict else 3]), imported(1, peers[1])]
        generation = 3 if strict else 4
        reload_records(root, save.backup, records, generation)

        # The result dialog reads ID 1, but the writer searches again.
        load_overlay(root, table, save, "ov007")
        request_download(save, 0x2001, [(1, records[1])])
        resolve(save, 1, 7, 1)
        expect("result write", calls[len(expected):], [("Save_WriteDownload", (0, 2, 0))])
        target = int(strict or separate)
        update = bytearray(records[target])
        update[DATA:TAG] = records[1][DATA:TAG]
        update[COUNTS] += 1
        records[target] = bytes(update)
        reload_records(root, save.backup, records, generation + 2)
        print(f"{root} peer loop: {generation - 1} writes, two records, win saved to ID {target}")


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
    parser.add_argument("--same-code", action="store_true", help="expect rejection of mismatched peer codes")
    parser.add_argument("--separate-coded", action="store_true", help="expect separate mode 2 result keys")
    args = parser.parse_args()
    for link in args.links:
        table = overlays((link / "yugioh2011_eur.nds").read_bytes())
        check_loop(link, table, args.same_code, args.separate_coded)
        for old, new in ((10, 0), (0, 10), (10, 20), (10, 10), (0, 0)):
            check_pair(link, table, args.same_code, old, new)
        print(f"{link} OK: own identity, five code pairs, counters, tags, expiry and reload")
