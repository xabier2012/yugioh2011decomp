"""Check BYYP dialogue name IDs and replay localized reads through the story dispatcher."""

import struct
from collections import Counter, deque
from contextlib import contextmanager
from itertools import product

import pac
import rpg_refs
import rpg_text
import rpg_ws
from capstone import CS_ARCH_X86, CS_MODE_16, Cs
from check_shift import check
from check_story_text import check_page_breaks, play_caption
from message_text import LANGUAGES, decode_block
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)


def name_calls(code):
    """Read literal AX arguments, including the two shorter debug script headers."""
    base = (len(code) + 1) & 14
    stores = [code.index(struct.pack("<HHH", 0x06C7, base, cmd)) for cmd in (0x882, 0x883)]
    full, short, other = stores[0] - 0x38, stores[0] + 0x13, stores[1] - 0x2A
    if code[short:short + 14] != bytes.fromhex("5152568bf152b9ffff8bd6e8a7ff"):
        raise ValueError("unexpected 0x882 wrapper")
    recent = deque(maxlen=4)
    for pc, size, _, _ in Cs(CS_ARCH_X86, CS_MODE_16).disasm_lite(code, 0):
        ins = code[pc:pc + size]
        if size == 3 and ins[0] == 0xE8 and pc != short + 11:
            target = (pc + 3 + int.from_bytes(ins[1:], "little")) & 0xFFFF
            if target in (full, short, other):
                # Two debug calls push the fifth argument just before MOV AX.
                if len(recent) != 4:
                    raise ValueError(f"missing dialogue arguments at {pc:#x}")
                first = recent[1] if recent[0] == b"\x50" else recent[0]
                if first == b"\x33\xc0":
                    value = 0
                elif len(first) == 3 and first[0] == 0xB8:
                    value = int.from_bytes(first[1:], "little")
                else:
                    raise ValueError(f"unresolved name at script call {pc:#x}")
                if target == other:
                    value &= ~0x4000
                    yield 0x883, value + 4000 if value < 4000 else value
                else:
                    yield 0x882, value & 0x7FFF
        recent.append(ins)


def check_name_ids(files):
    calls = Counter()
    names = set()
    for path, blob in pac.parse_pac(files[rpg_refs.ROOT + "RPG_SCRIPT_J.pac"]):
        if path.endswith(".lzws"):
            for command, index in name_calls(rpg_ws.parse(blob).code):
                calls[command] += 1
                names.add(index)
    missing = names - rpg_text.SYSTEM_NAMES
    if missing:
        raise ValueError(f"system IDs without a dialogue name limit: {sorted(missing)}")
    print(f"System names: {len(names)} IDs, {calls[0x882]} calls to 0x882 and {calls[0x883]} to 0x883")


def message(archives, language, index, group="system"):
    idx = archives.members[rpg_text.INDEX][f"{group}_idx_{language}.bin"]
    txt = archives.members[rpg_text.TEXT][f"{group}_txt_{language}.bin"]
    start, end = struct.unpack_from("<II", idx, 4 * index)
    if not 0 <= start < end <= len(txt):
        raise ValueError(f"invalid {group} entry {index} in language {language}")
    block = txt[start:end]
    decode_block(language, block, rpg_text.BUFFER_SIZE)
    return block.rstrip(b"\0"), [
        (f"RPG_SCRIPT_MES_IDX/{group}_Idx_#.bin", idx, index * 4, 8),
        (f"RPG_SCRIPT_MES_TXT/{group}_Txt_#.bin", txt, start, end - start),
    ]


@contextmanager
def dialogue_reads(story, lang, parts, buffer):
    """Check localized reads even when intervening font loads use the same PAC hooks."""
    requests = deque(parts)
    reads = []
    temp = story.addr["sCaptionEntry"]

    def part(uc, pc, size, user):
        if not requests or story.pending_lookup:
            raise SystemExit("unexpected dialogue read")
        path, blob, offset, length = requests.popleft()
        story.expect(UC_ARM_REG_R0, buffer, path)
        check("dialogue read target", uc.reg_read(UC_ARM_REG_R1), temp)
        check("dialogue read offset", uc.reg_read(UC_ARM_REG_R2), offset)
        check("dialogue read length", uc.reg_read(UC_ARM_REG_R3), length)
        # Keep File_OpenLocalized and the PAC lookup in the execution path.
        story.path, story.blob = path.replace("#", lang), blob
        story.buffer, story.pending_lookup = buffer - 0x114, True
        reads.append((len(story.reads), (offset, length)))

    pc = story.addr["File_ReadPart"]
    hook = story.cpu.hook_add(UC_HOOK_CODE, part, begin=pc, end=pc)
    try:
        yield
    finally:
        story.cpu.hook_del(hook)
    if requests or story.pending_lookup or story.requests:
        raise SystemExit("unfinished dialogue reads")
    for start, expected in reads:
        if story.reads[start:start + 1] != [expected]:
            raise SystemExit(f"missing dialogue range {expected}")


def check_dialogue(branch, language, *, alternate=None, caption=None, return_pc=None, title_id=None):
    """Run the pending 0x882 command or an isolated 0x883 call with the same stack."""
    story, cpu = branch.story, branch.cpu
    state = story.state
    sp = cpu.reg_read(UC_ARM_REG_SP)
    stack = bytes(cpu.mem_read(sp, branch.maps.stack - sp))
    name = story.addr["gCaptionScratch"] + 6
    body = story.addr["gCaptionBodyText"]
    group = "system"
    if caption:
        group, stored, second = caption
        speaker = stored & 0x7FFF
    elif alternate:
        first, second, third, fourth, speaker = alternate
        cpu.mem_write(branch.data, struct.pack("<5I", 0x883, first, second, third, fourth))
        cpu.reg_write(UC_ARM_REG_R0, 0x883)
        stored = speaker
    else:
        speaker, second, stored = 300, 451, 0x812C
    lang = LANGUAGES[language]
    title, index_reads = message(story.archives, lang, speaker if title_id is None else title_id)
    text, text_reads = message(story.archives, lang, second, group)
    added = group in rpg_text.EXTRA_START and second >= rpg_text.EXTRA_START[group]
    if added:
        # The isolated scene skips the caption initializer at 0x021742D8.
        cpu.mem_write(state + 0x3DC + 0x24, struct.pack("<I", 3))
    requests = index_reads + text_reads
    reads = [(offset, length) for _, _, offset, length in requests]
    cpu.mem_write(branch.settings, struct.pack("<I", 0xA5A5F85A | language << 8))
    selection = story.word(state + 0x4E8) if caption else 0x1234
    if not caption:
        cpu.mem_write(state + 0x4E8, struct.pack("<I", selection))
    cpu.mem_write(name, b"\xA5" * rpg_text.NAME_SIZE)
    cpu.mem_write(body, b"\xA5" * rpg_text.BUFFER_SIZE)
    story.reads = []

    # The message initializer saves more registers when it also moves the frame.
    push = story.word(story.addr["StoryCaption_OpenMessage"])
    check("message initializer push", push >> 16, 0xE92D)
    frame_size = ((push & 0xFFFF).bit_count() * 4 + 7) & ~7
    with dialogue_reads(story, lang, requests, sp - 0x130 - frame_size):
        branch.finish()
    if added:
        check("appended line initial interval", story.word(state + 0x3DC + 0x28), 3)
    if story.reads != reads:
        raise SystemExit(f"unexpected dialogue reads {story.reads}")
    check("dialogue wait at dispatch return", story.word(branch.vm + 0x14), 2)
    check("dialogue stack", cpu.reg_read(UC_ARM_REG_SP), sp)
    if cpu.mem_read(sp, len(stack)) != stack:
        raise SystemExit("dialogue overwrote the VM caller frame")
    for address, expected in (
        (name, (title + b"\0").ljust(rpg_text.NAME_SIZE, b"\0")),
        (body, text.ljust(rpg_text.BUFFER_SIZE, b"\0")),
    ):
        if cpu.mem_read(address, len(expected)) != expected:
            raise SystemExit(f"{group} dialogue mismatch at {address:#x} in {lang}")
    for offset, value in (
        (0x3DC, 3), (0x3E0, name), (0x3E4, body), (0x3F0, body),
        (0x4E0, stored), (0x4E4, second), (0x4E8, selection),
        (0x4FC, 2 if group == "system" else 1), (0xC8, 14), (0xE8, 0),
    ):
        check(f"dialogue state +{offset:#x}", story.word(state + offset), value)
    if alternate:
        for i, value in enumerate((third, third, fourth, fourth)):
            check("choice value", story.word(state + 0x4EC + 4 * i), value)
    story.until(branch.returned, branch.maps.return_pc if return_pc is None else return_pc)
    check("dialogue wait", story.word(branch.vm + 0x14), 2)
    check("paused dialogue IP", story.word(branch.vm + 0x48) & 0xFFFF, 0x1AF0)
    check("cleared dialogue command", story.word(branch.data), 0)
    check("VM stack after dialogue", cpu.reg_read(UC_ARM_REG_SP), branch.maps.stack)
    branch.maps.check_live(branch.maps.live)
    if story.trace:
        print(f"{branch.label} {group} {lang}: {speaker}/{second}, offsets {reads[1][0]}/{reads[3][0]}, "
              f"{len(title)}/{len(text)} bytes")
    if caption:
        return text
    if not alternate:
        if branch.waits == 1:
            # Exercise original alternatives in the same caption reader.
            example = None
            if lang in "egfis":
                example, _ = message(story.archives, lang, 4 if lang == "f" else 3, "bad01")
            name_example = None
            if lang in "jegfi":
                name_example, _ = message(story.archives, lang, 42, "bad02")
            check_page_breaks(branch, lang, example, name_example)
            if lang == "f":
                check_lookup_defaults(branch, lang)
        # Each pair of waits covers A and B for the same profile bit.
        play_caption(branch, lang, text, profile_bit=(branch.waits - 1) // 2)
        branch.after_caption()


def play_lookup(branch, lang, text, bit, selector, continuation=None):
    """Read the selected system entry through the linked mode 3 to mode 5 transition."""
    story = branch.story
    entry = 10 if selector == -1 else selector
    insert, parts = message(story.archives, lang, entry)
    with dialogue_reads(story, lang, parts, branch.maps.stack - 0x188):
        pages = play_caption(branch, lang, text, profile_bit=bit, system=insert, continuation=continuation)
    check("system selection after expansion", story.word(story.state + 0x4E8), entry)
    return pages


def check_lookup_defaults(branch, lang):
    """Replay the tow04 string in the suspended dae05 box without assuming a tow04 caller."""
    story, cpu = branch.story, branch.cpu
    text, _ = message(story.archives, lang, 61, "tow04")
    saved = cpu.context_save()
    for bit, selector in enumerate((-1, 9)):
        for sample in (text, text.replace(b"\\It00", b"\\It99")):
            with branch.maps.saved_allocations():
                try:
                    cpu.mem_write(story.state + 0x4E8, struct.pack("<i", selector))
                    cpu.mem_write(story.addr["gCaptionBodyText"], sample.ljust(rpg_text.BUFFER_SIZE, b"\0"))
                    play_lookup(branch, lang, sample, bit, selector)
                finally:
                    cpu.context_restore(saved)


# Dialogue call, speaker, message, languages, next command with its IP and first arguments.
CAPTIONS = {
    "dae05": (0x9781, 203, 542, "i", (0x554, 0x182E, (1, 3))),
    "spi07": (0x3776, 134, 81, "f", (0x552, 0x17CA, (1, 3))),
    "man10": (0x3A14, 201, 31, "fis", (0x882, 0x1AF0, (201, 32))),
    "std04": (0x3C73, 34, 61, "f", (0x554, 0x182E, (1, 3))),
}


def select_team(branch, value):
    """Run the variable read, conditional jumps and 0x889 setter before std04 message 61."""
    branch.expect(0x3C1E, 0x901, 14, start=0x3C1B)
    branch.finish(value)
    selector = 195 + value if 1 <= value <= 5 else 169
    call = 0x3C35 + 8 * value if 1 <= value <= 5 else 0x3C65
    branch.expect(call, 0x889, selector)
    branch.finish()
    check("script system selection", branch.story.word(branch.story.state + 0x4E8), selector)
    return selector


def caption_cases(branch, stem):
    """Start at the script's argument setup and follow both profiles until the next command."""
    story, cpu = branch.story, branch.cpu
    call, speaker, index, languages, following = CAPTIONS[stem]
    continuation = (call + 3, *following)
    teams = range(-1, 7) if stem == "std04" else (None,)
    for lang, bit, team in product(languages, (0, 1), teams):
        label = f"{stem} {index}" + (f" variable 14={team}" if team is not None else "")
        with branch.case(label, {14: team} if team is not None else {}):
            # The normal map dispatcher extracts the stem after loading the script.
            story.call("func_ov031_0216b044", story.state + 0x500)
            if cpu.mem_read(story.state + 0x500, len(stem) + 1) != stem.encode() + b"\0":
                raise SystemExit(f"{stem}: incorrect dialogue group")
            selector = select_team(branch, team) if team is not None else None
            start = call - 11 if selector is None else None  # MOV AX before the short wrapper
            branch.expect(call, 0x882, speaker, index, 0xFFFFFFFF, 0, 1, start=start)
            text = check_dialogue(branch, LANGUAGES.index(lang), caption=(stem, speaker, index))
            if selector is None:
                play_caption(branch, lang, text, profile_bit=bit, continuation=continuation)
            else:
                play_lookup(branch, lang, text, bit, selector, continuation)


def dialogue_cases(branch):
    # The first command is from dae05. The direct switch cases reproduce
    # arguments from gor01 at 0x3E38 and debug_map_o at 0x3213 and 0x341E.
    cases = [None]
    if not branch.dialogues:
        cases.extend(((5160, 5003, 0xFFFFFFFF, 112, 5160),
                      (0x400B, 5000, 43, 44, 4011), (4019, 5001, 5, 63, 4019)))
    cpu = branch.cpu
    saved = cpu.context_save()
    sp = cpu.reg_read(UC_ARM_REG_SP)
    stack = bytes(cpu.mem_read(sp, branch.maps.stack - sp))
    for alternate in cases:
        for language in range(len(LANGUAGES)):
            with branch.maps.saved_allocations():
                check_dialogue(branch, language, alternate=alternate)
                branch.dialogues += 1
            cpu.context_restore(saved)
            cpu.mem_write(sp, stack)
