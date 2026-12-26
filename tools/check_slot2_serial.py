"""Exercise Slot-2 serial I/O and KT_NET_SIO on linked BYYP ARM9 images.

Run with Unicorn 2.1.4 after building the requested links:
    python tools/check_slot2_serial.py build/eur build/eur/shift
"""

import argparse
import struct
from binascii import crc_hqx
from collections import deque
from pathlib import Path

from check_display_cells import ARGS, BUFFER, DEST, SOURCE, Machine, expect
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC

PORT = 0x0A000000
EXMEMCNT = 0x04000204
MODULE = 0x02FFFC30
IDS = 0x02FFFFB0
LOCK = 0x02FFFFE8
TIMING = 0x2483
CONFIGURE = [(3, 0x83), (0, 1), (1, 0), (3, 3), (2, 0xC7), (4, 0x22), (1, 7)]
CONTEXT = 0x3D0
ERROR = 0xFFFFFFFF
CALLBACKS = ("func_02011610", "func_0201161c", "func_02011624", "func_02011738")


class Terminated(Exception):
    """Stop at the entry to OS_Terminate."""


class Serial(Machine):
    def __init__(self, root):
        super().__init__(root, duel=False, hooks=["Heap_Alloc", "Heap_Free", *CALLBACKS[2:], "OS_Terminate"])
        cpu = self.cpu
        cpu.mem_map(0x027E0000, 0x4000)
        cpu.mem_map(0x02FFF000, 0x1000)
        cpu.mem_map(0x08000000, 0x20000)
        cpu.mem_map(PORT, 0x1000)
        self.serial = self.addr["sSlot2Serial"]
        self.context = self.addr["sKtNetSio"]
        self.vector = self.addr["data_027e00c4"] + 13 * 4
        self.mode = self.addr["data_020b4bf0"]
        self.alloc = BUFFER
        self.input = deque()
        self.causes = deque()
        self.writes = []
        self.reads = []
        self.put(EXMEMCNT, TIMING, 2)
        self.put(0x04000208, 1, 2)
        self.put(0x04000210, 0x40001)
        self.put(self.vector, 0x55555555)
        # One ID reserved by the cartridge probe, one free for the serial driver.
        self.put(self.addr["data_02140b8c"] + 6, 0x40, 2)
        self.put(IDS, 0x40000000)
        self.put(0x04000100, 13, 2)
        self.put(self.addr["data_020b4d40"], DEST)
        # Use the caller's allocator, release, message and event pointers.
        self.callbacks = struct.unpack("<4I", cpu.mem_read(self.addr["func_020119d0"] + 0xD4, 16))
        expect("callback pool", self.callbacks, tuple(self.addr[s] | 1 for s in CALLBACKS))
        expect("initial serial data", self.state(), (0, 0, 0, 0xFFFD, 0))
        expect("initial context", self.get(self.context), 0)
        cpu.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, self.port, begin=PORT, end=PORT + 7)

    def put(self, address, value, size=4):
        self.cpu.mem_write(address, value.to_bytes(size, "little"))

    def get(self, address, size=4):
        return int.from_bytes(self.cpu.mem_read(address, size), "little")

    def state(self):
        return struct.unpack("<IIIHH", self.cpu.mem_read(self.serial, 16))

    def arm(self, name, *args):
        return self.call(name, *args, thumb=False)

    def hook(self, cpu, pc, size, name):
        a, b, c = (cpu.reg_read(reg) for reg in ARGS[:3])
        if name == "Heap_Alloc":
            self.events.append(("alloc", a, b, c))
            cpu.reg_write(ARGS[0], self.alloc)
        elif name == "Heap_Free":
            self.events.append(("free", a))
        elif name == CALLBACKS[2]:
            self.events.append(("receive", a, bytes(cpu.mem_read(a, b))))
        elif name == CALLBACKS[3]:
            self.events.append(("event", a))
        else:
            raise Terminated(name)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def port(self, cpu, access, addr, size, value, user):
        expect("port access", (size, self.get(EXMEMCNT, 2), self.get(LOCK), self.get(LOCK + 4, 2)),
               (1, TIMING & ~0x83 | 2, 0x41, 0x41))
        offset = addr - PORT
        # The interrupt ID, line status and data ports are synthetic inputs.
        if access == UC_MEM_READ:
            self.reads.append(offset)
            if offset == 2:
                value = self.causes.popleft()
            elif offset == 5:
                value = 0x60 | bool(self.input)
            elif offset == 0:
                value = self.input.popleft()
            else:
                raise SystemExit(f"unexpected serial read at {addr:#x}")
            self.put(addr, value, 1)
        else:
            self.writes.append((offset, value))

    def check_bus(self):
        expect("timing and lock restored", (self.get(EXMEMCNT, 2), self.get(LOCK, 6)), (TIMING, 0))
        expect("master enable", self.get(0x04000208, 2), 1)

    def identify(self, module=0x1801, extra=0, flags=0, *, header=True, mismatch=False):
        self.cpu.mem_write(MODULE, struct.pack("<HI", module, extra | flags << 24))
        self.put(0x080000B2, 0x96 if header else 0, 1)
        self.put(0x080000BE if header else 0x0801FFFE, module ^ mismatch, 2)

    def open(self):
        expect("init", self.arm("KtNetSio_Init", *self.callbacks), 0)
        expect("heap", self.events, [("alloc", CONTEXT, 0xFFFFFFE0, 3)])
        self.events.clear()
        expect("configuration", self.writes, CONFIGURE)
        self.writes.clear()
        expect("driver", self.state(), (self.addr["KtNetSio_OnSerialIrq"], 0, 3, 0x41, 1))
        expect("lock ID", self.get(IDS), 0)
        expect("IRQ", (self.get(self.vector), self.get(0x04000210)),
               (self.addr["Slot2Serial_HandleIrq"], 0x42001))
        expect("context and mode", (self.arm("KtNetSio_GetContext"), self.get(self.mode)), (BUFFER, 3))
        expect("timeout", self.get(BUFFER + 0x3BC, 8), 5000)
        expect("active link", self.call("func_02011b38"), 1)
        self.check_bus()

    def irq(self, *causes, data=b""):
        self.causes.extend((*causes, 0xC1))
        self.input.extend(data)
        self.writes.clear()
        self.reads.clear()
        self.call_entry(self.get(self.vector))
        self.check_bus()
        expect("pending input", (len(self.causes), len(self.input)), (0, 0))

    def transmit(self, packet, *, deferred=False):
        self.irq(0xC2)
        expect("transmit interrupt reads", self.reads, [2, 2])
        # Once the queue drains, only the frame update clears the pending
        # flags and asks the IRQ callback to build the next packet.
        if deferred:
            expect("wait for update", (self.writes, self.get(BUFFER + 0x39C)), ([], 1))
            self.arm("KtNetSio_Update")
            expect("resumed", self.get(BUFFER + 0x39C), 0)
            self.check_bus()
        expect("outgoing packet", self.writes, [(0, x) for x in packet])
        expect("FIFO full", self.state()[1], 16)
        return bytes(x for _, x in self.writes)

    def send(self, other, packet, *, drop=False, deferred=False):
        emitted = self.transmit(packet, deferred=deferred)
        if not drop:
            other.irq(0xC4, data=emitted)
            expect("receive register reads", other.reads, [2] + [5, 0] * 16 + [5, 2])
            expect("receive enabled", other.writes, [(1, 7)])

    def close(self):
        self.writes.clear()
        expect("close", self.arm("KtNetSio_TryClose"), 1)
        expect("reconfigure on release", self.writes, CONFIGURE)
        expect("release", self.events, [("free", BUFFER)])
        expect("context and mode cleared", (self.get(self.context), self.get(self.mode)), (0, 0))
        expect("ID released", self.get(IDS), 0x40000000)
        # Releasing the ID does not reset the serial flag or uninstall the IRQ.
        expect("driver retained", (self.arm("Slot2Serial_IsInitialized"), self.get(self.vector)),
               (1, self.addr["Slot2Serial_HandleIrq"]))
        self.check_bus()


def probe(peer):
    # Module word, extra IDs, flags, header marker, mismatched mirror, accepted.
    cases = (
        (0, 0x18, 0, True, False, False),
        (0xFFFF, 0x18, 0, True, False, False),
        (0x1801, 0, 1, True, False, False),
        (0x1801, 0, 2, True, False, False),
        (0x1801, 0, 0, True, True, False),
        (0x1801, 0, 0, False, True, False),
        (0x1701, 0, 0, True, False, False),
        (0x9701, 0x181818, 0, True, False, False),
        (0x9801, 0, 0, True, False, True),
        (0x1801, 0, 0, False, False, True),
        (0x1701, 0x18, 0, True, False, True),
        (0x1701, 0x1800, 0, True, False, True),
        (0x1701, 0x180000, 0, True, False, True),
    )
    for module, extra, flags, header, mismatch, accepted in cases:
        m = peer()
        m.identify(module, extra, flags, header=header, mismatch=mismatch)
        if accepted:
            m.open()
            expect("duplicate init", m.arm("KtNetSio_Init", *m.callbacks), ERROR)
            expect("no new allocation", m.events, [])
            m.close()
        else:
            expect("probe failed", m.arm("KtNetSio_Init", *m.callbacks), ERROR)
            expect("allocation released", m.events, [("alloc", CONTEXT, 0xFFFFFFE0, 3), ("free", BUFFER)])
            expect("no driver", (m.state(), m.get(m.context), m.writes), ((0, 0, 0, 0xFFFD, 0), 0, []))
            expect("no IRQ or ID", (m.get(m.vector), m.get(0x04000210), m.get(IDS)),
                   (0x55555555, 0x40001, 0x40000000))
        expect("presence flags", m.get(MODULE + 5, 1), flags | (2 if mismatch else 0))
        expect("game probe", m.call("func_02011b84"), int(accepted))
        m.check_bus()
    m = peer()
    m.identify()
    m.alloc = 0
    expect("allocation failure", m.arm("KtNetSio_Init", *m.callbacks), ERROR)
    expect("no release", (m.events, m.writes, m.get(m.context)), ([("alloc", CONTEXT, 0xFFFFFFE0, 3)], [], 0))
    return len(cases)


def fifo(peer):
    m = peer()
    m.identify()
    for op in ("Configure", "SetReceiveInterrupt", "Write", "Read", "ReleaseLockID"):
        try:
            m.arm("Slot2Serial_" + op, SOURCE, 1)
        except Terminated:
            continue
        raise SystemExit(f"{op} succeeded before initialization")
    expect("no early I/O", (m.reads, m.writes), ([], []))
    expect("initially unavailable", m.arm("KtNetSio_IsSendable"), 0)
    m.open()
    expect("lock", m.arm("OS_LockCartridge", 0x41), 0)
    expect("wrong owner", m.arm("OS_UnlockCartridge", 0x40), 0xFFFFFFFE)
    expect("retained lock", (m.get(LOCK), m.get(LOCK + 4, 2)), (0x41, 0x41))
    expect("unlock", m.arm("OS_UnlockCartridge", 0x41), 0)
    m.check_bus()
    data = bytes(range(33))
    m.cpu.mem_write(SOURCE, data)
    for count, size, written in ((0, 0, 0), (0, 15, 15), (15, 18, 1), (16, 1, 0)):
        expect("partial write", m.arm("Slot2Serial_Write", SOURCE + count, size), written)
        expect("running count", m.state()[1], count + written)
        m.check_bus()
    expect("FIFO limit", m.writes, [(0, x) for x in data[:16]])
    # The game's own link check sets error 1 and suppresses further callbacks.
    m.put(DEST + 4, 1)
    expect("disabled link", m.call("func_02011b38"), 0)
    expect("latched error", m.arm("KtNetSio_GetError"), 1)
    m.irq(0xC2)
    expect("empty without refill", (m.state()[1], m.writes), (0, []))
    m.input.extend(data)
    for size, chunk in ((0, b""), (32, data[:32]), (32, data[32:]), (1, b"")):
        m.writes.clear()
        m.reads.clear()
        m.cpu.mem_write(DEST, b"\xA5" * 36)
        expect("read length", m.arm("Slot2Serial_Read", DEST, size), len(chunk))
        expect("read buffer", m.cpu.mem_read(DEST, 36), chunk.ljust(36, b"\xA5"))
        expect("status polling", m.reads, [5, 0] * len(chunk) + [5] * (len(chunk) < size))
        expect("enable before read", m.writes, [(1, 7)])
        m.check_bus()
    m.close()


def packet(kind, index, payload):
    header = len(payload) << 12 | kind << 10 | index
    body = struct.pack("<H12s", header, payload)
    return body + struct.pack("<H", crc_hqx(body, 0xFFFF) ^ 0xFFFF)


def control(index, command):
    return packet(2, index, struct.pack("<I", command))


def ack(index, bits):
    return packet(1, index, struct.pack("<HHQ", 0, bits.bit_length() - 1, bits))


def exchange(peer, size, lost):
    a, b = peer(), peer()
    data = bytes((i * 13 + 7) & 255 for i in range(size))
    parts = [packet(0, i // 12, data[i:i + 12]) for i in range(0, size, 12)]
    for m in (a, b):
        m.identify()
        m.open()
        expect("before ready", m.arm("KtNetSio_RequestSend", SOURCE, size), ERROR)
    a.send(b, control(0, 3))
    b.send(a, control(0, 3))
    expect("ready", a.arm("KtNetSio_IsSendable"), 1)
    a.cpu.mem_write(SOURCE, data)
    expect("null", a.arm("KtNetSio_RequestSend", 0, size), ERROR)
    expect("over limit", a.arm("KtNetSio_RequestSend", SOURCE, 769), ERROR)
    expect("start", a.arm("KtNetSio_RequestSend", SOURCE, size), 0)
    expect("busy", a.arm("KtNetSio_RequestSend", SOURCE, size), ERROR)
    for i, part in enumerate(parts):
        a.send(b, part, drop=i in lost)
    mask = (1 << len(parts)) - 1
    a.send(b, control(1, 1))
    received = mask ^ sum(1 << i for i in lost)
    b.send(a, ack(0, received), deferred=True)
    # A retry copies only the two flag words. The sender's range still
    # covers the last fragment even if it is missing from the peer's ACK.
    sent_range = struct.pack("<HHQ", 0, len(parts) - 1, received)
    peer_range = struct.pack("<HHQ", 0, received.bit_length() - 1, received)
    expect("three ACK records", a.cpu.mem_read(BUFFER + 0x368, 36), sent_range + peer_range + bytes(12))
    expect("no early delivery", b.events, [])
    seq = 2
    if lost:
        expect("retry", a.get(BUFFER + 0x3B0), 1)
        for i in lost:
            a.send(b, parts[i])
        a.send(b, control(seq, 3), deferred=True)
        a.send(b, control(seq + 1, 1))
        b.send(a, ack(1, mask), deferred=True)
        seq += 2
    expect("acknowledged", a.get(BUFFER + 4), 3)
    a.send(b, control(seq, 3), deferred=True)
    expect("still waiting", b.events, [])
    a.send(b, control(seq + 1, 2))
    expect("exact delivery", b.events, [("receive", BUFFER + 0x68, data)])
    expect("receive flags reset", b.get(BUFFER + 0x380, 12), 0)
    b.send(a, control(1, 3), deferred=True)
    expect("ready again", a.arm("KtNetSio_IsSendable"), 1)
    expect("wait for close", a.arm("KtNetSio_TryClose"), 0)
    a.send(b, control(seq + 2, 0), deferred=True)
    expect("peer close", b.events[1:], [("event", 0)])
    b.send(a, control(2, 0))
    for m in (a, b):
        expect("terminal phases", (m.get(BUFFER + 4), m.get(BUFFER + 8)), (5, 3))
        m.events.clear()
        m.close()


def bad_packets(peer):
    m = peer()
    m.identify()
    m.open()
    ready = control(0, 3)
    bad = ready[:-1] + bytes([ready[-1] ^ 1])
    # A timeout interrupt disables reception until Read enables it again.
    m.irq(0xCC, data=bad)
    expect("receive timeout", m.writes, [(1, 6), (1, 7)])
    expect("invalid packet", (m.get(BUFFER + 0x3C4), m.arm("KtNetSio_IsSendable")), (1, 0))
    m.irq(0xC4, data=ready)
    expect("recovery", (m.get(BUFFER + 0x3C4), m.arm("KtNetSio_IsSendable")), (0, 1))
    for i in range(1, 17):
        m.irq(0xC4, data=bad)
        expect("invalid packet limit", (m.get(BUFFER + 0x3C4), m.arm("KtNetSio_GetError")),
               (min(i, 15), 3 if i == 16 else 0))
    m.irq(0xC4, 0xC2)
    expect("ignore after error", (m.reads, m.writes, m.events), ([2, 2, 2], [], []))
    m.close()


def retry_limit(peer):
    m = peer()
    m.identify()
    m.open()
    data = bytes(range(13))
    m.cpu.mem_write(SOURCE, data)
    m.transmit(control(0, 3))
    m.irq(0xC4, data=control(0, 3))
    expect("start retry test", m.arm("KtNetSio_RequestSend", SOURCE, len(data)), 0)
    # A peer may repeat Ready while the send is in progress. This path
    # accepts it without clearing the request or resetting the send state.
    m.irq(0xC4, data=control(1, 3))
    expect("ready during send", (m.get(BUFFER + 4), m.get(BUFFER + 0x3C4), m.arm("KtNetSio_IsSendable")),
           (1, 0, 0))
    m.transmit(packet(0, 0, data[:12]))
    for i in range(8):
        m.transmit(packet(0, 1, data[12:]))
        if i:
            m.transmit(control(2 * i, 3), deferred=True)
        m.transmit(control(2 * i + 1, 1))
        m.irq(0xC4, data=ack(i, 1))
        expect("missing second fragment", (m.get(BUFFER + 0x3B0), m.arm("KtNetSio_GetError")),
               (min(i + 1, 7), 4 if i == 7 else 0))
    m.close()


def timeout(peer):
    m = peer()
    m.identify()
    m.open()
    m.irq(0xC4, data=control(0, 3))
    expect("receive tick", m.get(BUFFER + 0x3B4, 8), 13)
    # Update compares floor(elapsed * 64 / 33514) with the default 5000.
    for elapsed, error in ((2618281, 0), (2618282, 2)):
        now = 13 + elapsed
        m.put(0x04000100, now & 0xFFFF, 2)
        m.put(m.addr["data_0212eb08"] + 8, now >> 16)
        m.arm("KtNetSio_Update")
        expect("timeout boundary", (m.arm("KtNetSio_GetError"), m.get(BUFFER + 0x3C8)),
               (error, int(error == 0)))
    m.close()


def check_link(root):
    visited = set()

    def record(cpu, pc, size, name):
        visited.add(name)

    def peer():
        m = Serial(root)
        for name, pc in m.addr.items():
            if name.startswith(("Slot2Serial_", "KtNetSio_")):
                m.cpu.hook_add(UC_HOOK_CODE, record, name, begin=pc, end=pc)
        return m

    cases = probe(peer)
    fifo(peer)
    exchange(peer, 31, ())
    exchange(peer, 768, (31, 32, 63))
    bad_packets(peer)
    retry_limit(peer)
    timeout(peer)
    for prefix, total in (("Slot2Serial_", 10), ("KtNetSio_", 29)):
        expect(prefix + " entries executed", sum(s.startswith(prefix) for s in visited), total)
    print(f"{root} OK: 39 ARM entries, {cases} module probes, FIFO limits, 31 and 768 bytes delivered, "
          "3 retransmissions, CRC, retry and timeout limits")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    for root in parser.parse_args().links:
        check_link(root)


if __name__ == "__main__":
    main()
