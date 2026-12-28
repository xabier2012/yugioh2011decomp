"""Exercise the linked send and receive queues with paired and three-peer ARM instances and synthetic SDK replies.

Run tools/check_link_queue.py build/eur after building the reference image.
The first assignment uses the parent task. Subsequent requests and queue
pressure are test inputs, including the target 4 parser case.
"""

import argparse
import struct
from pathlib import Path

from check_adhoc import ARGS, BUFFER, RECEIVE, RESULT, Registration, Wireless, expect
from check_display_cells import RETURN, STACK
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R5, UC_ARM_REG_SP

ERROR = 0xFFFFFFFF


def check_receive(root, guard):
    m = Registration(root)
    m.register()
    queue = m.call("LinkReceiveQueue_Get")
    data, = m.words(queue + 12, 1)
    expect("queue size", m.words(queue, 3), (0, 0, 4096))
    expect("callbacks", m.words(queue + 16, 2),
           (m.addr["Link_AllocAdHocBuffer"] | 1, m.addr["Link_FreeAdHocBuffer"] | 1))
    value = bytes((n * 7 + 3) & 255 for n in range(2048))
    m.cpu.mem_write(BUFFER, value)
    count = BUFFER + 2048

    def write(size, peer=3):
        return m.call("LinkReceiveQueue_Push", queue, peer, BUFFER, size)

    def peek(offset, size, peer=3):
        p = m.call("LinkReceiveQueue_Peek", queue, count)
        expect("peek", p, data + offset + 4)
        expect("peer and length", m.words(p - 4, 1), (peer | size << 16,))
        expect("bytes", m.cpu.mem_read(p, size), value[:size])
        expect("output length", m.words(count, 1), (size,))
        expect("stable head", m.call("LinkReceiveQueue_Peek", queue, count), p)
        m.call("LinkReceiveQueue_Pop", queue)

    expect("null queue", m.call("LinkReceiveQueue_Push", 0, 3, BUFFER, 8), ERROR)
    expect("null packet", m.call("LinkReceiveQueue_Push", queue, 3, 0, 8), 0)
    expect("null peek", m.call("LinkReceiveQueue_Peek", 0, count), 0)
    m.call("LinkReceiveQueue_Pop", 0)
    m.call("LinkReceiveQueue_Pop", queue)
    expect("empty", m.words(queue, 2), (0, 0))
    m.store(count, 0x01020304)
    expect("empty peek", m.call("LinkReceiveQueue_Peek", queue, count), 0)
    expect("unchanged", m.words(count, 1), (0x01020304,))

    # Body plus the four-byte header must fit twice.
    expect("too long", write(2045), ERROR)
    expect("still empty", m.words(queue, 2), (0, 0))
    expect("largest", write(2044), 0)
    expect("second largest", write(2044, 2), ERROR if guard else 0)
    if guard:
        expect("rejected exact end", m.words(queue, 2), (0, 2048))
        peek(0, 2044)
        expect("after reading first", write(2044, 2), 0)
        peek(2048, 2044, 2)
    expect("write at exact end", m.words(queue, 2), (0, 0))
    expect("exact end aliases empty", m.call("LinkReceiveQueue_Peek", queue, count), 0)
    # This time the reader advances before the second packet.
    expect("largest again", write(2044), 0)
    peek(0, 2044)
    expect("second", write(2044, 2), 0)
    expect("exact end with reader", m.words(queue, 2), (2048, 0))
    peek(2048, 2044, 2)
    expect("both wrapped", m.words(queue, 2), (0, 0))

    # Walk near the end. Leave just one unconsumed packet and wrap.
    for size, offset in ((60, 0), (2044, 64)):
        expect("push before wrap", write(size), 0)
        peek(offset, size)
    expect("tail", write(1964, 1), 0)
    expect("positions", m.words(queue, 2), (2112, 4080))
    expect("wrap", write(2044, 2), 0)
    expect("marker", m.words(data + 4080, 1), (0x100,))
    expect("positions after wrap", m.words(queue, 2), (2112, 2048))
    expect("would overwrite", write(60), ERROR)
    expect("unmodified", m.words(queue, 2), (2112, 2048))
    expect("leave four bytes", write(56), 0)
    peek(2112, 1964, 1)
    peek(0, 2044, 2)
    peek(2048, 56)
    expect("drained", m.words(queue, 2), (2108, 2108))
    expect("zero payload", write(0), 0)
    peek(2108, 0)
    expect("empty after zero length", m.words(queue, 2), (2112, 2112))

    expect("fill to end", write(1980), 0)
    peek(2112, 1980)
    expect("wrapped to start", m.words(queue, 2), (0, 0))

    # A 124-byte payload fits the 128-byte ad-hoc limit. Keep the reader
    # at zero for 32 sends to distinguish the boundary from an oversized test.
    for index in range(31 if guard else 32):
        expect("ordinary write", write(124), 0)
        expect("write cursor", m.words(queue, 2), (0, ((index + 1) * 128) % 4096))
    if guard:
        expect("reject packet 32", write(124), ERROR)
        for index in range(31):
            peek(index * 128, 124)
        expect("last packet after drain", write(124), 0)
        peek(31 * 128, 124)
    expect("empty after 32 packets", m.call("LinkReceiveQueue_Peek", queue, count), 0)

    # Insufficient space at the front still leaves a wrap marker.
    expect("first", write(2044), 0)
    expect("second", write(2036, 2), 0)
    expect("wrap blocked", write(16), ERROR)
    expect("rejected positions", m.words(queue, 2), (0, 4088))
    expect("marker written", m.words(data + 4088, 1), (0x100,))
    peek(0, 2044)
    peek(2048, 2036, 2)
    expect("empty near end", m.words(queue, 2), (4088, 4088))
    m.call("Link_RequestAdHocTaskEnd")
    m.call("Task_RunFrame")
    m.check_released()
    expect("retired queue", m.call("LinkReceiveQueue_Get"), 0)


def check_serial(root):
    """Run the serial task up to the driver boundary and loop fragments back through the queues."""
    m = Registration(root)
    calls = []

    def driver(cpu, pc, size, name):
        calls.append(name)
        cpu.reg_write(ARGS[0], int(name == "KtNetSio_TryClose"))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in ("KtNetSio_Init", "KtNetSio_Update", "KtNetSio_TryClose"):
        addr = m.addr[name]
        m.cpu.hook_add(UC_HOOK_CODE, driver, name, begin=addr, end=addr)
    m.call("func_020119d0", limit=5000000)
    tx = m.call("LinkSendQueue_Get")
    rx = m.call("LinkReceiveQueue_Get")
    expect("serial registration", calls, ["KtNetSio_Init"])
    expect("serial queues", m.sizes[-3:], [(24, 4), (2048, 32), (24, 4)])
    expect("serial capacity", m.words(rx, 3), (0, 0, 2048))
    payload = bytes(range(29))
    m.cpu.mem_write(BUFFER, payload)
    expect("serial send", m.call("func_02011934", 7, BUFFER, len(payload)), 1)
    # Copy the two packed fragments to the other queue instead of using a device.
    for offset, size, flags in ((0, 16, 1), (16, 13, 2)):
        expect("serial fragment", m.call("LinkSendQueue_Pack", tx, RECEIVE, 24, 0, 0), 24)
        expected = struct.pack("<HHHBB", 7, offset, size, flags, 0) + payload[offset:offset + size]
        expect("serial data", m.cpu.mem_read(RECEIVE, 24), expected.ljust(24, b"\0"))
        expect("serial push", m.call("LinkReceiveQueue_Push", rx, 0, RECEIVE, 24), 0)
    m.cpu.mem_write(BUFFER, b"\xA5" * 32)
    expect("other tag", m.call("func_0201197c", 6, BUFFER), 0)
    expect("still queued", m.words(rx, 2), (0, 56))
    expect("untouched", m.cpu.mem_read(BUFFER, 32), b"\xA5" * 32)
    expect("serial read", m.call("func_0201197c", 7, BUFFER), len(payload))
    expect("joined message", m.cpu.mem_read(BUFFER, 32), payload + b"\xA5" * 3)
    expect("serial drained", m.words(rx, 2), (56, 56))
    expect("too long for serial", m.call("LinkReceiveQueue_Push", rx, 0, BUFFER, 1021), ERROR)
    expect("serial maximum", m.call("LinkReceiveQueue_Push", rx, 0, BUFFER, 1020), 0)
    m.call("LinkReceiveQueue_Pop", rx)
    expect("serial positions", m.words(rx, 2), (1080, 1080))
    m.call("func_020118e8")
    expect("serial shutdown", calls, ["KtNetSio_Init", "KtNetSio_Update", "KtNetSio_TryClose"])
    expect("serial queues released", (m.call("LinkSendQueue_Get"), m.call("LinkReceiveQueue_Get")), (0, 0))
    expect("only task allocations left", m.words(m.count, 1), (5,))


def check_send(root):
    """Split a borrowed message, drop only an unsent one and pack two more in order."""
    m = Registration(root)
    m.register()
    queue = m.call("LinkSendQueue_Get")
    expect("new send queue", m.words(queue, 4), (0, 0, 0, 0))
    expect("null queue", m.call("LinkSendQueue_HasPending", 0), 0)
    m.store(queue, 0xFFFFFFFE)
    payload = bytes(range(28))
    m.cpu.mem_write(BUFFER, payload)
    # Use the same no-op callback as the control message builder.
    callback = m.addr["Link_IgnoreSendResult"]
    results = []

    def notify(cpu, pc, size, data):
        results.append(tuple(cpu.reg_read(reg) for reg in ARGS))

    m.cpu.hook_add(UC_HOOK_CODE, notify, begin=callback, end=callback)

    def push(tag, size, flags=3):
        return m.call("LinkSendQueue_Push", queue, tag, 2, flags, 5, size, BUFFER, callback | 1)

    def pack(capacity, expected, override=False):
        m.cpu.mem_write(RECEIVE, b"\xA5" * 64)
        expect("packed bytes", m.call("LinkSendQueue_Pack", queue, RECEIVE, capacity, override, 9), len(expected))
        expect("fragments and guard", m.cpu.mem_read(RECEIVE, 64), expected.ljust(64, b"\xA5"))

    expect("last usable ID", push(7, 13), 0xFFFFFFFE)
    expect("skip reserved ID", push(8, 3), 0)
    expect("pending", m.call("LinkSendQueue_HasPending", queue), 1)
    pack(8, b"")
    pack(16, struct.pack("<HHHBB", 0x1007, 0, 8, 1, 5) + payload[:8])
    expect("partial message", results, [])
    m.call("LinkSendQueue_DropUnsent", queue)
    expect("dropped", results, [(2, 0, 8, 2)])
    expect("new ID", push(9, 3, 1), 1)
    m.call("LinkSendQueue_DropUnsent", queue)
    pack(28, struct.pack("<HHHBB", 0x1007, 8, 5, 2, 9) + payload[8:13] + bytes(3)
         + struct.pack("<HHHBB", 0x1009, 0, 3, 3, 9) + payload[:3] + bytes(1), override=True)
    expect("finished in order", results[1:], [(1, 0xFFFFFFFE, 7, 2), (1, 1, 9, 2)])
    expect("empty", m.call("LinkSendQueue_HasPending", queue), 0)
    expect("clearable", push(10, 4), 2)
    m.call("LinkSendQueue_Clear", queue)
    expect("clear without callback", len(results), 3)
    expect("empty lists", m.words(queue, 4), (3, 0, 0, 0))
    expect("only four nodes released", (len(m.freed), m.words(m.count, 1)), (4, (15,)))
    # Queue a nonempty payload through the same writer as the assignment.
    msg = m.addr["data_020b69b0"]
    header = struct.pack("<4BH", 1, 5, 4, 2, 0x1234)
    m.cpu.mem_write(BUFFER, header + payload[:3])
    expect("message ID", m.call("Link_QueueMessage", msg, BUFFER, 11, BUFFER + 6, 3, 2, 0), 3)
    m.cpu.mem_write(BUFFER, bytes(9))
    pack(20, struct.pack("<HHHBB", 0x100B, 0, 9, 3, 5) + header + payload[:3] + bytes(3))
    expect("message callback", results[-1], (1, 3, 11, 2))
    expect("released message", m.words(m.count, 1), (15,))
    m.cpu.mem_write(msg + 0x24, b"\xfe")
    expect("last option", m.call("Link_NextPacketOption", msg), 255)
    expect("skip option zero", m.call("Link_NextPacketOption", msg), 1)
    m.freed.clear()
    m.call("Link_RequestAdHocTaskEnd")
    m.call("Task_RunFrame")
    m.check_released()
    expect("retired sender", m.call("LinkSendQueue_Get"), 0)


class Sender(Registration):
    def begin_parent(self):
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
        self.store(self.sdk + 0x14C, 2)
        self.cpu.mem_write(self.state + 0x182, b"\x02\0")
        self.reply(8, event=7, peer=1)
        self.check_events()
        self.call("Link_PauseAdHocSend", 0)

    def schedule(self, peer):
        msg = self.addr["data_020b69b0"]
        mask = 2 | (1 << peer)
        if peer != 1:
            self.store(self.sdk + 0x14C, mask)
            self.cpu.mem_write(self.state + 0x182, struct.pack("<H", mask))
            self.reply(8, event=7, peer=peer)
            self.check_events()
        self.call("func_02012bb0")  # Parent callback, including the connected-mask comparison.
        expect("connected mask", self.words(msg + 0x1C, 1), (mask,))
        pending = [1, peer] if peer in (2, 3) else [1]
        expect("new peers", self.cpu.mem_read(msg + 0x28, 4), bytes(pending).ljust(4, b"\0"))
        expect("pending count", self.cpu.mem_read(msg + 0x30, 1), bytes([len(pending)]))
        if peer == 4:
            # The scheduler scans slots 0..3. Only the test supplies target 4.
            expect("synthetic target", self.call("Link_SendAssignment", msg, peer, 0, 2), 1)
            return
        index = pending.index(peer)
        expect("first check", self.call("Link_IsAssignmentReady", msg, index), 0)
        expect("second check", self.call("Link_IsAssignmentReady", msg, index), 1)
        self.call("Link_AssignPendingPeer", msg, index)
        expect("assigned mask", self.cpu.mem_read(msg + 0x27, 1), bytes([1 << peer]))
        expect("peer option", self.call("Link_GetPeerOption", msg, peer), 2)

    def send(self, sequence, target):
        msg = self.addr["data_020b69b0"]
        queue = self.call("LinkSendQueue_Get")
        send = self.addr["data_020b4c40"]
        if sequence == 0:
            self.schedule(target)
        else:
            expect("enqueue", self.call("Link_SendAssignment", msg, target, 0, 2), 1)
        expect("transient allocations", self.sizes[15:], [(6, 4), (40, 4)] * (sequence + 1))
        first, last = self.words(queue + 8, 2)
        data, = self.words(first + 0x20, 1)
        expect("one queued message", first == last and data != first != 0, True)
        expect("pending", self.call("LinkSendQueue_HasPending", queue), 1)
        self.call("Task_RunFrame")
        expect("consumed", self.words(queue, 4), (sequence + 1, 0, 0, 0))
        expect("packet releases", self.freed, [data, first])
        self.freed.clear()  # Addresses can be reused on the next send.
        expect("heap count", self.words(self.count, 1), (15,))
        expect("VBlank input", self.words(self.ctx + 0x2F28, 2), (send, 16))
        vblank, = self.words(self.vblank, 1)
        self.call_entry(vblank)
        callback = self.table_entry(19, "KtNetAdHoc_OnSend")
        mask = 2 | (1 << target) if sequence == 0 else 2
        self.check_events(("request", 15, 7, send, 16, mask, 13, 2, callback, 0))
        payload = bytes(self.cpu.mem_read(send, 16))
        expect("message", payload, struct.pack("<3HBB4BHH", 0, 0, 6, 3, 2, 0x10, 2, target, 0, sequence, 0))
        self.deliver(callback, 15)
        self.check_events()
        return payload


class Receiver(Registration):
    def callback(self, cpu, pc, size, data):
        if pc != self.addr["func_02088f58"]:
            return super().callback(cpu, pc, size, data)
        channel, src, dst, length = (cpu.reg_read(reg) for reg in ARGS)
        wait, = self.words(cpu.reg_read(UC_ARM_REG_SP), 1)
        descriptor, = self.words(self.ctx + 0xE8, 1)
        expect("descriptor DMA", (channel, src, dst, length, wait), (0, descriptor, self.ctx + 0x1700, 192, 1))
        self.events.append(("dma", channel, src, dst, length))
        cpu.mem_write(dst, bytes(cpu.mem_read(src, length)))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def begin_child(self, peer=1):
        self.scan()
        group, = self.words(self.addr["sLinkAdHocParentParams"] + 8, 1)
        expect("group", group, 0x1540)
        descriptor, = self.words(self.ctx + 0xE8, 1)
        self.cpu.mem_write(descriptor, RESULT)
        self.found(group)
        selected = self.ctx + 0x1700
        self.check_events(("dma", 0, descriptor, selected, 192), ("scan", 10, 2, descriptor, 36, b"\xff" * 6))
        self.call("Task_RunFrame")
        expect("visible result", self.call("func_020101c4"), 1)
        saved = self.wait("func_02010304", 0)
        self.step()
        self.check_events(("request", 11, 0))
        self.step(11, 0)
        self.check_events(("connect", 12, selected, bytes(24), 1, 0))
        self.step(12, 6)
        self.step(12, 7 | peer << 16)
        send, receive = self.words(self.ctx + 0xFC, 2)
        self.check_events(("packet", 14, receive, 448, send, 160, *([0] * 7), 3, 0x10001, 0, 0))
        self.reply(14, subtype=10)
        self.resume(saved)
        self.store(self.state, 10, 0, 0, 1)
        self.store(self.sdk + 0x14C, 1)
        self.cpu.mem_write(self.state + 0x188, b"\1\0")
        expect("mode", self.call("func_0200ceec"), 1)
        expect("child", self.call("Link_IsParent"), 0)
        expect("AID", self.call("Link_GetLocalPeer"), peer)
        self.check_events()

    def receive(self, payload):
        callback, = self.words(self.sdk + 0xCC + 13 * 4, 1)
        expect("receive callback", callback, self.table_entry(20, "KtNetAdHoc_OnPortEvent"))
        self.cpu.mem_write(RECEIVE, payload)
        self.store(BUFFER, 0x82, 13 << 16 | 21, 0, RECEIVE, len(payload))
        self.cpu.reg_write(ARGS[0], BUFFER)
        self.call_entry(callback)
        self.check_events()

    def trace(self):
        trace = []

        def observe(cpu, pc, size, event):
            trace.append((event, cpu.reg_read(UC_ARM_REG_R5), cpu.reg_read(ARGS[0])))

        returns = set()

        def watch_return(cpu, pc, size, data):
            # Editing the target check moves the call inside Link_ReceiveAssignment.
            site = cpu.reg_read(UC_ARM_REG_LR) & ~1
            if site not in returns:
                returns.add(site)
                cpu.hook_add(UC_HOOK_CODE, observe, "return", begin=site, end=site)

        start = self.addr["Link_DisconnectAllPeers"]
        self.cpu.hook_add(UC_HOOK_CODE, watch_return, begin=start, end=start)
        for name, delta, event in (("Link_DisconnectAllAdHocPeers", 0x30, "cmp"),
                                   ("Link_DisconnectAllPeers", 0x22, "status")):
            site = self.addr[name] + delta
            self.cpu.hook_add(UC_HOOK_CODE, observe, event, begin=site, end=site)
        return trace


class DuelMenu:
    """Run the menu's packet and decision paths without the rest of the scene."""

    def __init__(self, machine, overlay):
        self.machine = machine
        self.work = machine.addr["sDuelMenu"]
        self.dialog = machine.addr["sDuelMenuDialog"]
        self.state = machine.addr["sDuelMessages"]
        self.events = []
        machine.cpu.mem_write(machine.addr["func_ov007_0214c840"], overlay)
        machine.cpu.mem_map(0x04001000, 0x1000)
        machine.store(machine.addr["gDuelSetup"] + 0xBC, 0)
        machine.store(machine.addr["gLinkRematchState"], 0)
        for name in ("func_ov001_021436d4", "func_ov007_02154320", "func_ov007_0214f300",
                     "GameText_Get", "func_ov007_02154840"):
            pc = machine.addr[name]
            machine.cpu.hook_add(UC_HOOK_CODE, self.stub, name, begin=pc, end=pc)

    def stub(self, cpu, pc, size, name):
        result = 0
        if name == "GameText_Get":
            self.events.append(("text", cpu.reg_read(ARGS[0])))
            result = BUFFER
        elif name == "func_ov007_02154840":
            self.events.append(("open", *(cpu.reg_read(reg) for reg in ARGS[:3])))
        cpu.reg_write(ARGS[0], result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def reset(self):
        m = self.machine
        self.events.clear()
        m.cpu.mem_write(self.work, bytes(0x9E8))
        m.cpu.mem_write(self.state + 0x4C, bytes(0x38))
        m.store(self.dialog + 4, 0)
        m.store(self.work + 0x970, 1)
        m.store(self.work + 0x980, 7)
        m.store(self.work + 0x9DC, 1)

    def update(self):
        return self.machine.call("DuelMenu_Update", self.work, thumb=False)

    def reply(self, selection):
        self.reset()
        m = self.machine
        # Skip the phase dispatcher on the sender and complete its local prompt.
        m.store(self.work + 0x9DC, 3)
        m.store(self.dialog + 0xC, selection)
        m.store(self.work + 0x96C, 1)
        expect("local exit", self.update(), selection)
        expect("local prompt consumed", m.words(self.work + 0x96C, 1), (0,))
        expect("local acceptance", m.words(self.state + 0x4C, 1), (1 - selection,))

    def check_reply(self, value, delivered, strict):
        self.reset()
        m = self.machine
        applied = delivered and (not strict or value <= 1)
        expect("update", self.update(), 0)
        expect("queue drained", m.call("Link_CountQueuedRecords", 0), 0)
        expect("received", m.cpu.mem_read(self.work + 0x9E5, 1), bytes([delivered]))
        expect("reply", m.words(self.state + 0x60, 1), (value if applied else 0,))
        expect("reply flag", m.words(self.state + 0x70, 1), (int(applied),))
        phase = (0 if value else 2) if applied else 1
        expect("menu phase", m.words(self.work + 0x970, 1), (phase,))
        expect("wait timer", m.words(self.work + 0x980, 1), (0 if phase == 0 else 7,))
        expect("no early dialog", self.events, [])
        if phase == 2:
            expect("notice", self.update(), 0)
            expect("opponent left", self.events, [("text", 0x65C), ("open", self.dialog, 1, BUFFER)])
            expect("notice phase", m.words(self.work + 0x96C, 2), (1, 3))
            expect("notice dismissed", self.update(), 1)


def check_prompts(root, skip_rematch):
    """Keep the main callback and the menu's phase 7 live across a simulated scene change."""
    m = Wireless(root)
    m.cpu.mem_map(0x04001000, 0x1000)
    m.cpu.mem_write(m.addr["func_ov007_0214c840"], (root / "build/arm9_ov007.bin").read_bytes())
    setup = m.addr["gDuelSetup"]
    state = m.addr["gLinkRematchState"]
    overlay = m.addr["gOverlayState"]
    work = m.addr["sDuelMenu"]
    dialog = m.addr["sDuelMenuDialog"]
    menu = m.addr["func_ov007_0214cf58"]
    lobby = m.addr["func_ov006_021a369c"]
    events = []
    replies = {"func_0200ff68": 1, "func_02010170": 0, "Link_GetPlayerCount": 2, "GameText_Get": BUFFER,
               "func_ov007_02154840": 0}

    def marker():
        return m.cpu.mem_read(state, 1)[0]

    def intercept(cpu, pc, size, name):
        if name == "GameText_Get":
            events.append(("text", cpu.reg_read(ARGS[0])))
        elif name == "func_ov007_02154840":
            events.append(("open", *(cpu.reg_read(reg) for reg in ARGS[:3]), marker()))
        cpu.reg_write(ARGS[0], replies[name])
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for name in replies:
        pc = m.addr[name]
        m.cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc)

    def prepare(stage, result, armed=1, flag=2, mode=2):
        m.cpu.mem_write(setup, bytes(0x7E8))
        m.store(setup + 0x80, 3)
        m.store(setup + 0xA4, result, stage)
        m.store(setup + 0xB0, 1)
        m.store(setup + 0x488, 2)
        m.store(m.selector, mode)
        m.store(overlay + 0x20, 0, 0)
        m.cpu.mem_write(m.addr["data_020b988c"] + 0x11, bytes([flag]))
        m.cpu.mem_write(state, bytes([armed]))

    def update(stage, expected, target=None):
        expect("setup result", m.call("DuelSetup_Update"), 0)
        expect("stage and marker", (m.words(setup + 0xA8, 1)[0], marker()), (stage, expected))
        expect("transition", m.words(overlay + 0x20, 2), (int(target is not None), target or 0))
        if target:
            expect("overlay pair", m.words(overlay, 2), (7, 5) if target == menu else (6, 1))

    def prompt(text, phase=8):
        # Skip initialization and the fade up to tick 31. Preserve the callback's marker.
        events.clear()
        before = marker()
        m.cpu.mem_write(work, bytes(0x9E8))
        m.store(work + 0x9E0, 7)
        m.store(work + 0x980, 31)
        for timer, step in ((32, 7), (0, phase)):
            expect("menu tick", m.call("func_ov007_0214f300", work, thumb=False), 0)
            expect("fade", m.words(work + 0x980, 1), (timer,))
            expect("phase", m.words(work + 0x9E0, 1), (step,))
            opened = bool(text and timer == 0)
            expected = [("text", text), ("open", dialog, 2, BUFFER, before)] if opened else []
            expect("prompt", events, expected)
            expect("dialog and wait", m.words(work + 0x96C, 2), (int(opened),) * 2)
            expect("marker", marker(), 9 if opened and text == 7502 else before)

    prepare(1, 0, armed=0)
    update(2, 0, menu)
    prompt(1627)
    for result in (1, 2):
        prepare(3, result)
        if skip_rematch:
            update(0, 0, lobby)
        else:
            update(10, 2)
            update(2, 2, menu)
            prompt(7502)
            prompt(1627)  # Marker 9 no longer selects the rematch question.

    prepare(3, 0)
    update(4, 0)
    expect("next round", m.words(setup + 0x8C, 1), (1,))
    for armed, flag in ((0, 2), (1, 1), (1, 3), (2, 2)):
        prepare(3, 1, armed, flag)
        update(0, armed, lobby)
    for mode in (1, 3):
        prepare(3, 1, mode=mode)
        update(10, 2)
        update(2, 2, menu)
        prompt(None)
    prepare(3, 1, armed=2)
    m.store(setup + 0xB0, 0)
    prompt(None)
    m.store(setup + 0xB0, 1)
    m.store(setup + 0x454, 1)
    prompt(7502, phase=32)

    # The four-player branch continues into graphics loading after the prompt guard.
    prepare(3, 1, armed=2)
    m.store(setup + 0xBC, 1)
    m.cpu.mem_write(setup + 0x458, b"\x06")
    m.cpu.mem_write(work, bytes(0x9E8))
    m.store(work + 0x9E0, 7)
    m.store(work + 0x980, 32)
    events.clear()
    m.cpu.reg_write(ARGS[0], work)
    m.cpu.reg_write(UC_ARM_REG_SP, STACK)
    m.cpu.reg_write(UC_ARM_REG_LR, RETURN | 1)
    stop = m.addr["Display_InitLoadTarget"]
    m.cpu.emu_start(m.addr["func_ov007_0214f300"], stop, count=1000)
    expect("four-player graphics", m.cpu.reg_read(UC_ARM_REG_PC), stop)
    expect("four-player phase", m.words(work + 0x9E0, 1), (8,))
    expect("no four-player prompt", (events, marker(), m.words(work + 0x96C, 2)), ([], 2, (0, 0)))


class TrophyDisplay:
    """Keep the formatter, tilemap and tile clear live. Supply BG1 memory and stop at glyph drawing."""

    def __init__(self, menu):
        self.menu = menu
        self.m = m = menu.machine
        self.values = m.addr["gDuelSetup"] + 0x2DC
        self.language = m.addr["gTextState"] + 9 * 4
        self.events = []
        self.maps = (0x02380000, 0x02381000)
        self.tiles = (0x02384000, 0x02388000)
        self.targets = {"G2S_GetBG1ScrPtr": self.maps[0], "G2_GetBG1ScrPtr": self.maps[1],
                        "G2S_GetBG1CharPtr": self.tiles[0], "G2_GetBG1CharPtr": self.tiles[1]}
        for name in (*self.targets, "TextPage_DrawOutlined"):
            pc = m.addr[name]
            m.cpu.hook_add(UC_HOOK_CODE, self.observe, name, begin=pc, end=pc)

        for local in range(4):
            m.store(m.addr["gDuelSetup"] + 0x464, local)
            for player in range(4):
                slot = m.call("DuelMenu_GetPlayerSlot", menu.work, player, thumb=False)
                expect("menu slot", slot, player ^ (local & 1))
                for name, targets in (("DuelMenu_GetPlayerTilemap", self.maps), ("DuelMenu_GetPlayerTiles", self.tiles)):
                    expect(name, m.call(name, menu.work, player, thumb=False), targets[player & 1])

        for invalid in (4, ERROR):
            expect("out-of-range position", m.call("DuelMenu_GetPlayerSlot", menu.work, invalid, thumb=False), menu.work)

        # Exercise both pairs, both screens and the alternate row for even players.
        for player in range(4):
            for alternate in (0, 1):
                self.prepare(1, 0, 65535)
                m.store(m.addr["data_ov007_0215faf0"] + 4, alternate)
                m.call("DuelMenu_DrawTrophyValue", menu.work, player, thumb=False)
                self.verify_draw(player, self.original[player ^ 1], alternate)
        m.store(m.addr["data_ov007_0215faf0"] + 4, 0)

    def observe(self, cpu, pc, size, name):
        if name == "TextPage_DrawOutlined":
            page, text, dest, x = (cpu.reg_read(reg) for reg in ARGS)
            y, height = self.m.words(cpu.reg_read(UC_ARM_REG_SP), 2)
            number = bytes(cpu.mem_read(text, 8)).split(b"\0", 1)[0]
            self.events.append((page, number, dest, x, y, height, self.m.words(self.language, 1)[0]))
        cpu.reg_write(ARGS[0], self.targets.get(name, 0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def prepare(self, local, marker, old):
        m = self.m
        self.events.clear()
        m.store(m.addr["gDuelSetup"] + 0x464, local)
        m.cpu.mem_write(m.addr["gLinkRematchState"], bytes([marker]))
        self.slot = local ^ 1
        self.original = [111, 222, 333, 444]
        self.original[self.slot] = old
        m.cpu.mem_write(self.values, struct.pack("<4H", *self.original))
        self.lang = 6 if local else 2
        m.store(m.addr["gSaveProfile"] + 0x2438, self.lang << 8)
        m.call("Font_SetLanguage", self.lang)
        self.profile = bytes(m.cpu.mem_read(m.addr["gSaveProfile"], 0x3338))
        for tilemap, tiles in zip(self.maps, self.tiles):
            m.cpu.mem_write(tilemap, b"\xAA" * 0x800)
            m.cpu.mem_write(tiles, b"\xAA" * 0x4000)

    def verify(self, value, sync):
        m = self.m
        expected = self.original.copy()
        redraw = sync and value != expected[self.slot]
        if redraw:
            expected[self.slot] = value
        expect("duel values", struct.unpack("<4H", m.cpu.mem_read(self.values, 8)), tuple(expected))
        self.verify_draw(1, value if redraw else None, 0)
        m.cpu.mem_write(m.addr["gLinkRematchState"], b"\0")

    def verify_draw(self, player, value, alternate):
        m = self.m
        events = []
        engine = player & 1
        first = 0x1B0 if player < 2 else 0x1D0
        row = (9, 9, 19, 19)[player] + (2 if alternate and engine == 0 else 0)
        if value is not None:
            events.append((m.addr["gTextPage"], str(value).encode(), self.tiles[engine] + first * 32,
                           6, 3, 12, 1 if self.lang == 6 else self.lang))
        expect("trophy digits", self.events, events)
        for side in range(2):
            tilemap = bytearray(b"\xAA" * 0x800)
            tiles = bytearray(b"\xAA" * 0x4000)
            if value is not None and side == engine:
                for line in range(2):
                    start = first + line * 16
                    struct.pack_into("<16H", tilemap, (row + line) * 64 + 20, *range(start, start + 16))
                tiles[first * 32:first * 32 + 0x400] = bytes(0x400)
            expect("BG1 map", m.cpu.mem_read(self.maps[side], len(tilemap)) == tilemap, True)
            expect("BG1 clear", m.cpu.mem_read(self.tiles[side], len(tiles)) == tiles, True)
        expect("restored language", m.words(self.language, 1), (self.lang,))
        expect("unchanged profile", m.cpu.mem_read(m.addr["gSaveProfile"], len(self.profile)) == self.profile, True)


def data_delivery(root, directed, strict, keep_on_decline):
    """Run a parent and two children through the duel API with simulated SDK port events."""
    tx, first, second = Sender(root), Receiver(root), Receiver(root)
    children = (first, second)
    for machine in (tx, *children):
        machine.register()
    tx.begin_parent()
    for peer, rx in enumerate(children, 1):
        rx.begin_child(peer)
    msg = tx.addr["data_020b69b0"]
    queue = tx.call("LinkSendQueue_Get")

    def deliver(packet):
        for rx in children:
            rx.receive(packet)
            expect("ring drained", rx.call("func_02011d7c"), len(packet))

    def pack(expected, records):
        size = tx.call("LinkSendQueue_Pack", queue, RECEIVE, 128, 0, 0)
        expect("packed length", size, len(expected))
        packet = bytes(tx.cpu.mem_read(RECEIVE, size))
        expect("packed data", packet, expected)
        expect("released messages", (len(tx.freed), len(set(tx.freed))), (2 * records, 2 * records))
        tx.freed.clear()
        expect("no transient allocations", tx.words(tx.count, 1), (15,))
        deliver(packet)
        return packet

    deliver(tx.send(0, 1))
    if directed:
        tx.cpu.mem_write(BUFFER, bytes(8))
        expect("absent peer 2", tx.call("LinkDuel_Broadcast", 4, BUFFER, 8), 0)
        expect("no message for absent peer", tx.call("LinkSendQueue_HasPending", queue), 0)
    # Peer 1 is already assigned. Only peer 2 should enter the pending list.
    tx.store(tx.sdk + 0x14C, 6)
    tx.cpu.mem_write(tx.state + 0x182, b"\x06\0")
    tx.reply(8, event=7, peer=2)
    tx.check_events()
    tx.call("func_02012bb0")
    expect("only peer 2 pending", tx.cpu.mem_read(msg + 0x28, 4), b"\2\0\0\0")
    for ready in (0, 1):
        expect("assignment delay", tx.call("Link_IsAssignmentReady", msg, 0), ready)
    tx.call("Link_AssignPendingPeer", msg, 0)
    pack(struct.pack("<3HBB4BHH", 0, 0, 6, 3, 3, 0x10, 3, 2, 0, 1, 0), 1)
    for peer, rx in enumerate(children, 1):
        expect("assigned option", rx.words(rx.task + 0x4C, 2), (0, peer + 1))
        rx.store(rx.addr["sOverlaySession"] + 4, 2, 0, 3, 1)

    sequence = 2

    def send(target, tag, body):
        tx.cpu.mem_write(BUFFER, body)
        if target == 4:
            expect("duel broadcast", tx.call("LinkDuel_Broadcast", tag, BUFFER, len(body)), 1)
        else:
            expect("direct data", tx.call("Link_Send", target, tag, BUFFER, len(body)), 1)
        # The queue owns a copy. Both children see the same packed buffer.
        tx.cpu.mem_write(BUFFER, bytes(len(body)))
        return packed(target, tag, body)

    def packed(target, tag, body):
        nonlocal sequence
        if directed and target == 4 and tag == 4:
            target = 2
        options = (2, 3) if target == 4 else (target + 1,)
        expected = b""
        for option in options:
            expected += struct.pack("<3HBB4BH", tag, 0, 6 + len(body), 3, option, 2, option, target, 0, sequence)
            expected += body + bytes(-(6 + len(body)) % 4)
            sequence += 1
        return pack(expected, len(options))

    def read(rx, tag, expected, remaining, player=None):
        rx.cpu.mem_write(BUFFER, b"\xA5" * 36)
        if player is None:
            size = rx.call("LinkDuel_ReceiveAny", tag, BUFFER, 32)
        else:
            size = rx.call("LinkDuel_ReceiveFromPlayer", player, tag, BUFFER, 32)
        expect("payload length", size, len(expected))
        expect("only payload copied", rx.cpu.mem_read(BUFFER, 36), expected.ljust(36, b"\xA5"))
        expect("pending records", [rx.call("Link_CountQueuedRecords", i) for i in range(4)], [remaining, 0, 0, 0])

    # Same tag and length as the overlay 7 send. The body is a test pattern.
    payload = bytes(range(8))
    send(4, 4, payload)
    read(first, 4, b"" if directed else payload, 0)
    read(second, 5, b"", 1)
    read(second, 4, b"", 1, player=0)
    read(second, 4, payload, 0, player=1)
    read(second, 4, b"", 0)
    send(4, 5, b"all five")
    direct = send(1, 4, b"only one")
    read(first, 4, b"only one", 1)
    read(first, ERROR, b"all five", 0)
    read(second, 4, b"", 1)
    read(second, 5, b"all five", 0)
    # Reuse the valid option to isolate the reader's destination and self-sender checks.
    # These two headers are test inputs, not extra sends from the parent.
    for target, sender in ((2, 0), (1, 1)):
        altered = bytearray(direct)
        altered[10:12] = bytes((target, sender))
        deliver(bytes(altered))
        expect("held before filtering", first.call("Link_CountQueuedRecords", 0), 1)
        read(first, 4, b"", 0)

    # Each child uses its own two-player setup. A missing partner blocks
    # the parser without consuming the record.
    overlay = (root / "build/arm9_ov007.bin").read_bytes()
    parent = DuelMenu(tx, overlay)
    menus = [DuelMenu(rx, overlay) for rx in children]
    send(4, 4, struct.pack("<4H", 4, 0x1234, 0, 0))
    for peer, menu in enumerate(menus, 1):
        rx = menu.machine
        menu.reset()
        rx.store(msg + 4, 1, 0, 0, 0)
        pending = int(not directed or peer == 2)
        expect("missing partner", rx.call("DuelMenu_ReceiveMessages", menu.work, thumb=False), 0)
        expect("held record", rx.call("Link_CountQueuedRecords", 0), pending)
        rx.store(msg + 4 + 4 * peer, 1)
        menu.check_reply(0x1234, pending, strict)
        fields = [0] * 10
        if not strict:
            fields[3], fields[7] = 0x1234 * pending, pending
        expect("command 4 writes", rx.words(menu.state + 0x54, 10), tuple(fields))

    for value in (2, 0xFFFF):
        send(4, 4, struct.pack("<4H", 4, value, 0, 0))
        for peer, menu in enumerate(menus, 1):
            menu.check_reply(value, not directed or peer == 2, strict)

    # Capture the opaque fourth halfword at the broadcast boundary. It is
    # part of the transfer even though these senders never initialize it.
    tails = []

    def observe(cpu, pc, size, data):
        tails.append(bytes(cpu.mem_read(cpu.reg_read(ARGS[1]) + 6, 2)))

    pc = tx.addr["LinkDuel_Broadcast"]
    tx.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
    tx.store(tx.addr["gSaveProfile"] + 0xC4, 0xABCD7654)

    def transfer(command, value):
        expect("one broadcast", len(tails), 1)
        packed(4, 4, struct.pack("<3H", command, value, 0x7654) + tails.pop())

    # Each child is a separate two-player fixture. The wire value is
    # the low halfword from the parent's profile, even on a decline.
    displays = [TrophyDisplay(menu) for menu in menus]
    for marker, selection, old in ((0, 0, 123), (1, 0, 123), (2, 0, 123), (9, 0, 123),
                                   (9, 0, 0x7654), (9, 1, 123), (255, 1, 123)):
        parent.reply(selection)
        transfer(4, 1 - selection)
        for local, display in enumerate(displays):
            delivered = not directed or local == 1
            display.prepare(local, marker, old)
            display.menu.check_reply(1 - selection, delivered, strict)
            display.verify(0x7654, delivered and marker >= 2 and not (keep_on_decline and selection))

    # Only reply zero is a decline. A choice carrying zero, a noncanonical
    # reply and an unknown command all reach the original profile check.
    for command, answer, number in ((1, 0, 0), (4, 2, 65535), (77, 0, 10000)):
        send(4, 4, struct.pack("<4H", command, answer, number, 0))
        expect("synthetic fourth halfword", tails.pop(), bytes(2))
        for local, display in enumerate(displays):
            delivered = not directed or local == 1
            display.prepare(local, 9, 123)
            menu = display.menu
            if command == 4:
                menu.check_reply(answer, delivered, strict)
            else:
                menu.reset()
                expect("read data", menu.machine.call("DuelMenu_ReceiveMessages", menu.work, thumb=False), 1)
            display.verify(number, delivered)

    for slot in (2, 1, 0):
        tx.store(tx.addr["gDuelSetup"] + 0x464, slot)
        expect("choice", tx.call("DuelMenu_SendChoice", parent.work, 0, slot, thumb=False), 1)
        if slot == 2:
            expect("excluded slot", tx.call("LinkSendQueue_HasPending", queue), 0)
            continue
        transfer(1 + slot, 0)
        for peer, menu in enumerate(menus, 1):
            menu.reset()
            rx = menu.machine
            expect("read choice", rx.call("DuelMenu_ReceiveMessages", menu.work, thumb=False), 1)
            received = int(not directed or peer == 2)
            expect("inverted choice", rx.words(menu.state + 0x58, 1), (received,))
            expect("confirmation", rx.words(menu.state + 0x68, 1), (slot * received,))
    expect("ready", tx.call("DuelMenu_SendReady", parent.work, thumb=False), 1)
    transfer(3, 0)
    for peer, menu in enumerate(menus, 1):
        rx = menu.machine
        expect("read ready", rx.call("DuelMenu_ReceiveMessages", menu.work, thumb=False), 1)
        expect("ready flag", rx.words(menu.state + 0x6C, 1), (int(not directed or peer == 2),))

    # Synthetic roster only. Session slot 1 maps to peer 0, the parent.
    # This branch counts ready records but does not apply two-player replies.
    first.store(msg + 4, 1, 1, 1, 1)
    first.store(first.addr["gDuelSetup"] + 0xBC, 1)
    first.store(first.addr["gDuelSetup"] + 0x464, 0)
    menu = menus[0]
    menu.reset()
    displays[0].prepare(0, 9, 123)
    first.store(menu.state + 0x164, 0)
    for count, command in enumerate((4, 3, 3, 3)):
        send(1, 4, struct.pack("<4H", command, 1, 0, 0))
        expect("roster parser", first.call("DuelMenu_ReceiveMessages", menu.work, thumb=False), 1)
        expect("roster drained", first.call("Link_CountQueuedRecords", 0), 0)
        expect("no reply flag", first.words(menu.state + 0x70, 1), (0,))
        expect("ready count", first.words(menu.state + 0x164, 1), (count,))
        expect("ready threshold", first.words(menu.state + 0x6C, 1), (int(count == 3),))
    displays[0].verify(0, False)
    for machine in (tx, *children):
        machine.retire_task()


def first_delivery(root, target, direct_only):
    tx, rx = Sender(root), Receiver(root)
    tx.register()
    rx.register()
    tx.begin_parent()
    rx.begin_child()
    msg = rx.addr["data_020b69b0"]
    for peer in range(4):
        for dest in range(6):
            rx.cpu.mem_write(BUFFER, bytes([0x10, 2, dest, 0, 0, 0]))
            expect("shared destination filter", rx.call("Link_IsMessageForPeer", BUFFER, peer),
                   int(dest in (peer, 4)))
    rx.receive(tx.send(0, target))
    expect("record consumed", rx.call("func_02011d7c"), 16)
    accepted = target == 1 or (target == 4 and not direct_only)
    expect(f"target {target} at peer 1", rx.cpu.mem_read(msg + 0x25, 3), b"\2\0\1" if accepted else bytes(3))
    expect("send pause and option", rx.words(rx.task + 0x4C, 2), (0, 2) if accepted else (1, 0))
    tx.retire_task()
    rx.retire_task()


def pair(root, target, direct_only):
    tx, rx = Sender(root), Receiver(root)
    tx.register()
    rx.register()
    tx.begin_parent()
    rx.begin_child()
    trace = rx.trace()
    msg = rx.addr["data_020b69b0"]
    queue = rx.call("LinkReceiveQueue_Get")
    rx.receive(tx.send(0, 1))
    expect("ring", rx.words(queue, 2), (0, 20))
    expect("one packet", rx.call("func_02011d7c"), 16)
    expect("new cursor", rx.words(queue, 2), (20, 20))
    expect("assignment", rx.cpu.mem_read(msg + 0x25, 3), b"\2\0\1")
    expect("task flags", rx.words(rx.task + 0x4C, 2), (0, 2))
    expect("no early call", trace, [])
    rx.receive(tx.send(1, 1))
    rx.receive(tx.send(2, target))
    saved = rx.wait("func_02011d7c")
    rx.check_events(("request", 13, 1, 1))
    expect("both packets pending", rx.words(queue, 2), (20, 60))
    rx.step(13, 1 | 1 << 16, state=2)
    rx.check_events(("request", 1, 0))
    rx.step(1, 0, state=2)
    rx.check_events()
    expect("still pending", rx.words(queue, 2), (20, 60))
    rx.resume(saved, 32)
    expect("drained", rx.words(queue, 2), (60, 60))
    expect("AID cleared", rx.call("Link_GetLocalPeer"), 0)
    expected = [("cmp", 0, 0), ("status", msg, 0), ("return", msg, 0)]
    if target == 4 and not direct_only:
        expected += [("cmp", msg, 0), ("status", msg, 0xFFFFFFFF), ("return", msg, 0xFFFFFFFF)]
    expect("disconnect results", trace, expected)
    rx.check_events()
    tx.retire_task()
    rx.retire_task()


def full_ring(root, guard):
    """Replay the first delivery at the exact end of a deliberately congested ring."""
    tx, rx = Sender(root), Receiver(root)
    tx.register()
    rx.register()
    tx.begin_parent()
    rx.begin_child()
    queue = rx.call("LinkReceiveQueue_Get")
    data, = rx.words(queue + 12, 1)
    msg = rx.addr["data_020b69b0"]
    original = bytes(rx.cpu.mem_read(msg + 0x25, 3))
    expect("unassigned", original != b"\2\0\1", True)
    payload = tx.send(0, 1)
    rx.receive(payload)
    # Delay the reader and supply synthetic traffic through the same port.
    for size in [128] * 30 + [92]:
        rx.receive(bytes(size))
    expect("20 bytes left", rx.words(queue, 2), (0, 4076))
    before = bytes(rx.cpu.mem_read(data, 4096))
    expect("first assignment", before[4:20], payload)
    expect("first record length", before[2:4], b"\x10\0")
    returns = []

    def observe(cpu, pc, size, data):
        returns.append(cpu.reg_read(ARGS[0]))

    site = rx.addr["Link_ReceiveAdHocPacket"] + 0x16
    rx.cpu.hook_add(UC_HOOK_CODE, observe, begin=site, end=site)
    rx.receive(payload)
    expect("last push", returns, [ERROR if guard else 0])
    expect("write position", rx.words(queue, 2), (0, 4076 if guard else 0))
    expected = before if guard else before[:4076] + before[:20]
    expect("ring contents", rx.cpu.mem_read(data, 4096) == expected, True)
    # Start at the task's call to the reader. Stop before any synthetic
    # filler reaches the parser, or on return if the ring looks empty.
    caller = rx.addr["func_020127d8"]
    reader = rx.addr["func_02011d7c"]
    stops = []

    def stop(cpu, pc, size, data):
        stops.append(pc)
        cpu.emu_stop()

    for pc in (caller + 10, reader + 0x3E):
        rx.cpu.hook_add(UC_HOOK_CODE, stop, begin=pc, end=pc)
    rx.cpu.reg_write(UC_ARM_REG_SP, STACK)
    rx.cpu.reg_write(ARGS[0], msg)
    rx.cpu.emu_start(caller | 1, RETURN, count=200000)
    expect("reader stop", stops, [reader + 0x3E if guard else caller + 10])
    expect("head consumed", rx.words(queue, 2), (20, 4076) if guard else (0, 0))
    expect("assignment under pressure", rx.cpu.mem_read(msg + 0x25, 3), b"\2\0\1" if guard else original)
    if guard:
        expect("assigned task", rx.words(rx.task + 0x4C, 2), (0, 2))
    else:
        expect("no bytes read", rx.cpu.reg_read(ARGS[0]), 0)
    tx.retire_task()
    rx.retire_task()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--guard", action="store_true", help="expect rejection at exact capacity with read at zero")
    parser.add_argument("--direct-only", action="store_true", help="expect only addressed type 0x10 assignments")
    parser.add_argument("--tag4-peer2", action="store_true", help="expect parent tag 4 broadcasts only at peer 2")
    parser.add_argument("--strict-reply", action="store_true", help="ignore duel replies other than 0 and 1")
    parser.add_argument("--duel-menu", action="store_true", help="run only duel message delivery and menu checks")
    parser.add_argument("--prompts-only", action="store_true", help="run only duel and rematch prompt selection")
    parser.add_argument("--no-mode2-rematch", action="store_true", help="expect link mode 2 to skip rematches")
    parser.add_argument("--keep-on-decline", action="store_true", help="keep the previous trophy value on reply zero")
    args = parser.parse_args()
    if args.prompts_only and (args.duel_menu or args.guard or args.direct_only or args.tag4_peer2 or
                              args.strict_reply or args.keep_on_decline):
        parser.error("--prompts-only skips the queue and reply checks")
    if args.duel_menu and (args.guard or args.direct_only):
        parser.error("--duel-menu skips the capacity and assignment checks")
    for root in args.links:
        check_prompts(root, args.no_mode2_rematch)
        if args.prompts_only:
            print(f"{root} OK: duel prompt, mode 2 rematch {'skipped' if args.no_mode2_rematch else 'offered'}")
            continue
        if args.duel_menu:
            data_delivery(root, args.tag4_peer2, args.strict_reply, args.keep_on_decline)
            print(f"{root} OK: duel menu, {'peer 2' if args.tag4_peer2 else 'both children'}, "
                  f"{'strict' if args.strict_reply else 'original'} replies, "
                  f"trophy {'kept on decline' if args.keep_on_decline else 'sync'}")
            continue
        check_send(root)
        check_serial(root)
        check_receive(root, args.guard)
        for target in (1, 4):
            pair(root, target, args.direct_only)
        for target in (2, 3, 4):
            first_delivery(root, target, args.direct_only)
        full_ring(root, args.guard)
        data_delivery(root, args.tag4_peer2, args.strict_reply, args.keep_on_decline)
        result = "preserved" if args.guard else "hidden"
        print(f"{root} OK: send fragments, serial reassembly, receive wrap, two control targets, "
              f"assignment {result} at exact capacity, "
              f"targets 1..4 ({'direct only' if args.direct_only else 'broadcast accepted'}), "
              f"duel tag 4 to {'peer 2' if args.tag4_peer2 else 'both children'}, "
              f"menu replies {'strict' if args.strict_reply else 'original'}")


if __name__ == "__main__":
    main()
