"""Check ad-hoc tasks, discovery, communication and recovery on linked BYYP ARM9 images.

Run with Unicorn 2.1.4 after building the requested links:
    python tools/check_adhoc.py build/eur build/eur/shift
"""

import argparse
import struct
from pathlib import Path

from check_display_cells import ARGS, RETURN, STACK, Machine, expect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R5, UC_ARM_REG_SP

HEAP = 0x02360000
SHARING = 0x02331000
CONTEXT = 0x02320000
BUFFER = 0x02325000
ALLOCATE, RELEASE, USER, OPTIONAL, FILTER, PORT_A, PORT_B = range(0x02328001, 0x0232801D, 4)
WIRELESS = 0x02329000
STATE = 0x0232A000
ORIGINAL = 0x0232B000
PARENT = 0x0232B100
PEERS = 0x0232E000
SEND = 0x02330000
RECEIVE = 0x02330400
SEED = 0x02FFFC3C
CHANNELS = 0x02FFFCFA
SLOTS = (0xDC, 0xE0, 0xE4, 0xE8, 0xEC, 0xF0, 0xFC, 0x100, 0x104)
ERROR = 0xFFFF82F5
DESCRIPTOR = 0x0232C000
OPTIONS = CONTEXT + 0x2F00
SELECTED = CONTEXT + 0x1700
RESULT = b"\x60\0" + bytes(range(2, 192))
GROUP = 0x44332211
TASK = 0x02334000
SCAN_END = ("request", 11, 0)
COPY = ("dma", 0, DESCRIPTOR, SELECTED, 192)
# Request ID -> (index in the game table, expected Thumb callback).
CALLBACKS = {
    1: (5, "KtNetAdHoc_OnReset"),
    3: (0, "KtNetAdHoc_OnEnable"),
    4: (1, "KtNetAdHoc_OnDisable"),
    5: (2, "KtNetAdHoc_OnPowerOn"),
    6: (3, "KtNetAdHoc_OnPowerOff"),
    7: (6, "KtNetAdHoc_OnSetParentParams"),
    8: (9, "KtNetAdHoc_OnStartParent"),
    9: (17, "KtNetAdHoc_OnEndParent"),
    10: (11, "KtNetAdHoc_OnScan"),
    11: (12, "KtNetAdHoc_OnEndScan"),
    12: (13, "KtNetAdHoc_OnConnect"),
    13: (14, "KtNetAdHoc_OnDisconnect"),
    14: (10, "KtNetAdHoc_OnStartMP"),
    16: (16, "KtNetAdHoc_OnEndMP"),
    30: (8, "KtNetAdHoc_OnMeasureChannel"),
    33: (7, "KtNetAdHoc_OnSetEntry"),
}


class Wireless(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=[])
        self.cpu.mem_map(0x02FFF000, 0x1000)
        self.cpu.hook_add(UC_HOOK_CODE, self.callback, begin=ALLOCATE - 1, end=PORT_B)
        self.ctx, self.sdk, self.state = CONTEXT, WIRELESS, STATE
        self.radio = self.addr["data_0214005c"]
        self.context = self.addr["sKtNetAdHocContext"]
        self.selector = self.addr["data_020b4bf0"]
        self.alloc = BUFFER
        self.accept = True
        pc = self.addr["func_02088f58"]
        self.cpu.hook_add(UC_HOOK_CODE, self.callback, begin=pc, end=pc)
        # Stop at outgoing requests, after the SDK installs its callbacks.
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
        if pc == self.addr["func_02088f58"]:
            dst, size = (cpu.reg_read(reg) for reg in ARGS[2:])
            wait, = self.words(cpu.reg_read(UC_ARM_REG_SP), 1)
            expect("descriptor DMA", (a, b, size, wait), (0, DESCRIPTOR, 192, 1))
            expect("descriptor slot", dst in range(SELECTED, SELECTED + 32 * 192, 192), True)
            self.events.append(("dma", a, b, dst, size))
            cpu.mem_write(dst, bytes(cpu.mem_read(b, size)))
        elif pc == self.addr["func_0208dc2c"]:
            if b == 16:
                self.events.append(("scan", *struct.unpack("<HHIH6s", cpu.mem_read(a, b))))
            elif b == 40:
                # The SDK leaves padding at +2 and +36.
                self.events.append(("connect", *struct.unpack("<H2xI24sI2xH", cpu.mem_read(a, b))))
            elif b == 64:
                self.events.append(("packet", *self.words(a, 16)))
            else:
                expect("measurement size", b, 10)
                self.events.append(("measure", *struct.unpack("<5H", cpu.mem_read(a, b))))
        elif pc == self.addr["func_0208dbb8"]:
            expect("request arguments", b in (0, 1, 4, 7), True)
            args = [cpu.reg_read(reg) for reg in ARGS[2:2 + b]]
            if b > 2:
                args.extend(self.words(cpu.reg_read(UC_ARM_REG_SP), b - 2))
            self.events.append(("request", a, b, *args))
        elif pc | 1 == ALLOCATE:
            self.events.append(("allocate", a, b))
            result = self.alloc
        elif pc | 1 == USER:
            # Events 2 and 3 supply a halfword on the stack, not a full word.
            value = int.from_bytes(cpu.mem_read(b, 2 if a in (2, 3) else 4), "little")
            self.events.append(("callback", a, value))
        elif pc | 1 in (PORT_A, PORT_B):
            self.events.append(("receive", pc | 1, a, b, cpu.reg_read(ARGS[2])))
        elif pc | 1 == FILTER:
            self.events.append(("filter", a))
            result = int(self.accept)
        else:
            event = {RELEASE: "release", OPTIONAL: "optional"}[pc | 1]
            self.events.append((event, a))
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def unregister(self):
        # The SDK normally removes this node at 0x0208DDFC on a successful
        # disable. These tests enter the installed callbacks directly.
        self.call("func_0208e058")
        expect("callback unlinked", self.words(self.addr["data_02140030"], 1), (0,))

    def reset(self):
        # Some controls intentionally stop before shutdown.
        if self.words(self.addr["data_02140030"], 1)[0]:
            self.unregister()
        self.events.clear()
        self.cpu.mem_write(CONTEXT, bytes(0x3000))
        self.store(self.context, CONTEXT)
        self.store(CONTEXT + 0xC8, ALLOCATE, RELEASE)
        self.call("KtNetAdHoc_SetUserCallback", CONTEXT, USER)
        # Make the SDK state check read 2 through its work pointer.
        self.store(self.radio, 1, WIRELESS)
        self.store(WIRELESS + 4, STATE)
        self.store(STATE, 2)
        self.cpu.mem_write(WIRELESS + 0x18, bytes(31 * 4))
        self.store(STATE + 12, 0)
        self.store(WIRELESS + 0xDC, 0)
        self.store(WIRELESS + 0x100, 0)

    def check_events(self, *expected):
        expect("callbacks", self.events, list(expected))
        self.events.clear()

    def status(self):
        for state in (0, 4, 5, 6, 0xFFFFFFFF):
            self.reset()
            self.store(CONTEXT, 9, 10, 11)
            self.call("KtNetAdHoc_SetStatus", CONTEXT, state, 0x67)
            expect("current and last", self.words(CONTEXT, 3), (state, 10, 11 if state in (5, 6) else state))
        # Only a new type 3 error changes both status and target to 5.
        for status, error, kind, current, target in (
            (1, 0, 3, 1, 2), (1, 1, 2, 1, 2), (5, 1, 3, 5, 2), (1, 1, 1, 5, 2), (1, 1, 3, 5, 5),
        ):
            self.reset()
            self.store(CONTEXT, status, 2, 3)
            self.store(CONTEXT + 0x14, error, kind)
            self.call("KtNetAdHoc_NotifyError", CONTEXT, 0x10203, 0x10405)
            expect("error state", self.words(CONTEXT, 3), (current, target, 3))
            self.check_events(("callback", 9, 0x04050203))
        self.store(CONTEXT + 0xD0, 0)
        self.call("KtNetAdHoc_NotifyUser", CONTEXT, 9, 0)
        self.check_events()
        self.store(CONTEXT + 0xC0, 0xA5A5A5A5)
        self.call("KtNetAdHoc_MarkScanEnding", CONTEXT, 0x123)
        expect("scan end", self.words(CONTEXT + 0xC0, 1), (0xA5A52302,))

    def memory(self):
        self.reset()
        self.store(self.context, 0)
        self.call("KtNetAdHoc_CallOptionalHandler", 8)
        self.store(self.context, CONTEXT)
        self.call("KtNetAdHoc_CallOptionalHandler", 9)
        self.store(CONTEXT + 0x2F3C, OPTIONAL)
        self.call("KtNetAdHoc_CallOptionalHandler", 10)
        self.check_events(("optional", 10))
        for size in (1, 17, 512):
            for allocation in (BUFFER, 0):
                self.alloc = allocation
                self.cpu.mem_write(BUFFER - 1, b"\xA5" * (size + 2))
                expect("allocation", self.call("KtNetAdHoc_AllocCleared", CONTEXT, size, 32), self.alloc)
                self.check_events(("allocate", size, 32))
                value = bytes(size) if self.alloc else b"\xA5" * size
                expect("zeroed allocation", self.cpu.mem_read(BUFFER - 1, size + 2) == b"\xA5" + value + b"\xA5", True)
        for populated in (SLOTS, SLOTS[::2], ()):
            self.reset()
            self.store(self.selector, 7)
            for slot in populated:
                self.store(CONTEXT + slot, BUFFER + slot)
            self.call("KtNetAdHoc_FreeContext", CONTEXT)
            self.check_events(*[("release", BUFFER + off) for off in populated], ("release", CONTEXT))
            for site in [*(CONTEXT + off for off in SLOTS), self.context, self.selector]:
                expect("cleared pointer", self.words(site, 1), (0,))

    def boundary(self):
        # The last send helper and the following getter reference different contexts.
        helper = self.addr["KtNetAdHoc_RequestSend"]
        getter = self.addr["LinkSendQueue_Get"]
        expect("last wireless literal", self.words(helper + 0x70, 1), (self.addr["data_020a9208"],))
        expect("wireless filename", self.cpu.mem_read(self.addr["data_020a9208"], 21), b"kt_net_adhoc_wmapi.c\0")
        expect("next entry", getter, helper + 0x74)
        following = self.addr["sLinkSendQueue"]
        expect("next context", self.words(getter + 8, 1), (following,))
        for here, there in ((CONTEXT, 0), (0, PARENT), (CONTEXT, PARENT)):
            self.store(self.context, here)
            self.store(following, there)
            expect("wireless getter", self.call("KtNetAdHoc_GetContext"), here)
            expect("following getter", self.call("LinkSendQueue_Get"), there)
        self.store(following, 0)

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
            expect("channel mask", self.call("KtNetAdHoc_GetAllowedChannels"), 0 if result == -2 else mask)
            expect("measurement status", self.call("KtNetAdHoc_StartMeasureChannel", CONTEXT), result & 0xFFFFFFFF)
            expect("unavailable", self.words(CONTEXT, 3), (5, 5, 0))
            expect("error record", self.words(CONTEXT + 0x14, 3), (2, 3, ERROR))
            expect("channel range", self.words(CONTEXT + 0x24, 1), (0x650000,))
            self.check_events(("callback", 9, 0xFF))

    def power_on(self):
        # The SDK is initialized but disabled. Follow its callback slots,
        # independently of the indices used in the game's callback table.
        self.store(STATE, 0)
        self.store(WIRELESS, WIRELESS + 0x200)
        self.store(WIRELESS + 0x10, WIRELESS + 0x800)
        expect("enable", self.call("KtNetAdHoc_RequestEnable", CONTEXT), 0)
        self.check_events(("request", 3, 4, WIRELESS + 0x200, STATE, WIRELESS + 0x800, 0))
        expect("SDK callback list", self.words(self.addr["data_02140030"], 1), (self.addr["data_02140064"],))
        self.step(3, 0, state=1)
        self.check_events(("request", 5, 0))
        expect("enabled", self.words(CONTEXT, 1), (1,))
        self.step(5, 0, state=2)

    def begin(self, fixed):
        self.reset()
        self.store(CONTEXT + 4, 3)
        self.store(CONTEXT + 0xC4, ORIGINAL)
        self.store(CONTEXT + 0xE0, PARENT)
        self.parent_options(fixed)
        self.power_on()
        expect("state", self.words(CONTEXT, 3), (2, 3, 2))

    def parent_options(self, fixed):
        self.store(CONTEXT + 0x108, 1, 100)
        self.store(self.addr["data_020aec70"], 31)
        self.cpu.mem_write(CONTEXT + 0x2A, struct.pack("<H", 0x1234))
        self.cpu.mem_write(ORIGINAL, bytes(64))
        self.cpu.mem_write(PARENT, b"\xA5" * 64)
        self.cpu.mem_write(ORIGINAL + 0x32, struct.pack("<H", fixed))
        self.cpu.mem_write(CHANNELS, struct.pack("<H", 0x44B))
        self.store(SEED, 0x123454)

    def parent(self, selected):
        self.check_events(("request", 7, 1, PARENT))
        expect("parent callback", self.words(WIRELESS + 0x34, 1), (self.addr["KtNetAdHoc_OnSetParentParams"] | 1,))
        expected = bytearray(64)
        for offset, value in ((12, 0x1234), (24, 100), (50, selected)):
            struct.pack_into("<H", expected, offset, value)
        expect("parent parameters", self.cpu.mem_read(PARENT, 64), expected)
        expect("next TGID", self.cpu.mem_read(CONTEXT + 0x2A, 2), b"\x20\x00")
        expect("pending", self.words(CONTEXT + 16, 1), (2,))

    def table_entry(self, index, name):
        entry, = self.words(self.addr["sKtNetAdHocCallbacks"] + index * 4, 1)
        expect("callback table", entry, self.addr[name] | 1)
        return entry

    def installed(self, request):
        entry = self.table_entry(*CALLBACKS[request])
        callback, = self.words(self.sdk + 0x18 + 4 * request, 1)
        expect("installed callback", callback, entry)
        return callback

    def reply(self, request, *, error=0, subtype=0, event=0, peer=0):
        callback = self.installed(request)
        data = struct.pack("<5H", request, error, subtype, 0, event)
        data += bytes(range(10, 16)) + struct.pack("<HH", peer, 0) + bytes(range(24))
        self.cpu.mem_write(BUFFER, data)
        self.cpu.reg_write(ARGS[0], BUFFER)
        self.call_entry(callback)

    def start_parent(self):
        self.reply(7)
        self.check_events(("request", 8, 1, 1))
        expect("parent pending", self.words(CONTEXT, 5), (2, 3, 2, 0, 2))
        expect("no data request yet", self.words(WIRELESS + 0x50, 1), (0,))
        self.store(CONTEXT + 0xF4, 0x180, 0x500, SEND, RECEIVE)
        self.store(CONTEXT + 0x2F3C, OPTIONAL)

    def data_request(self, *, flag=0):
        # Supply the SDK state seen by the linked request validator.
        self.cpu.mem_write(PARENT + 0x16, struct.pack("<H", flag))
        self.store(STATE, 7)
        self.reply(8)
        option = 0 if flag else 0x10001
        self.check_events(("packet", 14, RECEIVE, 0x280, SEND, 0x180, *([0] * 7), 3, option, 0, 0))
        expect("data pending", self.words(CONTEXT, 5), (3, 3, 3, 0, 2))
        expect("not ready", self.words(CONTEXT + 0x38, 2), (0, 0))

    def ready(self, *, flag=0):
        self.start_parent()
        self.data_request(flag=flag)
        self.reply(14, subtype=10)
        self.check_events(("optional", BUFFER))
        expect("data ready", self.words(CONTEXT, 5), (3, 3, 3, 1, 0))
        expect("ready flags", self.words(CONTEXT + 0x38, 2), (1, 1))

    def parent_errors(self):
        # A change in the requested role cancels the follow-up to 7.
        self.begin(7)
        self.parent(7)
        self.store(CONTEXT + 4, 4)
        self.reply(7)
        self.check_events()
        expect("role changed", self.words(CONTEXT, 5), (2, 4, 2, 0, 0))
        expect("no follow-up", self.words(WIRELESS + 0x38, 1), (0,))
        for request in (7, 8, 14):
            self.begin(7)
            self.parent(7)
            if request != 7:
                self.start_parent()
            if request == 14:
                self.data_request()
            self.reply(request, error=3, subtype=10 if request == 14 else 0)
            self.check_events(("callback", 9, 3 << 16 | request))
            last = 3 if request == 14 else 2
            expect("parent error", self.words(CONTEXT, 8), (5, 3, last, 0, 0, 4, 1, (-21008) & 0xFFFFFFFF))
            expect("not ready", self.words(CONTEXT + 0x38, 2), (0, 0))
        # A successful reply without the matching SDK state fails locally.
        self.begin(7)
        self.parent(7)
        self.start_parent()
        self.reply(8)
        self.check_events(("callback", 9, 3 << 16 | 14))
        expect("local error", self.words(CONTEXT, 8), (5, 3, 3, 0, 0, 4, 1, (-11008) & 0xFFFFFFFF))
        expect("no request", self.words(WIRELESS + 0x50, 1), (0,))

    def peers(self, with_table):
        # Events 7 and 9 use the same persistent callback as parent start.
        self.store(CONTEXT + 0x104, PEERS if with_table else 0)
        expected = bytearray(b"\xA5" * (16 * 32 + 2))
        self.cpu.mem_write(PEERS - 1, bytes(expected))
        mask = 0
        for event, slot in ((7, 1), (7, 15), (9, 1), (9, 15)):
            self.reply(8, event=event, peer=slot)
            self.check_events(("callback", int(event == 9), 8), ("optional", BUFFER))
            offset = 1 + 32 * slot
            if event == 7:
                mask |= 1 << slot
                if with_table:
                    expected[offset:offset + 32] = b"\1\xA5" + bytes(range(10, 16)) + bytes(range(24))
            else:
                mask &= ~(1 << slot)
                if with_table:
                    expected[offset] = 0
            expect("peer mask", self.words(CONTEXT + 0x20, 1), (mask,))
            expect("peer table and guards", self.cpu.mem_read(PEERS - 1, len(expected)) == expected, True)
        self.store(CONTEXT + 0x110, 2, 3)
        for count in (1, 3, 2, 1, 3):
            self.reply(8, event=2)
            self.check_events(*([("callback", 8, 8)] if count == 3 else []))
            expect("periodic event", self.words(CONTEXT + 0x110, 2), (count, 3))
        self.store(CONTEXT + 0x110, 0)
        self.reply(8, event=2)
        self.check_events()
        expect("disabled event", self.words(CONTEXT + 0x110, 2), (0, 3))

    def measure(self, fixed):
        self.begin(fixed)
        expect("initial minimum", self.words(CONTEXT + 0x24, 1), (101 << 16,))
        for number, score, best, mask in (
            (1, 89, 89, 1), (2, 27, 27, 2), (4, 27, 27, 10), (7, 42, 27, 10), (11, 27, 27, 0x40A),
        ):
            self.check_events(("measure", 30, 3, 17, number, 30))
            expect("awaiting callback", self.words(CONTEXT + 16, 1), (2,))
            callback = self.installed(30)
            self.cpu.mem_write(BUFFER, struct.pack("<6H", 30, 0, 0, 0, number, score))
            self.cpu.reg_write(ARGS[0], BUFFER)
            self.call_entry(callback)
            expect("minimum and ties", self.words(CONTEXT + 0x24, 1), (best << 16 | mask,))
        # Channels 2, 4 and 11 tied. The initial seed starts at bit 4,
        # so the first set bit is 10. Probe wraparound for every seed.
        self.parent(11)
        for start, selected in enumerate((2, 2, 4, 4, 11, 11, 11, 11, 11, 11, 11, 2, 2, 2, 2, 2)):
            self.store(SEED, 0x123450 | start)
            expect("preferred channel", self.call("KtNetAdHoc_ChooseBestChannel", CONTEXT), selected)
        self.store(CONTEXT + 0x24, 0)
        expect("no preference", self.call("KtNetAdHoc_ChooseBestChannel", CONTEXT), 0)

    def start(self, flags=6, mask=1, loops=1, *, manual=False):
        self.reset()
        self.store(CONTEXT + 4, 2 if manual else 4)
        self.store(CONTEXT + 0xC4, ORIGINAL)
        self.store(CONTEXT + 0xE0, PARENT, PARENT + 0x100, DESCRIPTOR)
        self.cpu.mem_write(PARENT, bytes(0x140))
        self.store(ORIGINAL + 8, GROUP)
        self.call("KtNetAdHoc_InitScanResults", CONTEXT)
        self.call("KtNetAdHoc_InitScanOptions", CONTEXT)
        expect("default options", self.words(OPTIONS, 4), (0, 0xFFFF0001, 0xFFFFFFFF, 0))
        expect("empty slots", self.words(CONTEXT + 0x120, 17), (32 << 16, *([0] * 16)))
        self.call("KtNetAdHoc_SetScanCapacity", CONTEXT, 32 if manual else 2)
        self.cpu.mem_write(DESCRIPTOR, RESULT)
        self.cpu.mem_write(BUFFER, bytes(192))
        if manual:
            self.store(self.selector, 1)
            self.store(SEED, 2)
            self.cpu.mem_write(CHANNELS - 6, bytes(6))
            self.store(self.addr["sLinkAdHocTask"], TASK)
            self.cpu.mem_write(TASK, bytes(0x5C))
            self.call("Task_Init")
            self.call("Task_SetFree", RELEASE)
            self.call("Task_Register", TASK, 0x200000, 0x5000000,
                      self.addr["Link_UpdateAdHocTask"] | 1, self.addr["Link_EndAdHocTask"] | 1)
        else:
            self.store(OPTIONS, flags, 0x23120001, 0x67453456, mask | (44 << 16), 0, loops)
        self.cpu.mem_write(CHANNELS, struct.pack("<H", 0x44B))
        self.power_on()

    def step(self, req=10, event=4, *, error=0, state=None):
        callback = self.installed(req)
        self.store(self.state, state if state is not None else {10: 5, 11: 2, 12: 8}[req])
        self.cpu.mem_write(BUFFER, struct.pack("<4HI", req, error, 0, 0, event))
        self.cpu.reg_write(ARGS[0], BUFFER)
        self.call_entry(callback)

    def found(self, group=GROUP, avail=1, *, slot=0, stamp=0, length=128):
        # Distinguish the scanned address by its last byte. The SDK response
        # and the 192-byte descriptor are independent synthetic inputs.
        self.cpu.mem_write(BUFFER + 10, bytes(range(10, 184)))
        self.cpu.mem_write(BUFFER + 15, bytes([15 + slot]))
        if stamp:
            for offset in (0x10, 0x14, 0x16, 0x48):
                self.cpu.mem_write(BUFFER + offset, bytes([stamp]))
        self.store(BUFFER + 0x3C, group)
        self.cpu.mem_write(BUFFER + 0x43, bytes([avail]))
        self.cpu.mem_write(BUFFER + 0x36, struct.pack("<H", length))
        self.step(event=5 | 0x0B0A0000)

    def channel(self, channel=1, skipped=0, loops=1, address=b"\xff" * 6):
        self.check_events(("scan", 10, channel, DESCRIPTOR, 44, address))
        expect("misses", self.words(CONTEXT + 0x20, 1)[0] >> 16, skipped)
        expect("remaining", self.words(OPTIONS + 0x10, 1), (loops,))
        expect("scan active", self.words(CONTEXT + 0xC0, 1), (1,))

    def expiry(self):
        for flags, address in ((7, bytes.fromhex("122356344567")), (4, b"\xff" * 6)):
            # The default channel is 1. Choose a different first bit in the
            # ignored mask so using bit 2 instead of bit 1 is observable.
            self.start(flags, 0x44B if flags == 7 else 2)
            for i, (channel, count) in enumerate((
                (1, 0), (2, 0), (4, 1), (7, 3), (11, 6), (1, 11), (2, 11), (4, 12), (7, 14),
            )):
                self.channel(channel, count, address=address)
                expect("pending", self.words(CONTEXT + 16, 1), (2 if not i else 0,))
                self.step()
            self.check_events(SCAN_END)
            expect("expired", self.words(OPTIONS + 0x10, 1), (0,))
            expect("end state", self.words(CONTEXT + 0xC0, 1), (0x102,))
            self.step(11, 0)
            self.check_events(("callback", 3, 1))
            expect("stopped", self.words(CONTEXT, 5), (2, 2, 2, 0, 0))
            expect("stop result", self.words(CONTEXT + 0xC0, 1), (0x100,))
        self.start(loops=0)
        for count in (0, 15, 0, 15, 0):
            self.channel(1, count, 0)
            self.step()
        self.channel(1, 15, 0)
        expect("cancel", self.call("KtNetAdHoc_CancelScan", CONTEXT), 0)
        self.step()
        self.check_events(SCAN_END)
        self.step(11, 0)
        self.check_events(("callback", 3, 1))

    def select(self):
        self.start(14)
        self.channel()
        self.found()
        self.check_events(COPY, SCAN_END)
        expect("slot", self.words(CONTEXT + 0x124, 1), (300,))
        for dst, src, length in (
            (0x164, 10, 6), (0x224, 16, 2), (0x264, 20, 2),
            (0x2A4, 22, 32), (0x6A4, 54, 2), (0x700, 56, 128),
        ):
            expect("slot data", self.cpu.mem_read(CONTEXT + dst, length), self.cpu.mem_read(BUFFER + src, length))
        expect("saved descriptor", self.cpu.mem_read(SELECTED, 192), RESULT)
        expect("selected", self.words(OPTIONS + 0x1C, 3), (SELECTED, 0x4948, 0))
        self.step(11, 0)
        self.check_events(("callback", 3, 0), ("connect", 12, SELECTED, bytes(24), 1, 0))

    def connect(self, sdk=8, *, missed=0):
        self.store(CONTEXT + 0xF4, 0x180, 0x500, SEND, RECEIVE)
        self.store(CONTEXT + 0x2F3C, OPTIONAL)
        self.step(12, 6)
        self.check_events()
        self.step(12, 7 | 3 << 16, state=sdk)
        if sdk == 9:
            self.check_events(("callback", 4, 12), ("callback", 9, 3 << 16 | 14))
            expect("rejected", self.words(CONTEXT, 5), (5, 4, 4, 0, 0))
            return
        self.check_events(("callback", 4, 12),
                          ("packet", 14, RECEIVE, 0x280, SEND, 0x180, *([0] * 7), 3, 0x10001, 0, 0))
        expect("connecting", self.words(CONTEXT, 5), (4, 4, 4, 0, 2))
        self.reply(14, subtype=10)
        self.check_events(("optional", BUFFER))
        expect("client ready", self.words(CONTEXT, 5), (4, 4, 4, 2, 0))
        expect("client flags", self.words(CONTEXT + 0x20, 8), (1 | missed << 16, 0, 3, 0, 1, 0, 1, 1))

    def controls(self):
        # A zero override leaves channel 1 in place. The error on the
        # first advance prevents cancellation, so one last scan goes out.
        self.start(mask=0)
        self.channel()
        self.step()
        self.check_events(("callback", 9, 0xFF),
                          ("scan", 10, 1, DESCRIPTOR, 44, b"\xff" * 6))
        expect("empty channel mask", self.words(CONTEXT, 8), (5, 5, 2, 0, 0, 8, 3, ERROR))
        expect("counter exhausted", self.words(OPTIONS + 0x10, 1), (0,))
        self.step()
        self.check_events()

        self.start(mask=0x2000)
        self.channel(14)
        for mask in (0x4000, 0x8000):
            self.start(mask=mask)
            self.check_events(("callback", 9, 6 << 16 | 10))
            expect("invalid channel", self.words(CONTEXT, 8), (5, 5, 2, 0, 0, 5, 3, (-11003) & 0xFFFFFFFF))
        for group, avail, length in ((GROUP + 1, 1, 128), (GROUP, 2, 128), (GROUP, 1, 0)):
            self.start(14)
            self.channel()
            self.found(group, avail, length=length)
            self.channel(1, 15)
            expect("filtered", self.words(CONTEXT + 0x124, 1), (0,))
        # Only the local wildcard bypasses the length and group checks.
        self.start(14)
        self.channel()
        self.store(ORIGINAL + 8, 0xFFFFFFFF)
        self.found(GROUP + 1, 2, length=0)
        self.channel(1, 15)
        self.found(GROUP + 1, 3, length=0)
        self.check_events(COPY, SCAN_END)
        expect("wildcard match", self.words(CONTEXT + 0x124, 1), (300,))
        for req in (10, 11):
            self.start()
            self.channel()
            if req == 11:
                self.step()
                self.channel(1, 15)
                self.step()
                self.check_events(SCAN_END)
            self.step(req, 0, error=3)
            self.check_events(("callback", 9, 3 << 16 | req))
            expect("scan error", self.words(CONTEXT, 8),
                   (5, 4 if req == 10 else 2, 2, 0, 0, 4, 1, (-21008) & 0xFFFFFFFF))

    def pause(self, name, arg=0):
        """Pause the calling task at the wait loop. Give callbacks a separate stack."""
        cpu = self.cpu
        cpu.reg_write(UC_ARM_REG_SP, STACK - 0x1000)
        cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
        cpu.reg_write(ARGS[0], arg)
        pc = self.addr["KtNetAdHoc_WaitForIdle"]
        stop = cpu.hook_add(UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(), begin=pc, end=pc)
        try:
            cpu.emu_start(self.addr[name] | 1, RETURN, count=200000)
        finally:
            cpu.hook_del(stop)
        expect("waiting for reply", cpu.reg_read(UC_ARM_REG_PC), pc)
        return cpu.context_save()

    def wait(self, name, arg=0):
        saved = self.pause(name, arg)
        expect("busy", self.call("KtNetAdHoc_IsIdle", self.ctx), 0)
        return saved

    def resume(self, saved, result=0):
        expect("operation complete", self.call("KtNetAdHoc_IsIdle", self.ctx), 1)
        cpu = self.cpu
        cpu.context_restore(saved)
        cpu.emu_start(cpu.reg_read(UC_ARM_REG_PC) | 1, RETURN, count=200000)
        expect("return from wait", cpu.reg_read(UC_ARM_REG_PC), RETURN)
        expect("caller stack", cpu.reg_read(UC_ARM_REG_SP), STACK - 0x1000)
        if result is not None:
            expect("caller result", cpu.reg_read(ARGS[0]), result)

    def start_manual(self):
        self.start(manual=True)
        expect("idle", self.words(CONTEXT, 5), (2, 2, 2, 0, 0))
        # Deliberately enable automatic connection. The mode 1 caller disables it.
        self.store(OPTIONS, 8)
        saved = self.wait("func_02010290")
        expect("manual selection", self.words(OPTIONS, 1), (0,))
        self.check_events(("scan", 10, 1, DESCRIPTOR, 36, b"\xff" * 6))
        self.step()
        self.check_events(("scan", 10, 2, DESCRIPTOR, 36, b"\xff" * 6))
        self.resume(saved)

    def check_slot(self, index, available, first_byte=0x48):
        expect("selectable", self.call("Link_IsAdHocParentAvailable", index), int(available))
        self.cpu.mem_write(SEND, b"\xA5" * 18)
        self.call("Link_CopyAdHocParentData", SEND + 1, 16, index)
        data = bytes([first_byte, *range(0x49, 0x58)]) if available else bytes(16)
        expect("display data", self.cpu.mem_read(SEND, 18), b"\xA5" + data + b"\xA5")

    def manual(self, *, age=True):
        self.start_manual()
        self.found()
        self.check_events(COPY, ("scan", 10, 2, DESCRIPTOR, 36, b"\xff" * 6))
        if age:
            self.age()
            self.found(slot=1)
            self.check_events(COPY, ("scan", 10, 2, DESCRIPTOR, 36, b"\xff" * 6))
        self.found(slot=2)
        self.check_events(("dma", 0, DESCRIPTOR, SELECTED + 192, 192),
                          ("scan", 10, 2, DESCRIPTOR, 36, b"\xff" * 6))
        self.call("Task_RunFrame")
        self.check_events(("callback", 2, 3))
        saved = self.wait("func_02010304", 1)
        self.check_events()
        expect("queued choice", self.words(OPTIONS + 0x1C, 3), (SELECTED + 192, 0x4948, 0))
        expect("scan ending", self.words(CONTEXT + 0xC0, 1), (2,))
        self.step()
        self.check_events(SCAN_END)
        self.step(11, 0)
        self.check_events(("callback", 3, 0), ("connect", 12, SELECTED + 192, bytes(24), 1, 0))
        self.connect(missed=1)
        self.resume(saved)

    def age(self):
        # The task decrements before testing for a visible result.
        for frame in range(1, 301):
            self.call("Task_RunFrame")
            visible = frame <= 285
            expect("visible mask and lifetime", self.words(CONTEXT + 0x120, 2),
                   (32 << 16 | int(visible), 300 - frame))
            if frame in (1, 285, 286, 300):
                self.check_slot(0, visible)
                expect("list size", self.call("func_020101c4"), int(visible))
        self.check_events(("callback", 2, 1), ("callback", 2, 1))
        expect("expired choice", self.call("func_02010304", 0), 0xFFFFFFFF)
        self.check_events()

    def results(self):
        self.start_manual()
        for index in range(32):
            self.found(slot=index)
            self.check_events(("dma", 0, DESCRIPTOR, SELECTED + 192 * index, 192),
                              ("scan", 10, 2, DESCRIPTOR, 36, b"\xff" * 6))
        self.found(slot=32)
        self.check_events(("scan", 10, 4, DESCRIPTOR, 36, b"\xff" * 6))
        expect("full table", self.call("func_020101c4"), 32)
        self.call("Task_RunFrame")
        self.check_events(("callback", 2, 0xFFFF))
        expect("32 lifetimes", self.words(CONTEXT + 0x124, 16), (0x012B012B,) * 16)
        # Withdraw all but the last. The event mask is only 16 bits wide.
        for index in range(31):
            self.found(slot=index, avail=0)
            expect("one scan per withdrawal", len(self.events), 1)
            expect("next scan", self.events.pop()[:2], ("scan", 10))
            if index == 0:
                # The event reports changed bits even when others stay set.
                self.call("Task_RunFrame")
                self.check_events(("callback", 2, 1))
        self.call("Task_RunFrame")
        self.check_events(("callback", 2, 0xFFFE))
        expect("visible high slot", self.call("func_020101c4"), 32)
        self.check_slot(30, False)
        self.check_slot(31, True)
        expect("visible mask", self.words(CONTEXT + 0x120, 1), (32 << 16,))
        self.found(slot=31, avail=0)
        self.check_events(("scan", 10, 11, DESCRIPTOR, 36, b"\xff" * 6))
        self.call("Task_RunFrame")
        self.check_events()
        expect("no high-slot event", self.call("func_020101c4"), 0)

    def refresh(self):
        self.start(14, loops=0)
        self.channel(loops=0)
        self.store(OPTIONS + 0x18, FILTER)
        self.accept = False
        self.found()
        scan = ("scan", 10, 1, DESCRIPTOR, 44, b"\xff" * 6)
        self.check_events(COPY, ("filter", DESCRIPTOR), scan)
        self.accept = True
        self.found(avail=0)
        self.check_events(scan)
        expect("withdrawn", self.words(CONTEXT + 0x124, 1), (14,))
        # A known address bypasses both filters, including the group check.
        self.cpu.mem_write(DESCRIPTOR + 0x48, b"\x23\x01")
        self.found(group=GROUP + 1, stamp=0x62, length=64)
        self.check_events(COPY, scan)
        expect("renewed", self.words(CONTEXT + 0x124, 1), (300,))
        expect("new data", self.words(CONTEXT + 0x224, 1), (0x1162,))
        expect("first length", self.words(CONTEXT + 0x264, 1), (0x1514,))
        expect("first name", self.cpu.mem_read(CONTEXT + 0x2A4, 32), bytes(range(0x16, 0x36)))
        expect("updated length", self.words(CONTEXT + 0x6A4, 1), (64,))
        expect("updated payload", self.cpu.mem_read(CONTEXT + 0x700, 128), self.cpu.mem_read(BUFFER + 56, 128))
        expect("updated descriptor", self.cpu.mem_read(SELECTED, 192), self.cpu.mem_read(DESCRIPTOR, 192))
        self.check_slot(0, True, 0x62)
        self.found(slot=1)
        self.check_events(("dma", 0, DESCRIPTOR, SELECTED + 192, 192), ("filter", DESCRIPTOR), SCAN_END)
        expect("new choice", self.words(OPTIONS + 0x1C, 3), (SELECTED + 192, 0x123, 0))

    def close(self, *, child):
        self.store(STATE, 10 if child else 9, 0, 0, 1)
        self.call("KtNetAdHoc_SetSendBuffer", CONTEXT, SEND, 32)
        expect("ready role", self.call("KtNetAdHoc_GetActiveRole", CONTEXT), 2 if child else 1)
        saved = self.wait("Link_EndAdHocChild" if child else "Link_EndAdHocParent")
        self.check_events(("request", 16, 0))
        self.step(16, 0, state=8 if child else 7)
        expect("no role", self.call("KtNetAdHoc_GetActiveRole", CONTEXT), 0)
        if child:
            self.check_events(("request", 13, 1, 1))
            self.step(13, 1 | 1 << 16, state=2)
            self.check_events(("request", 1, 0), ("callback", 6, 13))
            self.step(1, 0, state=2)
            self.check_events(("optional", BUFFER))
        else:
            self.check_events(("request", 9, 0))
            self.step(9, 0, state=2)
            self.check_events()
        self.resume(saved, 1)
        expect("closed", self.words(CONTEXT, 5), (2, 2, 2, 0, 0))
        expect("cleared send", self.words(OPTIONS + 0x28, 2), (0, 0))
        expect("cleared ID", self.call("KtNetAdHoc_GetAssociationId", CONTEXT), 0)

    def client_errors(self):
        for error, code in ((1, -32002), (3, -21008)):
            self.select()
            self.step(12, 0, error=error)
            self.check_events(("callback", 9, 0xFF if error == 1 else 3 << 16 | 12))
            expect("connect error", self.words(CONTEXT, 8),
                   (5, 4, 2, 0, 0, 2 if error == 1 else 4, 1, code & 0xFFFFFFFF))
        self.select()
        self.step(12, 6)
        expect("pending", self.words(CONTEXT + 16, 1), (2,))
        self.step(12, 26)
        self.check_events()
        expect("cleared pending", self.words(CONTEXT + 16, 1), (0,))
        expect("event 26", self.words(CONTEXT + 0x30, 1), (1,))
        for ready in (False, True):
            self.select()
            if ready:
                self.connect()
            self.step(12, 9)
            self.check_events(("callback", 5, 12), ("callback", 9, 0xFF))
            expect("connection lost", self.words(CONTEXT, 8),
                   (5, 4, 4 if ready else 2, 2 if ready else 0, 0, 2, 1, (-32100) & 0xFFFFFFFF))
            expect("lost peer", self.call("KtNetAdHoc_GetPeerMask", CONTEXT), 0)
            expect("inactive role", self.call("KtNetAdHoc_GetActiveRole", CONTEXT), 0)
            details = SEND + 0x200
            expect("error", self.call("KtNetAdHoc_GetError", CONTEXT, details, details + 4), 2)
            expect("type and code", self.words(details, 2), (1, (-32100) & 0xFFFFFFFF))
            self.call("KtNetAdHoc_ClearError", CONTEXT)
            expect("cleared error", self.call("KtNetAdHoc_GetError", CONTEXT, 0, 0), 0)

    def start_manual_parent(self):
        self.start(manual=True)
        self.parent_options(7)
        saved = self.wait("Link_StartAdHocParent")
        self.parent(7)
        self.ready()
        self.resume(saved)

    def ports(self, *, child):
        self.call("KtNetAdHoc_SetReceiveCallback", CONTEXT, PORT_A)
        self.store(CONTEXT + 0x2F38, PORT_B)
        peer = 0 if child else 3
        expect("association ID", self.call("KtNetAdHoc_GetAssociationId", CONTEXT), 3 if child else 0)
        expect("peer mask", self.call("KtNetAdHoc_GetPeerMask", CONTEXT), int(child))
        expect("send ready", self.call("KtNetAdHoc_GetSendReady", CONTEXT), 1)
        for port, target, offset in ((13, PORT_A, 0x40), (4, PORT_B, 0x80)):
            callback, = self.words(WIRELESS + 0xCC + 4 * port, 1)
            expect("installed port callback", callback, self.addr["KtNetAdHoc_OnPortEvent"] | 1)
            for ptr, length in ((RECEIVE, 61), (0, 0)):
                self.store(BUFFER, 0x82, port << 16 | 21, 0, ptr, 3 << 16 | length)
                self.cpu.reg_write(ARGS[0], BUFFER)
                self.call_entry(callback)
                self.check_events(("receive", target, peer, ptr, length))
                expect("receive flag", self.words(CONTEXT + offset + peer * 4, 1), (int(bool(ptr)),))
        self.store(BUFFER + 4, 9)
        self.cpu.reg_write(ARGS[0], BUFFER)
        self.call_entry(callback)
        self.check_events(("receive", PORT_A, peer, 0, 0), ("receive", PORT_B, peer, 0, 0))

    def retire(self):
        # Start a second connection and retire without first requesting EndMP.
        self.manual(age=False)
        self.store(STATE, 10, 0, 0, 1)
        self.call("Link_RequestAdHocTaskEnd")
        expect("retirement requested", self.words(TASK + 0x38, 1), (1,))
        saved = self.wait("Task_RunFrame")
        self.check_events(("request", 1, 0))
        expect("task id removed", self.words(TASK + 0x10, 2), (0, 0))
        expect("shutdown target", self.words(CONTEXT + 4, 1), (0,))
        self.step(1, 0, state=2)
        self.check_events(("optional", BUFFER), ("request", 6, 0))
        self.step(6, 0, state=1)
        self.check_events(("request", 4, 0))
        self.unregister()
        self.step(4, 0, state=0)
        self.check_events()
        expect("disabled", self.words(CONTEXT, 5), (0,) * 5)
        self.resume(saved, None)
        released = (PARENT, PARENT + 0x100, DESCRIPTOR, SEND, RECEIVE, CONTEXT, TASK)
        self.check_events(*[("release", item) for item in released])
        expect("released SDK", self.words(self.radio, 2), (0, 0))
        expect("cleared context", self.words(self.context, 1), (0,))
        expect("cleared task", self.words(self.addr["sLinkAdHocTask"], 1), (0,))
        retired = self.addr["sTasks"] + 0x4C4
        expect("empty retirement queue", self.words(retired, 2), (retired, retired))
        self.call("Task_RunFrame")
        self.check_events()


    def advertisement(self):
        params = self.call("Link_GetAdHocParentParams")
        expect("parent params", params, self.addr["sLinkAdHocParentParams"])
        data = self.addr["sLinkAdHocParentData"]
        expected = bytearray(64)
        struct.pack_into("<I4xI3H", expected, 0, data, 0x1540, 0, 1, 3)
        struct.pack_into("<H", expected, 24, 200)
        struct.pack_into("<HH", expected, 52, 128, 128)
        expect("initial params", self.cpu.mem_read(params, 64), expected)
        expect("initial user data", self.cpu.mem_read(data, 112), bytes(112))
        for size in (112, 3, 0):
            # The halfword copy also transfers the last padding byte for odd lengths.
            self.cpu.mem_write(data, b"-" * 112)
            self.cpu.mem_write(BUFFER, bytes(range(114)))
            expect("advertise", self.call("Link_AdvertiseAdHocParentData", BUFFER, size, 1), 0)
            end = (size + 1) & ~1
            expect("user data", self.cpu.mem_read(data, 112), bytes(range(end)).ljust(112, b"-"))
            struct.pack_into("<H", expected, 4, size)
            expect("advertised length", self.cpu.mem_read(params, 64), expected)
        self.call("Link_SetAdHocParentData", 0, 113)
        expect("cleared user data", self.cpu.mem_read(data, 112), bytes(112))
        expect("cleared params", self.cpu.mem_read(params, 64), expected)

        cpu = self.cpu
        pc = self.addr["OS_Terminate"]
        stop = cpu.hook_add(UC_HOOK_CODE, lambda machine, *_: machine.emu_stop(), begin=pc, end=pc)
        try:
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
            cpu.reg_write(ARGS[0], BUFFER)
            cpu.reg_write(ARGS[1], 113)
            cpu.emu_start(self.addr["Link_SetAdHocParentData"] | 1, RETURN, count=500)
        finally:
            cpu.hook_del(stop)
        expect("oversized advertisement", cpu.reg_read(UC_ARM_REG_PC), pc)
        expect("no oversized write", cpu.mem_read(data, 112), bytes(112))

    def deliver(self, callback, request, *, error=0, mask=0):
        self.cpu.mem_write(BUFFER, struct.pack("<6H", request, error, 0, 0, 0, mask))
        self.cpu.reg_write(ARGS[0], BUFFER)
        self.call_entry(callback)

    def extra_callbacks(self):
        # Indication 0x80 reaches slot 4 through SDK work +0xC8. No request
        # site selects slots 18 and 21. Exercise those entries directly.
        for index, name, request in (
            (4, "KtNetAdHoc_OnIndication", 0x80),
            (18, "KtNetAdHoc_CheckCallback18Error", 0),
            (21, "KtNetAdHoc_ForwardCallback21", 0),
        ):
            self.reset()
            self.store(CONTEXT + 0x2F3C, OPTIONAL)
            callback = self.table_entry(index, name)
            for error in (0, 3):
                self.store(CONTEXT + 0x3C, 0)
                self.deliver(callback, request, error=error)
                events = [("callback", 9, 3 << 16 | request)] if error else []
                if index == 21:
                    events.append(("optional", BUFFER))
                self.check_events(*events)
                expect("callback flag", self.words(CONTEXT + 0x3C, 1), (int(index == 21),))
                expect("callback error", self.words(CONTEXT + 0x14, 3),
                       (4, 3, -21008 & 0xFFFFFFFF) if error else (0, 0, 0))

    def peer_state(self, child):
        self.store(STATE, 10 if child else 9, 0, 0, 1)
        self.store(WIRELESS + 0x14C, 1 if child else 0x18)
        self.cpu.mem_write(STATE + 0x188, struct.pack("<H", 3 if child else 0))
        self.cpu.mem_write(STATE + 0x182, struct.pack("<H", 0 if child else 0x18))

    def flush(self, size, ready, *events):
        self.call("KtNetAdHoc_SetSendBuffer", CONTEXT, SEND, size)
        expect("queued", self.words(OPTIONS + 0x28, 2), (SEND, size))
        self.call("Link_FlushAdHocSend")
        self.check_events(*events)
        expect("consumed", self.words(OPTIONS + 0x28, 2), (0, 0))
        expect("send gate", self.call("KtNetAdHoc_GetSendReady", CONTEXT), ready)

    def transmit(self, *, child):
        if child:
            self.manual(age=False)
        else:
            self.start_manual_parent()
        self.peer_state(child)
        expect("parent", self.call("Link_IsAdHocParent"), int(not child))
        self.call("Link_PauseAdHocSend", 1)
        self.call("Link_SetAdHocPacketOption", 0x5A)
        self.call("Task_RunFrame")
        expect("paused task", self.words(TASK + 0x4C, 2), (1, 0x5A))
        expect("send ready", self.words(TASK + 0x3C, 1), (1,))
        self.check_events()
        self.cpu.mem_write(PARENT + 0x34, struct.pack("<H", 40))
        self.cpu.mem_write(ORIGINAL + 0x36, struct.pack("<H", 32))
        limit = 32 if child else 40
        mask = 1 if child else 0x18
        callback = self.table_entry(19, "KtNetAdHoc_OnSend")
        self.flush(limit + 1, 1)
        self.store(WIRELESS + 0x14C, 0)
        self.flush(limit, 1)
        self.store(WIRELESS + 0x14C, mask)
        for error in (0, 3):
            self.flush(limit, 0, ("request", 15, 7, SEND, limit, mask, 13, 2, callback, 0))
            self.flush(4, 0)
            self.deliver(callback, 15, error=error)
            self.check_events(("callback", 9, 3 << 16 | 15) if error else ("callback", 7, 15))
            expect("ready after send", self.call("KtNetAdHoc_GetSendReady", CONTEXT), 1)
        expect("send error", self.words(CONTEXT + 0x14, 3), (4, 1, -21008 & 0xFFFFFFFF))

    def sharing(self, interval):
        # Exercise the alternate MP callback branch with an explicit work area.
        self.begin(7)
        self.parent(7)
        self.start_parent()
        self.data_request()
        self.peer_state(False)
        self.store(CONTEXT + 0x34, 1)
        self.store(CONTEXT + 0x2C, interval)
        self.store(CONTEXT + 0xEC, SHARING)
        self.cpu.mem_write(ORIGINAL + 0x10, struct.pack("<H", 4))
        self.cpu.mem_write(ORIGINAL + 0x36, struct.pack("<H", 32))
        self.reply(14, subtype=10)
        packets = 2 if interval == 1 else 1
        self.check_events(*[
            ("request", 15, 7, SHARING + i * 512, 164, 0x18, 12, 1, self.addr["func_0208f290"] | 1, SHARING)
            for i in range(packets)
        ])
        expect("sharing setup", struct.unpack("<8H", self.cpu.mem_read(SHARING + 0x80E, 16)),
               (31, 32, 5, 164, 12, packets - 1, 0, 1))
        expect("normal sends gated", self.words(CONTEXT + 0x38, 2), (0, 0))

    def disconnect_peers(self):
        self.start_manual_parent()
        self.peer_state(False)
        expect("no peers", self.call("Link_IsAdHocConnected"), 0)
        for enabled in (0, 1):
            self.call("Link_SetAdHocEntryState", enabled)
            self.check_events(("request", 33, 1, enabled))
            self.reply(33)
            self.check_events()
        self.store(CONTEXT + 0x20, 0x18)
        for aid, mask in ((3, 8), (None, 16)):
            # The game counts the low four bits. The connection test uses all sixteen.
            expect("peer count", self.call("Link_CountAdHocPeers"), int(aid is not None))
            expect("connected", self.call("Link_IsAdHocConnected"), 1)
            if aid is None:
                result = self.call("Link_DisconnectAllAdHocPeers")
            else:
                result = self.call("Link_DisconnectAdHocPeer", aid)
            expect("disconnect", result, 0)
            self.check_events(("request", 13, 1, mask))
            expect("removed before reply", self.call("KtNetAdHoc_GetPeerMask", CONTEXT), 16 if aid is not None else 0)
            callback = self.table_entry(15, "KtNetAdHoc_OnDisconnectChildren")
            expect("mask callback", self.words(WIRELESS + 0x18 + 13 * 4, 1), (callback,))
            self.deliver(callback, 13, mask=mask)
            self.check_events(("callback", 6, 13))
        expect("all gone", self.call("Link_IsAdHocConnected"), 0)
        # With an empty mask, 0x0200F264 compares the incoming r5.
        for incoming, result in ((0, 0), (1, 0xFFFFFFFF)):
            self.cpu.reg_write(UC_ARM_REG_R5, incoming)
            expect("empty mask result", self.call("Link_DisconnectAllAdHocPeers"), result)
            self.check_events()

    def disconnect_parent(self):
        self.manual(age=False)
        self.peer_state(True)
        expect("child connected", self.call("Link_IsAdHocConnected"), 1)
        self.call("Link_SetAdHocEntryState", 1)
        self.check_events()
        saved = self.wait("Link_DisconnectAdHocPeer", 3)
        self.check_events(("request", 13, 1, 1))
        expect("role cleared", self.call("KtNetAdHoc_GetActiveRole", CONTEXT), 0)
        self.step(13, 1 | 1 << 16, state=2)
        self.check_events(("request", 1, 0), ("callback", 6, 13))
        self.step(1, 0, state=2)
        self.check_events(("optional", BUFFER))
        self.resume(saved)
        expect("child disconnected", self.call("Link_IsAdHocConnected"), 0)


class Registration(Wireless):
    """Start with the game heap and let the task allocate the wireless context."""

    def __init__(self, root, *, available=True):
        super().__init__(root)
        self.count = self.addr["gOverlayState"] + 0x28
        self.task_ptr = self.addr["sLinkAdHocTask"]
        self.vblank = self.addr["gGameState"] + 8
        self.available = available
        self.fills = []
        self.sizes = []
        self.freed = []
        self.targets = []
        for name in ("Heap_Alloc", "Heap_Free", "func_02088e9c", "KtNetAdHoc_EndComm", "KtNetAdHoc_RequestReset"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, self.observe, name, begin=pc, end=pc)
        expect("heap", self.call("NNS_FndCreateExpHeapEx", HEAP, 0x10000, 0), HEAP)
        self.store(self.count + 4, HEAP)
        self.call("Task_Init")
        self.call("Task_SetAlloc", self.addr["Game_AllocCallback"] | 1)
        self.call("Task_SetFree", self.addr["Game_FreeCallback"] | 1)
        # Start with PXI initialized, an ARM7 readiness mask and an existing
        # counter. No hardware handshakes or time-of-day reads.
        self.store(self.addr["data_0213e3dc"], 1)
        self.store(0x02FFFF8C, int(available) << 10)
        self.store(self.addr["data_020aec70"], 0x1234)
        self.store(SEED, 2)
        self.cpu.mem_write(CHANNELS - 6, bytes(6) + struct.pack("<H", 0x44B))

    def observe(self, cpu, pc, size, name):
        a, b, c, d = (cpu.reg_read(reg) for reg in ARGS)
        if name == "Heap_Alloc":
            expect("heap group", c, 3)
            self.sizes.append((a, 2**32 - b))
        elif name == "Heap_Free":
            self.freed.append(a)
        elif name in ("KtNetAdHoc_EndComm", "KtNetAdHoc_RequestReset"):
            self.targets.append((name, *self.words(a + 4, 1)))
        else:
            wait, = self.words(cpu.reg_read(UC_ARM_REG_SP), 1)
            expect("DMA fill", (a, c, d, wait), (0, 0, 0xF00, 1))
            self.fills.append(b)
            cpu.mem_write(b, bytes(d))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def check_released(self):
        for addr in (self.count, self.task_ptr, self.context, self.vblank):
            expect("cleared owner", self.words(addr, 1), (0,))
        expect("SDK cleared", self.words(self.radio, 2), (0, 0))
        expect("release count", (len(self.freed), len(set(self.freed)), self.freed[-1]), (15, 15, self.task))
        self.call("Task_RunFrame")
        expect("no double free", len(self.freed), 15)
        self.check_events()

    def register(self):
        result = self.call("Link_CreateAdHocTask", limit=5000000), self.cpu.reg_read(ARGS[1])
        self.task, = self.words(self.task_ptr, 1)
        self.ctx, = self.words(self.context, 1)
        expect("task within heap", HEAP < self.task <= HEAP + 0x10000 - 0x5C, True)
        expect("allocation sequence", self.sizes, [
            (0x5C, 4), *[(0x78C, 4)] * 4, (24, 4), (0x1000, 32), (24, 4),
            (0x2F44, 32), (0xF00, 32), (64, 32), (32, 32), (192, 32), (160, 32), (896, 32),
        ])
        if not self.available:
            expect("missing ARM7 service", (result, self.ctx, self.fills), ((0, 0), 0, []))
            expect("before retirement", (self.words(self.count, 1), len(self.freed)), ((8,), 7))
            expect("task already retired", self.words(self.task + 16, 2), (0, 0))
            self.call("Task_RunFrame")
            self.check_released()
            return
        expect("first registration", result, (0x10000000 | self.task >> 4, 0))
        expect("task id", self.words(self.task + 16, 2), result)
        expect("same registration", (self.call("Link_CreateAdHocTask"), self.cpu.reg_read(ARGS[1])), result)
        expect("no new allocation", (len(self.sizes), self.words(self.count, 1)), (15, (15,)))
        expect("ad-hoc mode", self.words(self.selector, 1), (1,))
        expect("VBlank", self.words(self.vblank, 1), (self.addr["Link_FlushAdHocSend"] | 1,))
        expect("initial task options", self.words(self.task + 0x4C, 3), (1, 0, 0))
        expect("context option", self.words(self.ctx + 0x2F40, 1), (4,))
        expect("TGID", self.words(self.ctx + 0x28, 1), (0x12350000,))
        expect("context callbacks", self.words(self.ctx + 0xC4, 5), (
            self.addr["sLinkAdHocParentParams"], self.addr["Link_AllocAdHocWork"] | 1, self.addr["Link_FreeAdHocWork"] | 1,
            self.addr["Link_OnAdHocEvent"] | 1, self.addr["Link_ReceiveAdHocPacket"] | 1,
        ))
        expect("transfer sizes", self.words(self.ctx + 0xF4, 2), (160, 896))
        expect("scan capacity", self.words(self.ctx + 0x120, 1), (32 << 16,))
        self.sdk, = self.words(self.ctx + 0xDC, 1)
        self.state = self.sdk + 0x500
        expect("SDK", self.words(self.radio, 2), (1, self.sdk))
        expect("DMA destination", self.fills, [self.sdk])
        expect("SDK work", self.words(self.sdk, 5), (self.sdk + 512, self.state, 0, self.sdk + 0xD00, self.sdk + 0xE00))
        expect("initial state", self.words(self.ctx, 8), (0,) * 8)
        indication = self.table_entry(4, "KtNetAdHoc_OnIndication")
        expect("indication callback", self.words(self.sdk + 0xC8, 1), (indication,))
        self.call("Task_RunFrame")
        self.check_events()

    def check_handlers(self):
        # The two task callbacks take no arguments. Use distinct addresses
        # and record the jump targets independently of register contents.
        calls = []
        handles = []
        for setter, name in (("Link_SetAdHocConnectCallback", "func_02012bb0"),
                             ("Link_SetAdHocDisconnectCallback", "func_02012bc0")):
            pc = self.addr[name]
            self.call(setter, pc | 1)
            handles.append(self.cpu.hook_add(
                UC_HOOK_CODE, lambda cpu, addr, *_: calls.append(addr), begin=pc, end=pc
            ))
        try:
            for event in (0, 4, 1, 5, 9, 2):
                self.store(self.task + 0x34, 0)
                self.call("KtNetAdHoc_NotifyUser", self.ctx, event, BUFFER)
                expect("disconnect event", self.call("Link_HasAdHocDisconnect"), int(event in (1, 5)))
                expect("list changed", self.words(self.task + 0x44, 1), (int(event == 2),))
        finally:
            for hook in handles:
                self.cpu.hook_del(hook)
        expect("handler targets", calls, [self.addr["func_02012bb0"]] * 2 + [self.addr["func_02012bc0"]] * 2)
        self.call("Link_SetAdHocConnectCallback", 0)
        self.call("Link_SetAdHocDisconnectCallback", 0)
        self.store(self.task + 0x44, 0)

    def enable(self, *, child):
        saved = self.wait("func_02010290" if child else "func_020102c4")
        expect("target", self.words(self.ctx + 4, 1), (4 if child else 3,))
        self.check_events(("request", 3, 4, self.sdk + 0x200, self.state, self.sdk + 0xE00, 0))
        self.step(3, 0, state=1)
        self.check_events(("request", 5, 0))
        return saved

    def disable(self):
        self.check_events(("request", 4, 0))
        self.unregister()
        self.step(4, 0, state=0)
        self.check_events()
        expect("disabled", self.words(self.ctx, 5), (0,) * 5)

    def shutdown(self):
        self.check_events(("request", 1, 0))
        self.step(1, 0, state=2)
        self.check_events(("request", 6, 0))
        self.step(6, 0, state=1)
        self.disable()

    def retire_task(self, *, disabled=False, powered=True):
        self.call("Link_RequestAdHocTaskEnd")
        if disabled:
            self.call("Task_RunFrame")
        else:
            saved = self.wait("Task_RunFrame")
            if powered:
                self.shutdown()
            else:
                self.disable()
            self.resume(saved, None)
        self.check_released()

    def recover(self, kind, error, status, code, *, notify=False):
        saved = self.enable(child=False)
        self.step(5, 0, state=2)
        self.check_events(("measure", 30, 3, 17, 1, 30))
        self.step(30, 1, state=2, error=error)
        self.check_events()
        self.resume(saved, 0xFFFFFFFF)
        expect("error from measurement", self.words(self.ctx + 0x14, 3), (status, kind, code & 0xFFFFFFFF))
        expect("requires reset or shutdown", self.call("Link_NeedsAdHocResetOrShutdown"), int(kind != 2))
        expect("task flag after event 9", self.call("Link_HasAdHocDisconnect"), 0)
        if notify:
            # Event 5 sets the independent disconnect flag without replacing the error.
            self.call("KtNetAdHoc_NotifyUser", self.ctx, 5, BUFFER)
            expect("task flag after event 5", self.call("Link_HasAdHocDisconnect"), 1)
            expect("error retained", self.words(self.ctx + 0x14, 3), (status, kind, code & 0xFFFFFFFF))
        self.targets.clear()
        saved = self.pause("func_0200ffbc")
        # EndComm rewrites the target. Observe it before the nested reset.
        expect("recovery targets", self.targets, {
            1: [("KtNetAdHoc_RequestReset", 2)],
            2: [],
            3: [("KtNetAdHoc_EndComm", 0), ("KtNetAdHoc_RequestReset", 0)],
        }[kind])
        expect("cleared error", self.words(self.ctx + 0x14, 3), (0, 0, 0))
        if kind == 1:
            self.check_events(("request", 1, 0))
            self.step(1, 0, state=2)
        elif kind == 3:
            self.shutdown()
        self.check_events()
        self.resume(saved, 1)
        expect("task flag cleared", self.call("Link_HasAdHocDisconnect"), 0)
        expect("error cleared", self.call("Link_NeedsAdHocResetOrShutdown"), 0)
        expect("recovery state", self.words(self.ctx, 5), {
            1: (2, 2, 2, 0, 0), 2: (2, 3, 2, 0, 0), 3: (0, 0, 0, 0, 0),
        }[kind])
        self.retire_task(disabled=kind == 3)

    def power_failure(self, error):
        saved = self.enable(child=True)
        self.step(5, 0, state=1, error=error)
        self.check_events()
        # The mode 1 wrapper returns zero even on failure. Read the actual error.
        self.resume(saved)
        kind, code = {1: (3, -21002), 15: (2, -23009)}[error]
        expect("failed power on", self.words(self.ctx + 0x14, 3), (7, kind, code & 0xFFFFFFFF))
        saved = self.pause("func_0200ffbc")
        if kind == 3:
            expect("end before scanning", self.targets, [("KtNetAdHoc_EndComm", 0)])
            self.disable()
        else:
            expect("no new request", self.targets, [])
            expect("power stays off", self.words(self.ctx, 5), (1, 4, 1, 0, 0))
        self.check_events()
        expect("cleared error", self.words(self.ctx + 0x14, 3), (0, 0, 0))
        self.resume(saved, 1)
        self.retire_task(disabled=kind == 3, powered=False)

    def scan(self, error=0):
        saved = self.enable(child=True)
        self.step(5, 0, state=2)
        descriptor, = self.words(self.ctx + 0xE8, 1)
        self.check_events(("scan", 10, 1, descriptor, 36, b"\xff" * 6))
        self.step(error=error)
        self.resume(saved)
        expect("scan active", self.cpu.mem_read(self.ctx + 0xC0, 1), b"\x01")
        if error:
            self.check_events()
        else:
            self.check_events(("scan", 10, 2, descriptor, 36, b"\xff" * 6))

    def cancel_scan(self):
        self.scan()
        saved = self.wait("Link_CancelAdHocScan")
        self.check_events()
        expect("scan ending", self.cpu.mem_read(self.ctx + 0xC0, 2), b"\x02\x01")
        self.step()  # Reply to the outstanding channel 2 scan.
        self.check_events(SCAN_END)
        self.step(11, 0)
        self.check_events()
        self.resume(saved)
        expect("scan ended", self.cpu.mem_read(self.ctx + 0xC0, 1), b"\0")
        expect("idle", self.call("Link_IsAdHocBusy"), 0)
        self.retire_task()

    def receive_packets(self):
        saved = self.enable(child=False)
        self.step(5, 0, state=2)
        for channel in (1, 2, 4, 7, 11):
            self.check_events(("measure", 30, 3, 17, channel, 30))
            self.step(30, channel | (channel + 10) << 16, state=2)
        params, = self.words(self.ctx + 0xE0, 1)
        self.check_events(("request", 7, 1, params))
        expect("lowest score", self.cpu.mem_read(params + 50, 2), b"\x01\0")
        self.step(7, 0, state=2)
        self.check_events(("request", 8, 1, 1))
        self.step(8, 0, state=7)
        send, receive = self.words(self.ctx + 0xFC, 2)
        self.check_events(("packet", 14, receive, 448, send, 160, *([0] * 7), 3, 0x10001, 0, 0))
        self.store(self.state, 9, 0, 0, 1)
        self.reply(14, subtype=10)
        self.resume(saved)
        self.check_events()
        callback, = self.words(self.sdk + 0xCC + 13 * 4, 1)
        expect("port 13 callback", callback, self.table_entry(20, "KtNetAdHoc_OnPortEvent"))
        queue, = self.words(self.addr["sLinkReceiveQueue"], 1)
        data, = self.words(queue + 12, 1)
        expect("empty receive queue", self.words(queue, 3), (0, 0, 4096))
        payload = bytes(range(128))
        self.cpu.mem_write(RECEIVE, payload)

        def deliver(size):
            self.store(BUFFER, 0x82, 13 << 16 | 21, 0, RECEIVE if size else 0, 3 << 16 | size)
            self.cpu.reg_write(ARGS[0], BUFFER)
            self.call_entry(callback)
            self.check_events()

        def consume(offset, size):
            address = self.call("LinkReceiveQueue_Peek", queue, BUFFER)
            expect("payload pointer", address, data + offset + 4)
            expect("length", self.words(BUFFER, 1), (size,))
            expect("peer and length", self.cpu.mem_read(address - 4, 4), struct.pack("<BBH", 3, 0, size))
            expect("received bytes", self.cpu.mem_read(address, size), payload[:size])
            self.call("LinkReceiveQueue_Pop", queue)

        deliver(13)
        deliver(0)
        expect("null packet ignored", self.words(queue, 2), (0, 20))
        deliver(5)
        consume(0, 13)
        consume(20, 5)
        expect("queue drained", self.words(queue, 2), (32, 32))
        # Advance both cursors to 4084 using real deliveries and reads.
        for i in range(30):
            deliver(128)
            consume(32 + 132 * i, 128)
        deliver(88)
        consume(3992, 88)
        expect("near end", self.words(queue, 2), (4084, 4084))
        deliver(13)
        expect("wrapped", self.words(queue, 2), (4084, 20))
        expect("wrap marker", self.words(data + 4084, 1), (0x100,))
        consume(0, 13)
        expect("after wrap", self.words(queue, 2), (20, 20))
        self.retire_task()

    def scan_failure(self, error):
        self.scan(error)
        status, target, reason, kind, code = {
            3: (5, 4, 4, 1, -21008),
            15: (2, 4, 3, 2, -23009),
            1: (5, 5, 5, 3, -21002),
        }[error]
        expect("scan failed", self.words(self.ctx, 8), (status, target, 2, 0, 0, reason, kind, code & 0xFFFFFFFF))
        saved = self.pause("func_0200ffbc")
        if kind == 1:
            self.check_events(("request", 1, 0))
            self.step(1, 0, state=2)
        self.check_events()
        if kind == 3:
            expect("shutdown target", self.targets, [("KtNetAdHoc_EndComm", 0)])
            expect("waiting in recovery", self.words(self.ctx, 8), (5, 2, 2, 0, 0, 0, 0, 0))
        else:
            self.resume(saved, 1)
            expect("recovered", self.words(self.ctx, 8), (2, 2 if kind == 1 else 4, 2, 0, 0, 0, 0, 0))
            self.call("Link_RequestAdHocTaskEnd")
            saved = self.wait("Task_RunFrame")
        # No second scan was issued. Do not invent a successful reply to unblock the wait.
        self.check_events()
        expect("scan ending", self.cpu.mem_read(self.ctx + 0xC0, 2), b"\x02\x01")
        expect("no pending request", self.call("KtNetAdHoc_IsRequestPending", self.ctx), 0)
        expect("busy", self.call("Link_IsAdHocBusy"), 1)
        self.call("Link_FlushAdHocSend")
        polls = []

        def observe_poll(cpu, pc, size, data):
            polls.append(self.words(self.ctx + 0xC0, 1))
            if len(polls) == 16:
                cpu.emu_stop()

        pc = self.addr["KtNetAdHoc_IsIdle"]
        handle = self.cpu.hook_add(UC_HOOK_CODE, observe_poll, begin=pc, end=pc)
        try:
            self.cpu.context_restore(saved)
            self.cpu.emu_start(self.cpu.reg_read(UC_ARM_REG_PC) | 1, RETURN, count=5000)
        finally:
            self.cpu.hook_del(handle)
        expect("still waiting", polls, [(0x102,)] * 16)
        expect("nothing released", self.freed, [])
        self.check_events()


def check_registration(root):
    Registration(root, available=False).register()
    for case in ((1, 3, 4, -21008), (2, 15, 3, -23009), (3, 1, 5, -21002)):
        task = Registration(root)
        task.register()
        task.recover(*case)
        task = Registration(root)
        task.register()
        task.scan_failure(case[1])
    task = Registration(root)
    task.register()
    task.recover(2, 15, 3, -23009, notify=True)
    for error in (1, 15):
        task = Registration(root)
        task.register()
        task.power_failure(error)
    task = Registration(root)
    task.register()
    task.check_handlers()
    task.cancel_scan()
    task = Registration(root)
    task.register()
    task.receive_packets()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for root in parser.parse_args().links:
        m = Wireless(root)
        m.status()
        m.memory()
        m.boundary()
        m.channel_failures()
        m.begin(7)
        m.parent(7)
        m.ready()
        m.peers(True)
        m.measure(0)
        m.ready(flag=1)
        m.peers(False)
        m.measure(6)  # Channel 6 is outside the mask of allowed channels.
        m.ready()
        m.start_manual_parent()
        m.ports(child=False)
        m.close(child=False)
        m.parent_errors()
        m.expiry()
        m.controls()
        m.results()
        m.refresh()
        m.manual()
        m.ports(child=True)
        m.close(child=True)
        m.retire()
        m.client_errors()
        m.select()
        m.connect(sdk=9)
        m.extra_callbacks()
        Wireless(root).advertisement()
        for child in (False, True):
            Wireless(root).transmit(child=child)
        for interval in (1, 2):
            Wireless(root).sharing(interval)
        Wireless(root).disconnect_peers()
        Wireless(root).disconnect_parent()
        check_registration(root)
        print(
            f"{root} OK: 9 helpers, 5 status changes, 5 errors, 6 allocations, 3 cleanup cases, "
            "4 channel failures, 10 measurements, 34 selections, 4 parent starts, 5 parent controls, "
            "8 peer changes, 12 timer events, 32 scan slots, 300 frames, "
            "manual and automatic selection, two ports, both shutdown paths and task retirement, "
            "15 heap releases, 3 recovery types, 2 power failures and 3 bounded scan waits, "
            "parent data, 2 send limits, 2 sharing modes, peer disconnection and receive queue wrap"
        )


if __name__ == "__main__":
    main()
