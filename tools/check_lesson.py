"""Run the linked tutorial frame, queue and first command with controlled engine responses."""

import struct

from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
)


def overlay(address):
    return f"func_ov003_{address:08x}"


# These updates and draws need graphics and engine state omitted by the setup test.
UPDATES = (
    0x02143268, 0x0214EFC4, 0x02168820, 0x02159F1C, 0x0217EDD0, 0x0216D624,
    0x0217A6F8, 0x02185690, 0x0218CBE4, 0x02172214, 0x0218D324, 0x021947EC,
)
DRAWS = (
    0x0216E41C, 0x021688DC, 0x0215DA58, 0x0217B758, 0x0216E444, 0x0217F068,
    0x02187BF0, 0x0218CBF0, 0x02172218,
)
# Control the card queries for command 0x4009 and skip its visual effects.
CARD_CALLS = (
    overlay(0x0218CC90), overlay(0x0214656C), "Card_GetInternalIdBit15", "Card_IsTrap",
    "Card_GetIcon", "CardInfo_SetSlot", overlay(0x0216A36C), overlay(0x02143194),
    "func_0202094c", overlay(0x0218C6A0),
)


def check_lesson_frames(cpu, addresses, index, call, word, store, files):
    """Continue from stage 1 and take the short exit only after the first command."""
    game = addresses["gGameState"]
    state = addresses["data_ov003_022943f8"]
    tutorial = addresses["data_ov003_022985f4"]
    commands = word(tutorial + 4)
    queue = addresses["data_ov003_02299b68"]
    active = addresses["data_ov003_02299b60"]
    control = addresses["data_ov003_0229a360"]
    count = word(control + 8)
    records = bytes(cpu.mem_read(queue, count * 8))
    text = addresses["data_ov003_02298628"]
    language = index % 7
    settings = addresses["data_0212606c"] + 0x438
    saved = word(settings)
    store(settings, (saved & ~0x700) | (language << 8))
    path = f"tutorial/tuto_text_{'jegfisk'[language]}.bin"
    table = files[path]
    operations = []
    reads = []
    calls = []
    polls = []
    messages = []
    position = None
    busy = True
    exit_frame = False

    def stub(uc, pc, size, name):
        nonlocal position
        arg = uc.reg_read(UC_ARM_REG_R0)
        second = uc.reg_read(UC_ARM_REG_R1)
        third = uc.reg_read(UC_ARM_REG_R2)
        result = 0
        if name == overlay(0x0214B490):
            polls.append(arg)
            result = int(busy and arg == 78)
        elif name == overlay(0x021C3C3C):
            # Acknowledge one queued record without applying its duel effects.
            check("active command flag", word(control + 12), 1)
            store(control + 12, 0)
        elif name == "RomFile_Open":
            actual = bytes(uc.mem_read(second, len(path) + 1))
            if actual != path.encode() + b"\0":
                raise SystemExit(f"tutorial {index} opened {actual!r}, expected {path}")
            result = 1
        elif name == "RomFile_Seek":
            check("absolute lesson seek", third, 0)
            position = second
        elif name == "RomFile_Read":
            if position is None or position + third > len(table) or not 0 < third <= 1024:
                raise SystemExit(f"tutorial {index} invalid read at {position} of {third} bytes")
            if reads:
                check("dialogue destination", second, text)
            else:
                check("dialogue index size", third, 8)
            reads.append((position, third))
            uc.mem_write(second, table[position:position + third])
            position = None
            result = third
        elif name == overlay(0x02153E70):
            check("message owner", arg, addresses["data_ov003_022952e4"])
            check("message type", second, 0x23)
            check("message pointer", third, text)
            messages.append(uc.reg_read(UC_ARM_REG_R3))
        elif name == "Card_GetIcon":
            result = 2
        elif name == overlay(0x0214586C):
            result = int(exit_frame)
        elif name == overlay(0x02158904):
            result = 1  # Keep a newly requested message open.
        if name.startswith("RomFile_"):
            operations.append(name)
        if name in observed:
            calls.append(name)
            if name in linked:
                return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    linked = {overlay(a) for a in (0x0219513C, 0x0219D470, 0x021958EC, 0x0219639C)}
    observed = linked | {overlay(a) for a in (*UPDATES, *DRAWS, 0x0214586C, 0x021459B0)} | {"Script_Update"}
    io = ("RomFile_Init", "RomFile_Open", "RomFile_Seek", "RomFile_Read", "RomFile_Close")
    hooks = []
    for name in observed | set(CARD_CALLS) | {
        "func_0203fa64", "func_0203f5fc", "func_0203f924",
        *io,
        overlay(0x0214B490), overlay(0x021C3C3C), overlay(0x0214CC10), overlay(0x0219D320),
        overlay(0x02153E70), overlay(0x02158904), overlay(0x021848F8),
    }:
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, stub, name, begin=address, end=address))

    def frame(*, ready=False, interpret=False):
        calls.clear()
        polls.clear()
        call(word(game), limit=100000)
        expected = [overlay(0x0214586C)]
        if not exit_frame:
            expected.extend(map(overlay, UPDATES))
            expected.extend(("Script_Update", overlay(0x0219513C)))
            if interpret:
                expected.append(overlay(0x0219639C))
            expected.append(overlay(0x0219D470))
            if ready:
                expected.append(overlay(0x021958EC))
            expected.append(overlay(0x021459B0))
            expected.extend(map(overlay, DRAWS))
        if calls != expected:
            raise SystemExit(f"tutorial {index} frame calls {calls}, expected {expected}")
        check("duel frame stage", word(state), 3 if exit_frame else 2)
        check("duel frame timer", word(state + 4), 0)

    for i in range(count):
        frame(ready=i == count - 1)
        check("remaining commands", word(control + 8), count - i - 1)
        if cpu.mem_read(active, 8) != records[8 * i:8 * i + 8]:
            raise SystemExit(f"tutorial {index} dequeued wrong record {i}")
        remaining = records[8 * (i + 1):]
        if remaining and cpu.mem_read(queue, len(remaining)) != remaining:
            raise SystemExit(f"tutorial {index} corrupted queue after record {i}")
        check("waiting lesson", word(tutorial) & 0xFFFF, 2)
        check("waiting cursor", word(tutorial + 8), commands)
    # The queue checks slot 0 first. Only the scripted path then scans 0..78.
    scan = [0, *range(79)] if commands else [0]
    if polls != scan:
        raise SystemExit(f"tutorial {index} busy scan {polls}")
    busy = False
    frame(ready=True)
    if polls != scan:
        raise SystemExit(f"tutorial {index} ready scan {polls}")
    check("ready lesson", word(tutorial) & 0xFFFF, 1 if commands else 2)
    check("ready cursor", word(tutorial + 8), commands)

    if commands:
        # 0x400D continues into the message. 0x4009 and 0x4011 + 0x0C yield first.
        record = {2: 1, 4: 1, 12: 2}.get(index, 0)
        if index in (4, 12):
            frame(ready=True, interpret=True)
            if index == 4:
                check("queued lesson card", word(active + 4) & 0xFFFF, 0x18A6)
            else:
                check("lesson flag", word(tutorial + 0x18) & 8, 8)
                check("lesson mode", word(game + 0xB8C), 2)
                check("queued phase command", word(active) & 0xFFFF, 12)
                check("main phase", word(addresses["data_ov003_0229dd14"] + 0x48), 2)
            check("first message cursor", word(tutorial + 8), commands + record * 8)
        opcode, message, style, _ = struct.unpack("<4H", cpu.mem_read(commands + record * 8, 8))
        check("first message opcode", opcode, 0x4001)
        offset, length = struct.unpack_from("<II", table, message * 8)
        frame(ready=True, interpret=True)
        if index == 2:
            check("lesson setting", word(addresses["data_ov003_0229dc94"] + 0xC0), 2)
        if operations != [*io[:4], *io[2:]]:
            raise SystemExit(f"tutorial {index} file operations {operations}")
        if reads != [(message * 8, 8), (offset, length)] or messages != [style]:
            raise SystemExit(f"tutorial {index} message {message} reads {reads}, styles {messages}")
        if cpu.mem_read(text, length) != table[offset:offset + length]:
            raise SystemExit(f"tutorial {index} message {message} content mismatch")
        check("lesson message state", word(tutorial) & 0xFFFF, 3)
        check("next lesson record", word(tutorial + 8), commands + (record + 1) * 8)
    elif operations or messages:
        raise SystemExit(f"tutorial {index} unexpectedly requested dialogue")

    exit_frame = True
    frame()
    store(settings, saved)
    for hook in hooks:
        cpu.hook_del(hook)
