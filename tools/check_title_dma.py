"""Model DMA1 completion for the linked title loaders and check register ordering."""

from collections import deque

from check_shift import check
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_CPSR, UC_ARM_REG_PC

SOURCE = 0x040000BC
DEST = 0x040000C0
CONTROL = 0x040000C4
FILL = 0x040000E4
BUSY = 1 << 31
WORD = 1 << 26
FIXED = 1 << 24
ITCM = 0x01FF8000


class TitleDma:
    """Let the linked MI code program DMA1. Only the hardware transfer is simulated."""

    def __init__(self, replay, root):
        self.replay = replay
        self.cpu = replay.cpu
        self.cpu.mem_map(ITCM, 0x8000)
        self.cpu.mem_write(ITCM, (root / "build/itcm.bin").read_bytes())
        replay.store(replay.addr["gGxDmaChannel"], 1)
        self.wait = replay.addr["MI_WaitDma"] + 0x12
        self.copy = replay.addr["func_02088ef0"]
        self.fill = replay.addr["func_02088e9c"]
        self.steps = deque()
        self.closing = False
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.write, begin=0x040000B0, end=0x040000EF)
        self.cpu.hook_add(UC_HOOK_MEM_READ, self.poll, begin=CONTROL, end=CONTROL + 3)

    def idle(self):
        if self.steps or self.closing:
            raise SystemExit(f"unfinished title DMA, next step {self.steps and self.steps[0]}")
        check("title DMA idle", self.replay.word(CONTROL) & BUSY, 0)

    def expect(self, src, dst, size, *, palette=False, reset=False):
        if not reset:
            self.idle()
        if size <= 0 or size % 4:
            raise SystemExit(f"invalid title DMA length {size}")
        flags = BUSY | WORD | (size // 4)
        if palette:
            before = after = self.wait
            # Keep the channel occupied for one poll before accepting the new command.
            self.replay.store(CONTROL, BUSY)
            self.steps.append(("busy", before))
        elif reset:
            before, after = self.fill + 0x18, self.fill + 0x46
            flags |= FIXED
        else:
            before, after = self.copy + 0x24, self.copy + 0x5A
        self.steps.append(("idle", before))
        if reset:
            self.steps.append(("write", FILL, 192))
        self.steps.extend((
            ("write", SOURCE, src), ("write", DEST, dst), ("write", CONTROL, flags),
            ("pending", after), ("complete", after),
        ))

    def oam(self, buffer, dest):
        self.expect(buffer, dest, 1024)
        self.expect(FILL, buffer, 1024, reset=True)

    def close_palette(self):
        if list(self.steps) != [("pending", self.wait), ("complete", self.wait)]:
            raise SystemExit("palette DMA must still be pending at GXS_EndLoadOBJExtPltt")
        self.closing = True

    def write(self, cpu, access, address, size, value, data):
        check("title DMA register width", size, 4)
        check("title DMA programming IRQ mask", cpu.reg_read(UC_ARM_REG_CPSR) & 0x80, 0x80)
        expected = self.steps.popleft() if self.steps else None
        if expected != ("write", address, value):
            raise SystemExit(f"title DMA write {address:#x} = {value:#x}, expected {expected}")

    def poll(self, cpu, access, address, size, value, data):
        check("title DMA control address", address, CONTROL)
        check("title DMA poll width", size, 4)
        pc = cpu.reg_read(UC_ARM_REG_PC)
        if not self.steps or self.steps[0][0] == "write":
            raise SystemExit(f"unexpected title DMA poll at {pc:#x}")
        step, site = self.steps.popleft()
        check("title DMA wait loop", pc, site)
        if pc == self.wait:
            self.replay.palettes.check_bank(True)
            check("palette DMA IRQ mask", cpu.reg_read(UC_ARM_REG_CPSR) & 0x80, 0x80)
            if self.closing != (step in ("pending", "complete")):
                raise SystemExit("palette DMA polled outside the expected load or end call")
        control = self.replay.word(CONTROL)
        if step in ("busy", "pending"):
            check("title DMA busy", control & BUSY, BUSY)
            return
        if step == "complete":
            # Use only the latched registers for the transfer. The independent
            # NCGR, NCLR and OAM checks compare the resulting memory images.
            src, dst = self.replay.word(SOURCE), self.replay.word(DEST)
            words = control & 0x1FFFFF
            if control & FIXED:
                payload = bytes(cpu.mem_read(src, 4)) * words
            else:
                payload = bytes(cpu.mem_read(src, words * 4))
            cpu.mem_write(dst, payload)
            self.closing = False
        # The second poll observes the cleared enable bit.
        self.replay.store(CONTROL, control & ~BUSY)
