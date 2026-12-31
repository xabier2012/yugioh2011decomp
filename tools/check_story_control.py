"""Exercise the field wait modes and the neighboring 0xA00 through 0xA07 commands."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import ARGS, expect
from check_rpg_paths import RETURN, SOURCE, STACK, StoryReplay
from check_story_dispatch import handlers
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP


class Controls(StoryReplay):
    def command_args(self, opcode, *args):
        self.cpu.mem_write(SOURCE, struct.pack("<2I", *[n & 0xFFFFFFFF for n in args], *([0] * (2 - len(args)))))
        self.call(self.mapping[opcode], SOURCE)

    def store(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value & 0xFFFFFFFF))

    def waits(self):
        mode = self.state + 0xC8
        timer = self.state + 0xE4
        hold = self.state + 0x6C0
        vm = self.addr["gStoryVmStatus"]

        def state():
            return self.word(mode), self.word(timer), self.word(vm)

        self.cpu.mem_write(hold, b"\0")
        self.command_args(0x502, 0)
        expect("frame mode", self.call("Story_GetWaitMode"), 0)
        for arg, ticks in ((-1, 30), (0, 0), (1, 1), (12, 12), (34, 34), (35, 35)):
            self.store(vm, 1)
            self.command_args(0xA01, arg)
            expect("normalized argument", self.word(SOURCE), ticks)
            expect("wait start", state(), (5, ticks, 2))
            self.cpu.mem_write(hold, b"\x01")
            self.command_args(0x502, 1)
            expect("blocked mode change", self.call("Story_GetWaitMode"), 0)
            self.call("Story_UpdateWait")
            expect("held countdown", state(), (5 if ticks else 1, ticks, 2))
            self.cpu.mem_write(hold, b"\xff")
            for left in reversed(range(max(1, ticks))):
                self.call("Story_UpdateWait")
                expect("signed hold", state(), (5 if left else 1, left if ticks else 0xFFFFFFFF, 2))

        self.store(timer, 77)
        self.store(vm, 1)
        actor = self.addr["data_ov031_021bd348"] + 3 * 0x3F4 + 0x378
        self.cpu.mem_write(actor - 4, b"\xA5" * 12)
        self.command_args(0xA02, 3)
        expect("actor wait", state(), (0, 77, 2))
        expect("actor field", self.cpu.mem_read(actor - 4, 12), b"\xA5" * 4 + struct.pack("<I", 1) + b"\xA5" * 4)

        self.command_args(0x502, 1)
        expect("alternate mode", self.call("Story_GetWaitMode"), 1)
        self.cpu.mem_write(hold, b"\0")
        self.store(vm, 1)
        self.store(mode, 1)
        self.store(timer, 77)
        self.store(actor, 0)
        self.command_args(0xA02, 3)
        expect("actor ignored", self.word(actor), 0)
        for arg in (0, 1, 34):
            self.command_args(0xA01, arg)
            expect("synchronous wait", state(), (1, 77, 1))
            expect("original argument", self.word(SOURCE), arg)

        # -1 is not a sentinel on this path. Stop after a bounded prefix
        # of the unsigned loop instead of waiting for 2**32 iterations.
        self.store(SOURCE, -1)
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        self.cpu.reg_write(UC_ARM_REG_LR, RETURN)
        self.cpu.reg_write(ARGS[0], SOURCE)
        self.cpu.emu_start(self.addr[self.mapping[0xA01]], RETURN, count=32)
        expect("still counting", self.cpu.reg_read(UC_ARM_REG_PC) != RETURN, True)
        expect("counter near wrap", self.cpu.reg_read(ARGS[0]) > 0xFFFFFFE0, True)
        expect("no frame suspension", state(), (1, 77, 1))
        expect("unchanged sentinel", self.word(SOURCE), 0xFFFFFFFF)

    def neighbors(self):
        self.store(self.addr["data_ov031_02198304"] + 0x24, SOURCE + 0x100)
        for seed, bound in ((1, 2), (3, 2), (37, 17)):
            self.call("srand", seed, thumb=True)
            self.command_args(0xA00, bound)
            expected = ((seed * 0x41C64E6D + 12345) >> 16 & 0x7FFF) % bound
            expect("random remainder", self.word(SOURCE + 0x204), expected)

        start = self.addr["gSaveProfile"] + 0x38
        self.cpu.mem_write(start, b"\x22" * 36)
        self.command_args(0xA03, 6, 31)
        self.command_args(0xA04)
        expected = [0x22222222] * 6 + [0xA2222222, 0x2A222222, 0x22222222]
        expect("profile bits", self.cpu.mem_read(start, 36), struct.pack("<9I", *expected))

        # Check the display arguments without allocating either graphic.
        for op, name, args, wanted in (
            (0xA05, "Story_SetTimeLimit", (2, 13), (2, 13)),
            (0xA06, "Story_SetMapReturnVisible", (0x12345678,), (0x5678,)),
        ):
            calls = []

            def record(cpu, pc, size, count, calls=calls):
                calls.append(tuple(cpu.reg_read(reg) for reg in ARGS[:count]))
                cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

            pc = self.addr[name]
            hook = self.cpu.hook_add(UC_HOOK_CODE, record, len(args), begin=pc, end=pc)
            try:
                self.command_args(op, *args)
            finally:
                self.cpu.hook_del(hook)
            expect(name, calls, [wanted])
        self.command_args(0xA07, 3)
        expect("map parameter", self.word(self.addr["data_ov031_021c6980"] + 0x2C), 3)

        for first, second, expected in ((1, 0, (1, 0)), (0, 1, (0, 1)), (2, -1, (0, 1))):
            self.store(self.state + 0xC8, 1)
            self.command_args(0xA80, first, second)
            expect("field mode", self.word(self.state + 0xC8), 13)
            flags = tuple(self.call("Save_GetVariable", key, thumb=True) for key in (0x2725, 0x2728))
            expect("mode 13 flags", flags, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    args = parser.parse_args()
    mapping = handlers()
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    for root in args.links:
        replay = Controls(root, files)
        replay.mapping = mapping
        replay.neighbors()
        replay.waits()
        print(f"{root} OK: 0x502, 0xA00..0xA07, 0xA80, frame waits, signed hold, actor and synchronous path")


if __name__ == "__main__":
    main()
