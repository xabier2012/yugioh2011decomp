"""Exercise the task manager in the linked ARM9 with Unicorn 2.1.4.

    python tools/check_tasks.py build/eur build/eur/shift
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, STACK, Machine, expect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

BASE = 0x02350000
HANDLERS = 0x02355000
UPDATE, END, ALLOC, RELEASE, HANDLE = range(0x02358001, 0x02358015, 4)
MASKS = (0, 0, 1, 1, 7, 7, 7, 1, 7, 7, 1, 0)


def initial_state(manager, alloc=0, release=0):
    """Build the expected state after Task_Init and optional callback installation."""
    expected = bytearray(0x4F4)
    struct.pack_into("<5I", expected, 0, 0, 1, 0, alloc, release)
    heads = [0x4C4]
    for i, mask in enumerate(MASKS):
        group = 0x14 + 0x64 * i
        heads.extend((group, group + 0x30))
        struct.pack_into("<I", expected, group + 0x60, mask)
    for offset in heads:
        struct.pack_into("<2I36xI", expected, offset, manager + offset, manager + offset, 0xFF000000)
    return bytes(expected)


class Tasks(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=[])
        self.manager = self.addr["sTasks"]
        self.groups = self.manager + 0x14
        self.retired = self.manager + 0x4C4
        self.cpu.hook_add(UC_HOOK_CODE, self.callback, begin=UPDATE - 1, end=HANDLE)
        self.defer = set()

    def callback(self, cpu, pc, size, data):
        task, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        code = pc | 1
        result = 0
        if code == HANDLE:
            value = self.word(cpu.reg_read(UC_ARM_REG_SP))
            self.events.append((HANDLE, task, b, c, d, value))
            result = value & 7
        else:
            self.events.append((code, task))
            if code == ALLOC:
                result = BASE
            elif code == END and task in self.defer:
                self.defer.remove(task)
                result = 1
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def store(self, site, *values):
        self.cpu.mem_write(site, struct.pack(f"<{len(values)}I", *values))

    def word(self, site):
        return int.from_bytes(self.cpu.mem_read(site, 4), "little")

    def initialize(self):
        m = self.manager
        self.events.clear()
        guard = b"\xA5" * 4
        self.cpu.mem_write(m - 4, b"\xA5" * (0x4F4 + 8))
        self.call("Task_Init")
        expected = initial_state(m)
        expect("25 list heads and guards", self.cpu.mem_read(m - 4, 0x4FC) == guard + expected + guard, True)
        self.call("Task_SetAlloc", ALLOC)
        self.call("Task_SetFree", RELEASE)
        expect("free callback", self.word(m + 16), RELEASE)
        expect("allocation", self.call("Task_Alloc", 48, 0, 0), BASE)
        self.check_events([(ALLOC, 48)])

    def add(self, i, group, flags, *, direct=False, update=UPDATE, end=END):
        task = BASE + 64 * i
        self.cpu.mem_write(task, bytes(48))
        self.store(task + 16, 0x1234, 0x5678)
        serial = self.word(self.manager + 4)
        result = self.call("Task_Register", task, flags, group << 24 | direct, update, end)
        identity = 0x567800001234 if direct else serial << 28 | task >> 4
        expect("64-bit ID", result | self.cpu.reg_read(ARGS[1]) << 32, identity)
        expect("next serial", self.word(self.manager + 4), (serial + (not direct)) & 0xFFFFFFFF)
        return task

    def chain(self, head, tasks):
        cycle = [head, *tasks]
        for i, task in enumerate(cycle):
            prev, nxt = cycle[i - 1], cycle[(i + 1) % len(cycle)]
            expect("list", (self.word(task), self.word(task + 4)), (prev, nxt))

    def check_events(self, expected):
        expect("callbacks", self.events, expected)
        self.events.clear()

    def frames(self):
        self.initialize()
        first = self.add(0, 1, 0x1000000)
        second = self.add(1, 1, 0x1000000)
        last = self.add(2, 1, 0xFF000000, direct=True)
        other = self.add(3, 0, 0)
        self.add(4, 2, 0x10)
        self.add(5, 2, 0x20)
        self.add(6, 2, 0, update=0)
        self.chain(self.groups, [last])
        self.chain(self.groups + 48, [first, second])
        self.chain(self.groups + 600 + 48, [other])
        self.store(self.manager + 8, 1)
        self.call("Task_RunFrame")
        self.check_events([(UPDATE, t) for t in (second, first, last)])
        self.chain(self.groups, [second, first, last])
        self.chain(self.groups + 48, [])
        self.store(self.manager + 8, 0)
        self.call("Task_RunFrame")
        self.check_events([(UPDATE, t) for t in (second, first, last, other)])
        self.store(self.manager + 4, 0xABCD1234)
        self.add(7, 12, 0x30)
        self.store(self.manager + 4, 0xFFFFFFFF)
        self.add(8, 12, 0x30)

    def pause(self):
        self.initialize()
        tasks = [self.add(i, i + 1, 0) for i in range(12)]
        for paused in (0, 1, 2, 4, 7, 8):
            self.store(self.manager + 8, paused)
            self.call("Task_RunFrame")
            self.check_events([(UPDATE, task) for task, mask in zip(tasks, MASKS, strict=True) if not paused & mask])

    def removal(self):
        self.initialize()
        a = self.add(0, 1, 0x8000)
        b = self.add(1, 2, 0x4000)
        c = self.add(2, 3, 0x100000, end=0)
        d = self.add(3, 4, 0x200000)
        self.defer.add(a)
        self.store(self.manager, 0x222)
        self.call("Task_RetireThrough", 1)
        expect("saved cursor", self.word(self.manager), 0x222)
        self.chain(self.retired, [a, b, c])
        for task in (a, b, c):
            expect("cleared ID", self.cpu.mem_read(task + 16, 8), bytes(8))
        self.call("Task_RunFrame")
        self.check_events([(UPDATE, d), (END, a), (END, b), (RELEASE, c)])
        self.chain(self.retired, [a])
        self.call("Task_RunFrame")
        self.check_events([(UPDATE, d), (END, a), (RELEASE, a)])
        self.chain(self.retired, [])
        self.store(self.manager, d)
        self.call("Task_Retire", d)
        expect("new cursor", self.word(self.manager), self.groups + 300)

    def callers(self):
        """Stop after each registration, before the network setup that follows."""
        heap = 0x02360000
        overlay = self.addr["gOverlayState"]
        expect("heap", self.call("NNS_FndCreateExpHeapEx", heap, 0x10000, 0), heap)
        self.store(overlay + 0x2C, heap)
        self.call("Task_Init")
        self.call("Task_SetAlloc", self.addr["Game_AllocCallback"] | 1)
        self.call("Task_SetFree", self.addr["Game_FreeCallback"] | 1)
        # Caller, offset after Task_Register, allocation size, update and end.
        cases = (
            ("Link_CreateAdHocTask", 0x40, 0x5C, "Link_UpdateAdHocTask", "Link_EndAdHocTask"),
            ("func_0200f91c", 0x42, 0x4B4, "func_0200f814", "func_0200f8c0"),
            ("func_020119d0", 0x30, 0x87C, "func_02011750", "func_0201191c"),
            ("func_02014830", 0x3E, 0x4828, "func_02014204", "func_0201431c"),
        )
        calls = []

        def observe(cpu, pc, size, name):
            a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
            if name == "Task_Alloc":
                calls.append((name, a, b, c))
            elif name == "Task_Register":
                calls.append((name, a, b, c, d, self.word(cpu.reg_read(UC_ARM_REG_SP))))
            elif name == "Game_FreeCallback":
                calls.append((name, a))
            else:
                # The four end callbacks would close network resources that
                # were never opened. Keep the actual free callback and heap.
                calls.append((name, a))
                cpu.reg_write(ARGS[0], 0)
                cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        for name in ("Task_Alloc", "Task_Register", "Game_FreeCallback", *(case[-1] for case in cases)):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
        self.cpu.ctl_flush_tb()
        tasks = []
        for i, (caller, stop, size, update, end) in enumerate(cases):
            group, flags = (7, 0) if i == 3 else (5, 2 << 20)
            start = self.addr[caller]
            self.cpu.reg_write(UC_ARM_REG_SP, STACK)
            self.cpu.emu_start(start | 1, start + stop, count=500000)
            expect("after registration", self.cpu.reg_read(UC_ARM_REG_PC), start + stop)
            result = self.cpu.reg_read(ARGS[0]) | self.cpu.reg_read(ARGS[1]) << 32
            task = calls[-1][1]
            expect("allocation and registration", calls, [
                ("Task_Alloc", size, flags, group << 24),
                ("Task_Register", task, flags, group << 24, self.addr[update] | 1, self.addr[end] | 1),
            ])
            calls.clear()
            expect("task ID", result, (i + 1) << 28 | task >> 4)
            expect("heap group", self.call("NNS_FndGetGroupIDForMBlockExpHeap", task), 3)
            expect("allocation size", self.word(task - 12), size)
            expect("empty payload", self.cpu.mem_read(task + 48, size - 48) == bytes(size - 48), True)
            expect("task count", self.word(overlay + 0x28), i + 1)
            tasks.append(task)
        self.chain(self.groups + 4 * 100 + 48, tasks[:3])
        self.chain(self.groups + 6 * 100 + 48, tasks[3:])
        self.call("Task_RetireThrough", 2)
        order = (2, 1, 0, 3)
        self.chain(self.retired, [tasks[i] for i in order])
        self.call("Task_RunFrame")
        expect("release sequence", calls, [(name, tasks[i]) for i in order for name in (cases[i][-1], "Game_FreeCallback")])
        self.chain(self.retired, [])
        expect("released allocations", self.word(overlay + 0x28), 0)

        # Exhaust the allocator. A failed request still increments the heap
        # counter, but no task should reach registration or consume an ID.
        block = self.call("NNS_FndAllocFromExpHeapEx", heap, 0xFF80, 4)
        expect("reserve heap", block != 0, True)
        for i, (caller, _, size, _, _) in enumerate(cases):
            calls.clear()
            low = self.call(caller, 0, 0, 0, 0)
            expect("failed ID", (low, self.cpu.reg_read(ARGS[1])), (0, 0))
            group, flags = (7, 0) if i == 3 else (5, 2 << 20)
            expect("allocation only", calls, [("Task_Alloc", size, flags, group << 24)])
            expect("unchanged serial", self.word(self.manager + 4), 5)
            expect("count failed attempts", self.word(overlay + 0x28), i + 1)
        self.call("NNS_FndFreeToExpHeap", heap, block)

    def messages(self):
        self.initialize()
        a = self.add(0, 1, 1, direct=True)
        b = self.add(1, 2, 6, direct=True)
        c = self.add(2, 3, 4, direct=True)
        self.store(a + 24, b, 0, 0, HANDLERS)
        self.store(b + 28, a, c, HANDLERS + 48)
        self.store(c + 28, b, 0, HANDLERS + 48)
        self.store(HANDLERS, 0xFFFFFFFF, HANDLE, 8, 14, HANDLE, 10, 14, HANDLE, 16, 0, 0, 0)
        self.store(HANDLERS + 48, 14, HANDLE, 24, 0, 0, 0)
        self.call("Task_Send", a, 14, 7, 2)
        self.check_events([(HANDLE, t, 14, 7, 2, v) for t, v in ((a, 8), (a, 10), (b, 24), (c, 24))])
        self.store(HANDLERS + 8, 12)
        self.call("Task_Send", a, 14, 7, 2)
        self.check_events([(HANDLE, a, 14, 7, 2, v) for v in (12, 10)])
        self.call("Task_Send", a, 0xFFFF0000, 0, 0)
        self.check_events([])
        self.chain(self.retired, [b, c, a])
        expect("last child removed", self.word(a + 24), 0)
        expect("parent flags", self.word(a + 44), 0)

    def deferred_parent(self):
        self.initialize()
        parent = self.add(0, 1, 1, direct=True)
        a = self.add(1, 2, 6, direct=True)
        b = self.add(2, 3, 4, direct=True)
        self.store(parent + 24, a)
        self.store(a + 28, parent, b, HANDLERS)
        self.store(b + 28, a, 0)
        self.store(HANDLERS, 0xFFFF0000, HANDLE, 4, 0, 0, 0)
        self.call("Task_Retire", parent)
        self.check_events([(HANDLE, a, 0xFFFF0000, 0, 0, 4)])
        self.chain(self.retired, [b])
        expect("middle child detached", self.word(a + 32), 0)
        expect("retry as update", self.word(parent + 8), self.addr["Task_Retire"] | 1)
        self.store(a + 36, 0)
        self.call("Task_RunFrame")
        self.check_events([(event, t) for t in (b, a, parent) for event in (END, RELEASE)])
        self.chain(self.retired, [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for root in parser.parse_args().links:
        m = Tasks(root)
        m.frames()
        m.pause()
        m.removal()
        m.deferred_parent()
        m.messages()
        m.callers()
        print(f"{root} OK: 25 heads, 12 masks, 6 pause filters, sorted dispatch, deferred releases, event propagation, "
              "4 registration callers, 4 allocation failures")


if __name__ == "__main__":
    main()
