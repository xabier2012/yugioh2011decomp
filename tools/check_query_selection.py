"""Trace duel query 7 through automatic selection and the manual field prompt."""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, Machine, expect
from check_shift import check
from duel_state import query_state
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

CALLBACK = 0x02350100
AUTO = (2, 3, 1, 4, 0, 7, 8, 6, 9, 5, 12)
FIELD = (*range(11), 12, 13, 14)


def check_selection(root):
    # The display tests normally supply the zone flags. Let 0x0224BC40
    # compute them here and supply only the query's per-position callback.
    m = Machine(root, hooks=())
    cpu, addr = m.cpu, m.addr
    query = query_state(addr)
    response = addr["data_ov003_0229de14"]
    field = addr["data_ov003_022963f8"]
    control = addr["data_ov003_02296df8"]
    settings = addr["data_0212606c"] + 0x438
    calls = []

    def store(site, value):
        cpu.mem_write(site, struct.pack("<I", value))

    def word(site):
        return struct.unpack("<I", cpu.mem_read(site, 4))[0]

    def observe(uc, pc, size, name):
        args = tuple(uc.reg_read(reg) for reg in ARGS)
        if name == "query":
            calls.append(args[:3])
            result = int(args[:3] in accepted)
        elif name == "notify" and args[0] == 54:
            calls.append(("message", *args[1:]))
            result = 1
        elif name == "icon":
            calls.append(("icon", args[0]))
            result = 0
        else:
            calls.append((name, *args))
            return
        uc.reg_write(ARGS[0], result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name, pc in (("query", CALLBACK), ("notify", addr["func_ov003_02148aa0"]),
                     ("icon", addr["func_ov003_0216d1b4"]), ("answer", addr["func_ov003_0224c28c"])):
        cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)

    for side in range(2):
        hand = field + 0x610 + 0x144 * side
        m.call("func_ov003_0215201c", hand, side, thumb=False)
        store(hand + 0x11C, 10)
        store(hand + 0x120, 3)
        store(addr["gDuelState"] + side * 0xB3C + 0xC, 10)

    def notify(flags, state, callback=CALLBACK):
        calls.clear()
        store(settings, flags)
        store(addr["data_ov003_0229dc94"] + 0xD4, state)
        store(addr["data_ov003_02299114"] + 4, viewer)
        store(control, 0)
        store(field + 0x8B8, 0x3E)
        store(response + 4, 0xFFFFFFFF)
        store(response + 12, 0xFFFFFFFF)
        store(field + 0x8B0, 0xFFFFFFFF)
        store(field + 0x8B4, 0xFFFFFFFF)
        store(query + 0x58, 0)
        store(query + 0x60, 99)
        m.call("func_ov003_0224ba14", viewer, 0, callback)
        check("query type", word(query + 0x4C), 7)
        check("initial choice", word(query + 0x50), 0xFFFFFFFF)
        check("query argument", word(query + 0x60), 0)
        check("query side", word(query + 0x74), viewer)
        check("installed callback", word(response + 12), callback)
        store(query + 0x54, 1)
        check("notification 4", m.call("func_ov003_0219c99c", 4, 7, 0, 0xFFFFFFFF), 1)

    prefix = [("notify", 4, 7, 0, 0xFFFFFFFF)]
    order = [(s, zone, 0) for s in (0, 1) for zone in AUTO]
    for viewer in (0, 1):
        # Eight direct calls use four callbacks. The first three test empty slots.
        store(addr["data_ov003_0229de54"] + 0x3C, viewer << 16)
        store(addr["data_ov003_02298a28"], viewer << 16)
        for name, first in (("func_ov003_0224bc15_unk", 5), ("func_ov003_02258fa9_unk", 0),
                            ("func_ov003_022656dd_unk", 0)):
            callback = addr[name] | 1
            notify(0x2000, 0, callback)
            expect("field prompt", calls, prefix + [("message", 37, 326, 0), ("icon", field)])
            for side in (0, 1):
                mask = 0x1F << first if side == viewer else 0
                check("field-only mask", word(field + 0x8B0 + side * 4), mask)
                for index in range(10):
                    check("hand excluded", m.call("func_ov003_0224bc40", side, 11, index), 0)
            notify(0, 0, callback)
            expect("first empty slot", calls, prefix + [("answer", viewer, first + 2, 0, 11)])
            check("selected zone", word(response + 4), first + 2)
            check("selection ready", word(query + 0x58), 1)

        # The fourth callback tests the side bit and bit (zone + index).
        mask_state = addr["data_ov003_0229de54"]
        cpu.mem_write(mask_state + 0x22, struct.pack("<H", viewer << 15 | 0x102))
        callback = addr["DuelSelection_FilterFieldMask"] | 1
        notify(0x2000, 0, callback)
        expect("masked prompt", calls, prefix + [("message", 37, 326, 0), ("icon", field)])
        for side in (0, 1):
            check("masked slots", word(field + 0x8B0 + side * 4), 0x102 if side == viewer else 0)
            for index in range(10):
                check("masked hand", m.call("func_ov003_0224bc40", side, 11, index), 0)
        notify(0, 0, callback)
        expect("first masked slot", calls, prefix + [("answer", viewer, 1, 0, 11)])
        store(response + 0x5C, 1)
        check("masked selection complete", m.call("DuelSelection_UpdateFieldMask", viewer, 0), 1)
        check("stored slot", word(mask_state + 0x24) & 0xFFFF, 1)
        check("selection consumed", word(query + 0x58), 0)

        # Automatic selection always starts at side 0. State 3 forces it
        # even when the profile requests a manual prompt.
        for flags, state in ((0x1000, 0), (0x2000, 3)):
            for position in (0, 10, 11, 21, None):
                accepted = {(viewer, 11, 7)}
                expected = prefix.copy()
                if position is None:
                    expected.extend(order)
                else:
                    accepted.update((order[position], order[-1]))
                    expected.extend(order[:position + 1])
                    expected.append(("answer", *order[position], 11))
                notify(flags, state)
                expect("automatic query", calls, expected)
                check("automatic controls", word(control), 0)
                expect("untouched masks", cpu.mem_read(field + 0x8B0, 8), b"\xFF" * 8)
                check("automatic query type", word(query + 0x4C), 7 if position is None else 0)
                check("automatic ready", word(query + 0x58), int(position is not None))
                check("automatic result", word(response + 4), 0xFFFFFFFF if position is None else order[position][1])

        # The manual path starts with the acting side, including its hand.
        accepted = {(viewer, 11, 7), (viewer, 11, 4), (viewer ^ 1, 12, 0)}
        expected = prefix + [("message", 37, 326, 0), ("icon", field)]
        for side in (viewer, viewer ^ 1):
            expected.extend((side, zone, 0) for zone in FIELD)
            expected.extend((side, 11, i) for i in range(9, 2, -1))
        notify(0x2000, 0)
        expect("manual query", calls, expected)
        check("manual controls", word(control), 1)
        check("manual query type", word(query + 0x4C), 7)
        check("manual ready", word(query + 0x58), 0)
        check("pending result", word(response + 4), 0xFFFFFFFF)
        check("hand columns", word(field + 0x8B0 + 4 * viewer), 0x00120000)
        check("other field", word(field + 0x8B0 + 4 * (viewer ^ 1)), 1 << 12)
        location = 7 << 6 | 11 << 1 | viewer
        check("initial hand cursor", word(field + 0x8B8), location << 16 | 0x4000 | location)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+", help="linked BYYP build directories")
    for link in parser.parse_args().links:
        check_selection(link)
        print(f"{link} query 7 OK: four field callbacks, both players, automatic scan, state override and manual hand cursor")
