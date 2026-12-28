"""Exercise overlay 42 between the shop win and its return to the field."""

import struct
from dataclasses import replace

import card_prop
import pac
import rpg_ws
from check_deck_redirect import SALIDA
from check_display_cells import expect
from check_rpg_paths import STACK
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R4,
    UC_ARM_REG_SP,
)

ARCHIVE = "Data_arc_pac/RPG_SCRIPT_J.pac"
ORIGINAL = 5389
BLUE_EYES = 4007


def prize_files(files, rom):
    """Independently require exactly the fourth Salida prize edit in NitroFS."""
    if rom is None:
        return files
    members = dict(pac.parse_pac(files[ARCHIVE]))
    script = rpg_ws.parse(members["duel01.lzws"])
    data = bytearray(script.data)
    expect("original fourth prize", struct.unpack_from("<H", data, 0x2A6E), (ORIGINAL,))
    struct.pack_into("<H", data, 0x2A6E, BLUE_EYES)
    members["duel01.lzws"] = replace(script, data=bytes(data)).pack()
    actual = pac.nitrofs_files(rom.read_bytes())
    expect("only Salida prize in NitroFS", actual == {**files, ARCHIVE: pac.pack_pac(list(members.items()))}, True)
    return actual


def check_board(story, edited):
    """Use the linked script's candidates and the real card database."""
    cpu, addr = story.cpu, story.addr
    profile = addr["gSaveProfile"]
    game = 0x02350000
    db = game + 0x2000
    cards = story.archives.members["bin2"]
    story.call("Card_InitFiles", db, thumb=True)
    for offset, delta, name in ((4, 0x1000, "card_name_e.bin"), (8, 0x17000, "card_indx_e.bin"),
                                (0x3C, 0x20000, "card_intid.bin")):
        cpu.mem_write(db + offset, struct.pack("<I", db + delta))
        cpu.mem_write(db + delta, cards[name])

    if story.encounter == SALIDA:
        selector = 11
        prizes = (7570, 8187, 8188, BLUE_EYES if edited else ORIGINAL, 7202, 6963)
    else:
        selector = 10
        prizes = (5162, 8435, 8490, 7220, 5548, 4969)
    expect("script prizes", struct.unpack("<7I", cpu.mem_read(addr["gGameState"] + 0x14C4, 28)),
           (selector, *prizes))
    draws = []

    def intercept(cpu, pc, size, name):
        if name == "rand" and not draws:
            raise SystemExit("extra draw in memory game")
        cpu.reg_write(UC_ARM_REG_R0, draws.pop(0) if name == "rand" else 0)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    # Substitute only random draws, sound, text and sprite operations.
    for name in ("rand", "func_ov042_021619ac", "func_ov042_02161094", "func_02034b80",
                 "func_ov042_0215d4a0", "func_ov042_02160e48", "func_ov042_02161204",
                 "func_ov042_021609a8", "func_0203ed70"):
        pc = addr[name]
        cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc)

    kinds = (3, 8, 13, 14, 14, 15, 15, 16, 16)
    tiles = [game + 0x470 + 0xA4 * i for i in range(9)]
    saved = profile + 0x28B2

    def deal(random, expected):
        cpu.mem_write(game, bytes(0x1000))  # Level zero.
        draws.extend(random)
        story.call("func_ov042_0215d9fc", game)
        expect("unused draws", draws, [])
        expect("tiles", tuple(map(story.word, tiles)), kinds)
        expect("hidden tiles", story.call("MemoryGame_CountHidden", game, 1), 9)
        expect("DP value", story.word(game + 0x2C4), 200)
        expect("selected prizes", struct.unpack("<4H", cpu.mem_read(saved, 8)), (0xFFFF, *expected))

    cpu.mem_write(saved, b"\xff\xff")
    initial = [0, 0, 1, 0, *range(2, 9), 50]
    deal([*initial, 0, 0, 0], prizes[:3])
    deal([*initial, 99, 99, 99, 0, 1, 2], prizes[3:])

    # Run the profile snapshot loop, then resume without drawing new prizes.
    cpu.reg_write(UC_ARM_REG_R4, game)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    update = addr["func_ov042_0215e978"]
    story.run(update + 0xC08, update + 0xC60)
    expect("board snapshot", struct.unpack("<22H", cpu.mem_read(saved, 44)), (selector, *prizes[3:], *kinds, *([1] * 9)))
    deal([50], prizes[3:])

    cid = prizes[3]
    index = card_prop.cids_by_index(cards["card_intid.bin"]).index(cid)
    inventory = profile + 0x906
    expected = cpu.mem_read(inventory, 0x2241 - 0x906)
    bit = selector * 6 + 3
    discoveries = profile + 0x28DE + bit // 8
    expect("new board", cpu.mem_read(discoveries, 1), bytes(1))
    cpu.mem_write(game + 0x28, struct.pack("<I", 2))
    for slot, pairs in ((3, 0), (4, 1)):
        cpu.mem_write(game + 4, struct.pack("<I", slot))
        story.call("func_ov042_0215f834", game)
        story.call("func_ov042_02161af8", tiles[slot])
        expect("revealed tile", story.word(tiles[slot] + 4), 4)
        expect("pairs", story.word(game + 0x20), pairs)
        expect("remaining flips", story.word(game + 0x28), 1 + pairs)
        expect("discovery", cpu.mem_read(discoveries, 1), bytes([pairs << (bit % 8)]))
        expect("payout", story.call("func_ov042_0215e81c", game), pairs)
        expect("owned", story.call("Card_GetOwnedCount", cid, thumb=True), pairs)
        if pairs:
            expected[index // 2] |= 1 << (4 * (index % 2))
            expected[0x116F - 0x906 + index] |= 9
        expect("only prize count and flags", cpu.mem_read(inventory, len(expected)) == expected, True)
