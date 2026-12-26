"""Check ad-hoc wireless helpers and channel selection on linked BYYP ARM9 images.

Run with Unicorn 2.1.4 after building the requested links:
    python tools/check_adhoc.py build/eur build/eur/shift
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, Machine, expect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

CONTEXT = 0x02320000
BUFFER = 0x02325000
ALLOCATE, RELEASE, USER, OPTIONAL = range(0x02328001, 0x02328011, 4)
WIRELESS = 0x02329000
STATE = 0x0232A000
ORIGINAL = 0x0232B000
PARENT = 0x0232B100
SEED = 0x02FFFC3C
CHANNELS = 0x02FFFCFA
SLOTS = (0xDC, 0xE0, 0xE4, 0xE8, 0xEC, 0xF0, 0xFC, 0x100, 0x104)
ERROR = 0xFFFF82F5


class Wireless(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=[])
        self.cpu.mem_map(0x02FFF000, 0x1000)
        self.cpu.hook_add(UC_HOOK_CODE, self.callback, begin=ALLOCATE - 1, end=OPTIONAL)
        self.radio = self.addr["data_0214005c"]
        self.context = self.addr["data_020b4be4"]
        self.selector = self.addr["data_020b4bf0"]
        self.alloc = BUFFER
        # Stop at the outgoing request. The SDK builds the measurement record
        # and installs both callbacks in its own table before reaching these calls.
        for name in ("func_0208dc2c", "func_0208dbb8"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.callback, begin=pc, end=pc)

    def store(self, site, *values):
        self.cpu.mem_write(site, struct.pack(f"<{len(values)}I", *values))

    def words(self, site, count):
        return struct.unpack(f"<{count}I", self.cpu.mem_read(site, count * 4))

    def callback(self, cpu, pc, size, data):
        a, b = (cpu.reg_read(reg) for reg in ARGS[:2])
        result = 0
        if pc == self.addr["func_0208dc2c"]:
            expect("measurement size", b, 10)
            self.events.append(("measure", *struct.unpack("<5H", cpu.mem_read(a, b))))
        elif pc == self.addr["func_0208dbb8"]:
            self.events.append(("parent", a, b, cpu.reg_read(ARGS[2])))
        elif pc | 1 == ALLOCATE:
            self.events.append(("allocate", a, b))
            result = self.alloc
        elif pc | 1 == USER:
            self.events.append(("callback", a, self.words(b, 1)[0]))
        else:
            event = {RELEASE: "release", OPTIONAL: "optional"}[pc | 1]
            self.events.append((event, a))
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def reset(self):
        self.events.clear()
        self.cpu.mem_write(CONTEXT, bytes(0x3000))
        self.store(self.context, CONTEXT)
        self.store(CONTEXT + 0xC8, ALLOCATE, RELEASE, USER)
        # Make the SDK state check read 2 through its work pointer.
        self.store(self.radio, 1, WIRELESS)
        self.store(WIRELESS + 4, STATE)
        self.store(STATE, 2)
        self.store(WIRELESS + 0x90, 0)

    def check_events(self, *expected):
        expect("callbacks", self.events, list(expected))
        self.events.clear()

    def status(self):
        for state in (0, 4, 5, 6, 0xFFFFFFFF):
            self.reset()
            self.store(CONTEXT, 9, 10, 11)
            self.call("func_02009a78", CONTEXT, state, 0x67)
            expect("current and last", self.words(CONTEXT, 3), (state, 10, 11 if state in (5, 6) else state))
        # Only a new type 3 error changes both status and target to 5.
        for status, error, kind, current, target in (
            (1, 0, 3, 1, 2), (1, 1, 2, 1, 2), (5, 1, 3, 5, 2), (1, 1, 1, 5, 2), (1, 1, 3, 5, 5),
        ):
            self.reset()
            self.store(CONTEXT, status, 2, 3)
            self.store(CONTEXT + 0x14, error, kind)
            self.call("func_02009aa4", CONTEXT, 0x10203, 0x10405)
            expect("error state", self.words(CONTEXT, 3), (current, target, 3))
            self.check_events(("callback", 9, 0x04050203))
        self.store(CONTEXT + 0xD0, 0)
        self.call("func_02009b1c", CONTEXT, 9, 0)
        self.check_events()
        self.store(CONTEXT + 0xC0, 0xA5A5A5A5)
        self.call("func_02009c60", CONTEXT, 0x123)
        expect("scan end", self.words(CONTEXT + 0xC0, 1), (0xA5A52302,))

    def memory(self):
        self.reset()
        self.store(self.context, 0)
        self.call("func_02009b44", 8)
        self.store(self.context, CONTEXT)
        self.call("func_02009b44", 9)
        self.store(CONTEXT + 0x2F3C, OPTIONAL)
        self.call("func_02009b44", 10)
        self.check_events(("optional", 10))
        for size in (1, 17, 512):
            for allocation in (BUFFER, 0):
                self.alloc = allocation
                self.cpu.mem_write(BUFFER - 1, b"\xA5" * (size + 2))
                expect("allocation", self.call("func_02009c90", CONTEXT, size, 32), self.alloc)
                self.check_events(("allocate", size, 32))
                value = bytes(size) if self.alloc else b"\xA5" * size
                expect("zeroed allocation", self.cpu.mem_read(BUFFER - 1, size + 2) == b"\xA5" + value + b"\xA5", True)
        for populated in (SLOTS, SLOTS[::2], ()):
            self.reset()
            self.store(self.selector, 7)
            for slot in populated:
                self.store(CONTEXT + slot, BUFFER + slot)
            self.call("func_02009b64", CONTEXT)
            self.check_events(*[("release", BUFFER + off) for off in populated], ("release", CONTEXT))
            for site in [*(CONTEXT + off for off in SLOTS), self.context, self.selector]:
                expect("cleared pointer", self.words(site, 1), (0,))

    def channel_failures(self):
        # The SDK returns 0x8000 before initialization. The wrapper maps
        # that value to zero even when it comes from the actual mask.
        for initialized, mask, busy, result in (
            (0, 1, 0, -2), (1, 0, 0, -2), (1, 0x8000, 0, -2), (1, 0x10, 1, -1),
        ):
            self.reset()
            self.store(self.radio, initialized)
            self.store(CONTEXT + 16, busy)
            self.cpu.mem_write(CHANNELS, struct.pack("<H", mask))
            expect("channel mask", self.call("func_02009cb0"), 0 if result == -2 else mask)
            expect("measurement status", self.call("func_02009cc4", CONTEXT), result & 0xFFFFFFFF)
            expect("unavailable", self.words(CONTEXT, 3), (5, 5, 0))
            expect("error record", self.words(CONTEXT + 0x14, 3), (2, 3, ERROR))
            expect("channel range", self.words(CONTEXT + 0x24, 1), (0x650000,))
            self.check_events(("callback", 9, 0xFF))

    def begin(self, fixed):
        self.reset()
        self.store(CONTEXT + 4, 3)
        self.store(CONTEXT + 0xC4, ORIGINAL)
        self.store(CONTEXT + 0xE0, PARENT)
        self.store(CONTEXT + 0x108, 1, 100)
        self.store(self.addr["data_020aec70"], 31)
        self.cpu.mem_write(CONTEXT + 0x2A, struct.pack("<H", 0x1234))
        self.cpu.mem_write(ORIGINAL, bytes(64))
        self.cpu.mem_write(PARENT, b"\xA5" * 64)
        self.cpu.mem_write(ORIGINAL + 0x32, struct.pack("<H", fixed))
        self.store(WIRELESS + 0x34, 0)
        self.cpu.mem_write(CHANNELS, struct.pack("<H", 0x44B))
        self.store(SEED, 0x123454)
        # Success for callback 2, with target state 3 (parent).
        self.store(BUFFER, 2)
        self.call("func_0200b1c0", BUFFER)
        expect("state", self.words(CONTEXT, 3), (2, 3, 2))

    def parent(self, selected):
        self.check_events(("parent", 7, 1, PARENT))
        expect("parent callback", self.words(WIRELESS + 0x34, 1), (self.addr["func_0200b314"] | 1,))
        expected = bytearray(64)
        for offset, value in ((12, 0x1234), (24, 100), (50, selected)):
            struct.pack_into("<H", expected, offset, value)
        expect("parent parameters", self.cpu.mem_read(PARENT, 64), expected)
        expect("next TGID", self.cpu.mem_read(CONTEXT + 0x2A, 2), b"\x20\x00")
        expect("pending", self.words(CONTEXT + 16, 1), (2,))

    def measure(self, fixed):
        self.begin(fixed)
        expect("initial minimum", self.words(CONTEXT + 0x24, 1), (101 << 16,))
        for number, score, best, mask in (
            (1, 89, 89, 1), (2, 27, 27, 2), (4, 27, 27, 10), (7, 42, 27, 10), (11, 27, 27, 0x40A),
        ):
            self.check_events(("measure", 30, 3, 17, number, 30))
            expect("awaiting callback", self.words(CONTEXT + 16, 1), (2,))
            callback, = self.words(WIRELESS + 0x90, 1)
            expect("measurement callback", callback, self.addr["func_0200b374"] | 1)
            self.cpu.mem_write(BUFFER, struct.pack("<6H", 30, 0, 0, 0, number, score))
            self.cpu.reg_write(ARGS[0], BUFFER)
            self.call_entry(callback)
            expect("minimum and ties", self.words(CONTEXT + 0x24, 1), (best << 16 | mask,))
        # Channels 2, 4 and 11 tied. The initial seed starts at bit 4,
        # so the first set bit is 10. Probe wraparound for every seed.
        self.parent(11)
        for start, selected in enumerate((2, 2, 4, 4, 11, 11, 11, 11, 11, 11, 11, 2, 2, 2, 2, 2)):
            self.store(SEED, 0x123450 | start)
            expect("preferred channel", self.call("func_02009d24", CONTEXT), selected)
        self.store(CONTEXT + 0x24, 0)
        expect("no preference", self.call("func_02009d24", CONTEXT), 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for root in parser.parse_args().links:
        m = Wireless(root)
        m.status()
        m.memory()
        m.channel_failures()
        m.begin(7)
        m.parent(7)
        m.measure(0)
        m.measure(6)  # Channel 6 is outside the mask of allowed channels.
        print(
            f"{root} OK: 9 helpers, 5 status changes, 5 errors, 6 allocations, 3 cleanup cases, "
            "4 channel failures, 1 fixed channel, 10 measurements and 34 selections"
        )


if __name__ == "__main__":
    main()
