"""Follow the BYYP card reward scripts through localized table loads and caption return."""

import struct
from contextlib import contextmanager

from card_prop import CID_FIRST, INDEX_MASK, RECORD_COUNT
from check_shift import check
from check_story_dialogue import check_dialogue
from check_story_text import play_caption
from message_text import LANGUAGES
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

# CID, internal index, system message, call to 0x1AFD, next command and arguments.
REWARDS = {
    "dae05": (0x2044, 3344, 505, 0x7C21, (0x888, 0x1D36, (0,))),
    "bad09": (0x2098, 3420, 503, 0x3539, (0x554, 0x182E, (0, 3))),
}


def presentation(branch, *commands, start=None):
    """Run every VM instruction, returning zero for scene handlers outside the caption test."""
    story = branch.story
    for expected in commands:
        branch.ips, branch.results = [], []
        if start is not None:
            story.start_map_window(start, branch.data)
            start = None
        else:
            story.until(branch.returned, branch.dispatch)
        command, _ = story.command(branch.label, branch.script.code, branch.vm, branch.data)
        op, *args = expected
        check("scene command", command, op)
        for i, value in enumerate(args, 1):
            check(f"scene argument {i}", story.word(branch.data + 4 * i), value)
        branch.cpu.reg_write(UC_ARM_REG_R0, 0)


def grant_card(branch, lang, cid, index):
    """Run command 0x557 with an isolated collection and a nonzero neighboring count."""
    story, cpu = branch.story, branch.cpu
    start = story.addr["gSaveProfile"] + 0x906
    saved = bytes(cpu.mem_read(start, RECORD_COUNT // 2 + RECORD_COUNT))
    # Both sample cards have even indices. Preserve the high nibble and
    # exercise first acquisition, repeat acquisition and the nine-copy limit.
    count = (0, 1, 8, 9)[LANGUAGES.index(lang) % 4]
    check("even reward index", index % 2, 0)
    copies = index // 2
    flags = RECORD_COUNT // 2 + index
    expected = bytearray(saved)
    expected[copies] = 0xA0 | count
    # Seed unrelated bits, with the acquired bit set only for existing copies.
    expected[flags] = 0x23 if count else 0x22
    try:
        cpu.mem_write(start, bytes(expected))
        with card_tables(story, lang, cid, index, grant=True):
            branch.finish()
        expected[copies] = 0xA0 | min(count + 1, 9)
        expected[flags] = 0x23 if count else 0x2B
        if cpu.mem_read(start, len(expected)) != expected:
            raise SystemExit(f"unexpected collection change for {cid:#x} with {count} copies")
    finally:
        cpu.mem_write(start, saved)


def select_reward(branch, stem, cid, repeat, lang, index):
    """Follow SI from the script prologue through the display, grant and text selector."""
    if stem == "dae05":
        branch.expect(0x7AC9, 0x901, 0x29CB, start=0x7AC2)
        branch.finish(1)
        branch.read(0x7B2B, 0x29CD, 1)
        presentation(branch,
                     (0x550, 0x2C00), (0x552, 1, 3), (0x552, 1, 0), (0x554, 1, 2), (0xA01, 20),
                     (0x882, 203, 614), (0x882, 203, 615), (0x554, 1, 3), (0xA01, 20), (0x551, 1), (0x888, 0))
        branch.read(0x7B95, 0x4F08, int(repeat))
        if not repeat:
            branch.expect(0x7BA5, 0x900, 0x4F08, 1)
            branch.finish()
        # Profile flag 20232 is bit 232 in the profile flag array.
        flag = branch.story.addr["gSaveProfile"] + 0x288C + 29
        check("claimed reward", branch.cpu.mem_read(flag, 1)[0] & 1, 1)
        presentation(branch, (0x31C, 3, 4, 0x2C3C if repeat else 0x2C14),
                     (0x318, 3, 4, 0), (0xA01, 30), (0x980, 0x116), (0xA01, 120))
        if repeat:
            presentation(branch, (0x980, 0x1AA))
            branch.expect(0x7C60, 0x889, 10)
            branch.finish()
            return
        presentation(branch, (0x980, 0x63), (0x550, 0x2C2C))
    else:
        presentation(branch, (0x980, 0x63), (0x550, 0x2204), start=0x34E3)

    presentation(branch, (0x556, 0, cid), (0x552, 0, 0, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF),
                 (0x554, 0, 2), (0xA01, 20))
    branch.expect(0x7C02 if stem == "dae05" else 0x351A, 0x557, cid, 1)
    grant_card(branch, lang, cid, index)
    presentation(branch, (0x980, 0x1AA if stem == "dae05" else 0x1AB), (0xA01, 60))
    branch.expect(0x7C13 if stem == "dae05" else 0x352B, 0x889, cid)
    branch.finish()


@contextmanager
def card_tables(story, lang, cid, index, *, grant=False):
    """Keep the original loaders, localization, PAC lookup and heap active for a grant or name lookup."""
    cpu, addr = story.cpu, story.addr
    members = story.archives.members
    bin2 = members["bin2"]
    raw_id, = struct.unpack_from("<H", bin2["card_intid.bin"], (cid - CID_FIRST) * 2)
    check("reward card index", raw_id & INDEX_MASK, index)
    first, _, end = struct.unpack_from("<III", bin2[f"card_indx_{lang}.bin"], index * 8)
    name = bin2[f"card_name_{lang}.bin"][first:end].rstrip(b"\0")
    if not name or end > len(bin2[f"card_name_{lang}.bin"]):
        raise SystemExit(f"invalid reward name for {cid:#x} in {lang}")

    table = addr["data_ov031_021c992c" if grant else "data_ov031_021c9a68"]
    registered = addr["sCardDb"] + 0x10
    saved = bytes(cpu.mem_read(registered, 4))
    offsets = []
    payloads = []
    parts = []
    reads = []
    for field, symbol, path in (
        (0x38, "sCardPropPath", "bin2/CARD_Prop.bin"),
        (0x3C, "sCardIntIDPath", "bin2/CARD_IntID.bin"),
        (0x30, "sCard5bg24x32IdxPath", "card/CARD_5bg24x32_idx.bin"),
        (0x08, "sCardIndexPath", "bin2/CARD_Indx_#.bin"),
        (0x04, "sCardNamePath", "bin2/CARD_Name_#.bin"),
        (0x0C, "sCardSortPath", "bin2/CARD_Sort_#.bin"),
        (0x14, "sDlgIndexPath", "bin2/DLG_Indx_#.bin"),
        (0x18, "sDlgTextPath", "bin2/DLG_Text_#.bin"),
        (0x1C, "sGameIndexPath", "bin2/GAME_Indx_#.bin"),
        (0x20, "sGameTextPath", "bin2/GAME_Text_#.bin"),
    ):
        folder, member = path.replace("#", lang).split("/")
        blob = members[folder][member.lower()]
        start, stop = 0, len(blob)
        if field in (0x14, 0x18):
            # Card_LoadDialogTexts reads 80 offsets and the 79 intervening strings.
            if field == 0x14:
                start, stop = 500 * 4, 580 * 4
                bounds = struct.unpack_from("<80I", blob, start)
            else:
                start, stop = bounds[0], bounds[-1]
            parts.append((addr[symbol], path, blob, field, start, stop - start))
        else:
            story.requests.append(("File_Load", path, blob, addr[symbol]))
        reads.append((start, stop - start))
        offsets.append(field)
        payloads.append(blob[start:stop])

    blocks = []
    before = len(story.reads)
    releases = len(story.releases)

    def observe(uc, pc, size, action):
        if action == "part":
            if not parts or story.pending_lookup:
                raise SystemExit("unexpected reward dialogue read")
            site, path, blob, field, start, length = parts.pop(0)
            story.expect(UC_ARM_REG_R0, site, path)
            check("dialogue allocation", uc.reg_read(UC_ARM_REG_R1), story.word(table + field))
            check("dialogue start", uc.reg_read(UC_ARM_REG_R2), start)
            check("dialogue bytes", uc.reg_read(UC_ARM_REG_R3), length)
            story.path, story.blob = path.replace("#", lang), blob
            story.buffer, story.pending_lookup = uc.reg_read(UC_ARM_REG_SP) - 0x114, True
            return
        check("reward CID", uc.reg_read(UC_ARM_REG_R0), cid)
        if grant:
            check("copies granted", uc.reg_read(UC_ARM_REG_R1), 1)
        check("registered card table", story.word(registered), table)
        check("reward language", story.word(table), LANGUAGES.index(lang))
        for field, expected in zip(offsets, payloads):
            block = story.word(table + field)
            if not story.HEAP <= block <= story.HEAP + story.HEAP_SIZE - len(expected):
                raise SystemExit(f"invalid card allocation at +{field:#x}")
            if uc.mem_read(block, len(expected)) != expected:
                raise SystemExit(f"wrong card table at +{field:#x}")
            blocks.append(block)

    hooks = []
    try:
        consumer = "Card_AddCopies" if grant else "Card_GetName"
        for action, symbol in (("part", "File_ReadPart"), ("consume", consumer)):
            pc = addr[symbol]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, observe, action, begin=pc, end=pc))
        yield name
        if story.pending_lookup or story.requests or parts or story.reads[before:] != reads:
            raise SystemExit("wrong card reward reads")
        if len(set(blocks)) != 10 or story.releases[releases:] != blocks[8:] + blocks[:8]:
            raise SystemExit("wrong card table releases")
        if any(cpu.mem_read(table + 4, 0x40)):
            raise SystemExit("card table still holds released pointers")
        story.maps.check_live(story.maps.live)
    finally:
        cpu.mem_write(registered, saved)
        for hook in hooks:
            cpu.hook_del(hook)


def reward_cases(branch, stem):
    story = branch.story
    cid, index, message, call, following = REWARDS[stem]
    for repeat in ((False, True) if stem == "dae05" else (False,)):
        variables = {0x29CB: 1, 0x29CD: 1, 0x4F08: int(repeat)} if stem == "dae05" else {}
        for language, lang in enumerate(LANGUAGES):
            with branch.case(f"{stem} reward {lang} repeat={int(repeat)}", variables):
                branch.cpu.mem_write(branch.settings, struct.pack("<I", 0xA5A5F85A | language << 8))
                select_reward(branch, stem, cid, repeat, lang, index)
                check("reward selection", story.word(story.state + 0x4E8), 10 if repeat else cid)
                body = 520 if repeat else message
                branch.expect(0x7C6E if repeat else call, 0x882, 0xFFFF812C, body, 0xFFFFFFFF, 0, 1)
                text = check_dialogue(branch, language, caption=("system", 0x812C, body))
                if repeat:
                    if b"\\Ig00" not in text or b"\\Nd00" in text:
                        raise SystemExit("unexpected repeat reward")
                    play_caption(branch, lang, text, profile_bit=0, number=10,
                                 continuation=(0x7C71, 0x888, 0x1D36, (0,)))
                    continue
                with card_tables(story, lang, cid, index) as name:
                    play_caption(branch, lang, text, profile_bit=0, card=name, continuation=(call + 3, *following))
