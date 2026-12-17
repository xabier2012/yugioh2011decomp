"""Verify the title's sub OBJ extended palette copies and bank I ownership."""

import struct

from check_rpg_paths import STACK
from check_shift import check
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_SP

BANK_I = 0x068A0000
VRAMCNT_I = 0x04000249
SUB_DISPCNT = 0x04001000
BANK_SIZE = 0x4000
PALETTE_SIZE = 0x200


class TitlePalettes:
    def __init__(self, replay):
        self.replay = replay
        self.cpu = replay.cpu
        self.word = replay.word
        self.masks = replay.addr["data_0213e264"]
        self.saved = replay.addr["data_0213e228"] + 0x18
        self.cpu.mem_map(BANK_I, BANK_SIZE)
        # Run the display setup called at 0x02179E3C up to Display_AllocBuffers.
        start = replay.addr["func_ov031_0215ec6c"]
        context = self.cpu.context_save()
        self.cpu.reg_write(UC_ARM_REG_SP, STACK)
        replay.run(start, start + 0x230)
        self.cpu.context_restore(context)
        self.check_bank(False)
        self.next_word = None
        self.cpu.hook_add(UC_HOOK_MEM_WRITE, self.write, begin=BANK_I, end=BANK_I + BANK_SIZE - 1)

    def check_bank(self, loading):
        mask = 0x100 if loading else 0
        expected = (mask, 64, 32, 0, 3, 16, 0, 0, 0, 4, 8, 128, 0x100 ^ mask)
        masks = struct.unpack("<13H", self.cpu.mem_read(self.masks, 26))
        if masks != expected:
            raise SystemExit(f"title VRAM masks {masks}, expected {expected}")
        check("saved title palette bank", self.word(self.saved), mask)
        check("sub DISPCNT", self.word(SUB_DISPCNT), 0x40210015 if loading else 0xC0210015)
        check("VRAMCNT_I", self.cpu.mem_read(VRAMCNT_I, 1)[0], 0x80 if loading else 0x83)

    def reset(self):
        self.image = bytearray(b"\xA5" * BANK_SIZE)
        self.cpu.mem_write(BANK_I, bytes(self.image))

    def begin_copy(self, slot):
        self.check_bank(True)
        offset = slot.number * PALETTE_SIZE
        self.image[offset:offset + PALETTE_SIZE] = slot.colors
        if self.replay.dma:
            self.replay.dma.expect(slot.buffers[5] + 0x28, BANK_I + offset, PALETTE_SIZE, palette=True)
        else:
            self.next_word = BANK_I + offset

    def write(self, cpu, access, address, size, value, data):
        if self.next_word is None:
            raise SystemExit(f"title bank I write outside a palette copy at {address:#x}")
        check("bank I store", address, self.next_word)
        check("bank I store width", size, 4)
        check("bank I during store", cpu.mem_read(VRAMCNT_I, 1)[0], 0x80)
        self.next_word += size

    def end_copy(self, slot):
        self.check_bank(True)
        if self.replay.dma:
            self.replay.dma.close_palette()
            return
        if self.next_word is None:
            raise SystemExit(f"{slot.stem}: missing palette load")
        check("title palette end", self.next_word, BANK_I + (slot.number + 1) * PALETTE_SIZE)
        self.next_word = None
        self.compare(slot)

    def release(self, slot):
        self.check_bank(False)
        if self.replay.dma:
            self.replay.dma.idle()
        self.compare(slot)

    def compare(self, slot):
        if self.cpu.mem_read(BANK_I, BANK_SIZE) != self.image:
            raise SystemExit(f"{slot.stem}: bank I differs from the ordered NCLR copies")
