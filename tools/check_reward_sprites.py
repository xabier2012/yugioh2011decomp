"""Check both reward sprite slots during check_rpg_paths.py --trace-story bad09 or car02."""

import struct

import rpg_refs
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

TILES = "NNS_G2dLoadImage1DMapping"
PALETTE = "func_02040068"
SUB_OAM = 0x07000400
EMPTY = struct.pack("<H", 192) * 512
RESET = struct.pack("<I", 192) * 256
RESUME = "func_ov031_02162bcc"

# Calls to the load and sequence wrappers and the pointer to data/card_bu01.
CALLS = {
    "dae05": (0x7BDC, 0x7BF4, 0x2C2C),
    "bad09": (0x34F4, 0x350C, 0x2204),
    "car02": (0x3846, 0x3860, 0x2316),
}


class RewardSprites:
    def __init__(self, branch, stem, slot):
        self.branch = branch
        self.story = branch.story
        self.slot = slot
        self.stem = stem
        self.load_call, self.select_call, self.path = CALLS[stem]
        self.edge = 272 if slot else -272
        self.manager = self.story.addr["data_ov031_021b8400"]
        self.buffer = self.story.addr["data_02129820"] + 0x640
        self.image = None
        self.x = self.edge

    def field(self, address, stride=4):
        return self.story.addr[f"data_ov031_{address:08x}"] + self.slot * stride

    def load(self):
        """Keep the live NCER, NANR and animator through the caption."""
        story, cpu = self.story, self.story.cpu
        self.branch.expect(self.load_call, 0x550, self.path, self.slot)
        if cpu.mem_read(self.branch.base + self.path, 15) != b"data/card_bu01\0":
            raise SystemExit("unexpected card sprite path")
        sp = cpu.reg_read(UC_ARM_REG_SP)
        reads, allocations, frees = len(story.reads), len(story.allocations), len(story.releases)
        expected_reads = []
        expected_allocations = []
        for path in rpg_refs.sprite_requests("data/card_bu01"):
            blob = story.archives.members["RPG2D"][path.split("/")[-1].lower()]
            for op in ("File_GetStoredSize", "File_Load"):
                story.requests.append((op, path, blob, sp - 0x26C))
            expected_reads.extend(((0, 4), (0, len(blob))))
            expected_allocations.extend(((int.from_bytes(blob[1:4], "little"), 4), (len(blob), 4)))
        expected_allocations.insert(4, (0x58, 16))
        transfers = []

        def observe(uc, pc, size, name):
            offset, engine = ((UC_ARM_REG_R1, UC_ARM_REG_R2) if name == TILES
                              else (UC_ARM_REG_R2, UC_ARM_REG_R3))
            transfers.append((name, uc.reg_read(UC_ARM_REG_R0) - 0x18, uc.reg_read(offset), uc.reg_read(engine)))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        waits = story.maps.vblanks
        hooks = []
        try:
            for name in (TILES, PALETTE):
                pc = story.addr[name]
                hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc))
            self.branch.finish(limit=2000000)
        finally:
            for hook in hooks:
                cpu.hook_del(hook)
        if story.pending_lookup or story.requests or story.reads[reads:] != expected_reads:
            raise SystemExit("incomplete reward sprite loads")
        if story.allocations[allocations:] != expected_allocations:
            raise SystemExit("unexpected reward sprite allocations")
        released = story.releases[frees:]
        if len(released) != 6 or transfers != [
            (TILES, released[3], 0xE000 * self.slot, 2), (PALETTE, released[5], 0x200 * self.slot, 2),
        ]:
            raise SystemExit(f"unexpected reward sprite transfers {transfers} or releases {released}")
        check("sprite VBlank waits", story.maps.vblanks, waits + 2)
        self.cells = story.word(self.field(0x021C9970))
        self.anim = story.word(self.field(0x021C9980))
        self.controller = story.word(self.field(0x021C989C))
        check("cell bank", story.word(self.field(0x021C9884)), self.cells + 0x18)
        check("animation bank", story.word(self.field(0x021C988C)), self.anim + 0x18)
        check("initial sprite flag", story.word(self.field(0x021C987C)), 0)
        check("initial sprite X", story.word(self.field(0x021C99D0)), self.edge & 0xFFFFFFFF)
        check("initial sprite Y", story.word(self.field(0x021C99E0)), 0)
        if cpu.mem_read(self.field(0x021C99F0, 16), 16) != b"\xFF" * 16:
            raise SystemExit("initial reward sprite sequences")
        story.maps.sprite_blocks.update((self.cells, self.anim, self.controller))
        story.maps.check_live(story.maps.live)

    def draw(self, target):
        """Draw at the previous X, then advance four times by at most eight pixels."""
        story, cpu = self.story, self.story.cpu
        story.call("func_ov031_02174034")
        check("reward object count", story.word(self.manager + 8) & 0xFFFF, 5)
        story.call("func_ov031_02167cc8", 1)
        tile = self.slot * 0x1C0
        expected = bytearray(self.image)
        struct.pack_into("<3H", expected, 0, 0x203A, 0xC000 | ((96 + self.x) & 511), 0xF900 + tile)
        for i, offset in enumerate((0, 8, 128, 136)):
            left = 64 + self.x + 64 * (i % 2)
            struct.pack_into("<3H", expected, 8 * (i + 1), 0xC20 + 64 * (i // 2),
                             0xC000 | (left & 511), 0xFC00 + tile + offset)
        if cpu.mem_read(SUB_OAM, 1024) != expected or cpu.mem_read(self.buffer, 1024) != RESET:
            raise SystemExit(f"reward OAM transfer or reset in slot {self.slot} at X offset {self.x}")
        self.image = RESET
        check("reset reward count", story.word(self.manager + 8) & 0xFFFF, 0)
        self.x += max(-32, min(32, target - self.x))
        check("reward X after draw", story.word(self.field(0x021C99D0)), self.x & 0xFFFFFFFF)
        check("reward Y after draw", story.word(self.field(0x021C99E0)), 0)
        self.branch.reward_frames += 1

    def wait(self, call, ticks, target, *, closing=False):
        story, cpu = self.story, self.story.cpu
        self.branch.expect(call, 0xA01, ticks)
        # Caption return is inside the state update. Stop before its unrelated frame tail.
        stop = story.addr["func_ov031_0216bd60"] + 0x318 if closing else story.maps.return_pc
        story.until(self.branch.dispatch, stop)
        check("cleared wait command", story.word(self.branch.data), 0)
        check("reward drawing enabled", story.word(story.state + 0x4C), 0)
        if self.image is None:
            self.image = EMPTY
            story.call("func_ov031_02166b24")
        # Use the linked CPU copy path for the sub engine while the VM is suspended.
        channel = story.addr["gGxDmaChannel"]
        saved = bytes(cpu.mem_read(channel, 4))
        try:
            cpu.mem_write(channel, b"\xFF" * 4)
            self.draw(target)
            story.maps.check_wait(self.branch.vm, ticks, draw=lambda: self.draw(target))
        finally:
            cpu.mem_write(channel, saved)
        check("reward at target", self.x, target)
        cpu.reg_write(UC_ARM_REG_SP, story.maps.stack)
        cpu.reg_write(UC_ARM_REG_LR, story.maps.return_pc)

    def enter(self):
        story = self.story
        self.branch.expect(self.select_call, 0x552, self.slot, 0, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF)
        # The loader already selected sequence 0. Check the setter itself so a
        # missing call in command 0x552 cannot pass on the initial state.
        calls = []

        def observe(cpu, pc, size, data):
            calls.append((cpu.reg_read(UC_ARM_REG_R0), cpu.reg_read(UC_ARM_REG_R1)))

        pc = story.addr["NNS_G2dSetCellAnimationSequence"]
        hook = story.cpu.hook_add(UC_HOOK_CODE, observe, begin=pc, end=pc)
        try:
            self.branch.finish(0)
        finally:
            story.cpu.hook_del(hook)
        if calls != [(self.controller, story.word(self.anim + 0x1C))]:
            raise SystemExit(f"unexpected reward sequence selection {calls}")
        check("reward sequence", story.word(self.field(0x021C99F0, 16)), 0)
        check("reward sequence active", story.word(self.controller + 12), 1)
        check("reward frame priority", story.word(self.field(0x021C9A30)), 3)
        self.branch.expect(0x31BC if self.slot else 0x31AD, 0x554, self.slot, 2)
        self.branch.finish(1)
        check("reward slide in", story.word(self.field(0x021C99B0)), 2)
        self.wait(0x31C2 if self.slot else 0x31B3, 20, 0)

    def dismiss(self):
        story, branch = self.story, self.branch
        branch.results = []
        if self.stem == "dae05":
            branch.finish()  # 0x888 before the slide out
            branch.expect(0x3150, 0x554, self.slot, 3)
        branch.finish(1)
        check("reward slide out", story.word(self.field(0x021C99B0)), 3)
        self.wait(0x3173 if self.slot else 0x315A, 20, self.edge, closing=True)
        branch.expect(0x3179 if self.slot else 0x315F, 0x551, self.slot, resume=RESUME)
        before = len(story.releases)
        branch.finish()
        if story.releases[before:] != [self.cells, self.anim]:
            raise SystemExit("unexpected reward sprite releases")
        for field in (0x021C9970, 0x021C9980):
            check("cleared reward bank", story.word(self.field(field)), 0)
        # 0x551 leaves the 0x58-byte animator live in this isolated scene.
        check("retained animator", story.word(self.field(0x021C989C)), self.controller)
        story.maps.sprite_blocks.difference_update((self.cells, self.anim))
        story.maps.check_live(story.maps.live)
        branch.reward_releases += 1

    def check_empty_slot(self):
        # A second slide request for the empty slot must leave its mode unchanged.
        check("empty reward slot", self.story.call("func_ov031_02173904", self.slot, 2), 0)
        check("empty slot mode", self.story.word(self.field(0x021C99B0)), 3)
