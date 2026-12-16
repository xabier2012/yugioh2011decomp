"""Exercise portrait orientation and the normal and tag loaders in overlay 21."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_SP,
)

NPC = 1 << 31
FEMALE = 1 << 20
MARK = 1 << 27
MIRRORED = {1, 2, 30, 54, 55, 56, 58, 59, 68, 106, 123, 124, 125, 300, 407, 416, 423}
STOP = 0x023F8000
PIXELS = 0x02360000


def check_portrait(root, addresses, table):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(table["ov021"][1], (root / "build/arm9_ov021.bin").read_bytes())
    entry = addresses["Portrait_KeepOrientation"]
    cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)

    def decision(value, mirror):
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        cpu.reg_write(UC_ARM_REG_R0, value)
        cpu.emu_start(entry | 1, STOP, count=500)
        check("portrait return", cpu.reg_read(UC_ARM_REG_PC), STOP)
        check(f"portrait orientation {value:#010x}", cpu.reg_read(UC_ARM_REG_R0), int(not mirror))

    # Exercise every remainder twice, including the sparse Thumb jump table.
    for variant in (0, 1000):
        for npc in range(1000):
            decision(NPC | (variant + npc), npc in MIRRORED)
    for female, other in ((0, 11), (FEMALE, 10)):
        for style in range(32):
            for face in range(32):
                mirror = 1 <= style <= 15 and face in (7, other)
                value = female | (style << 5) | face
                decision(value, mirror)
                decision(value | 0x7FEFFC00, mirror)

    # Enter just after 0x0201A404 and stop before the texture upload.
    caller = addresses["func_ov021_0215bd74"]
    start = caller + (0x0215C1FC - 0x0215BD74)
    end = caller + (0x0215C330 - 0x0215BD74)
    rows = [bytes((row * 17 + x) & 255 for x in range(64)) for row in range(64)]
    original = b"".join(rows)
    flipped = b"".join(row[::-1] for row in rows)
    guard = b"\xA5" * 16
    calls = []

    def observe(uc, pc, size, data):
        calls.append(uc.reg_read(UC_ARM_REG_R0))

    # The direct calls above have already translated the Thumb entry.
    cpu.ctl_remove_cache(entry, entry + 2)
    cpu.hook_add(UC_HOOK_CODE, observe, begin=entry, end=entry)
    for result, profile, second, argument, mirror in (
        (0, 39, 38, 39, True),
        (1, 38, 39, 38, False),
        (1, NPC | 1055, 38, NPC | 1055, True),
        (2, 38, FEMALE | 42, FEMALE | 42, True),
        (2, 39, FEMALE | 43, FEMALE | 43, False),
        (2, 39, NPC | 55, None, False),
        (NPC | 68, 38, 38, None, True),
        (NPC | 106, 38, 38, None, True),
        (NPC | 125, 38, 38, None, True),
        (NPC | 55, 39, 39, None, False),
    ):
        calls.clear()
        cpu.mem_write(PIXELS - len(guard), guard + original + guard)
        cpu.mem_write(addresses["gSaveProfile"] + 0x54, struct.pack("<I", profile))
        cpu.mem_write(addresses["data_020b8fd8"] + 0x34, struct.pack("<I", second))
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_R6, PIXELS)
        cpu.emu_start(start, end, count=30000)
        check("overlay 21 portrait exit", cpu.reg_read(UC_ARM_REG_PC), end)
        if calls != ([] if argument is None else [argument]):
            raise SystemExit(f"overlay 21 result {result:#x}: unexpected portrait calls {calls}")
        expected = guard + (flipped if mirror else original) + guard
        if cpu.mem_read(PIXELS - len(guard), len(expected)) != expected:
            raise SystemExit(f"overlay 21 result {result:#x}: wrong portrait rows or bounds")
    check_npc_ids(cpu, addresses)
    check_loaders(cpu, addresses)


def check_npc_ids(cpu, addresses):
    """Only the bust-up path substitutes the four exact IDs before taking the remainder."""
    replacements = {278: 300, 279: 1388, 280: 22, 281: 220}
    for npc in (0, 277, 278, 279, 280, 281, 282, 999, 1000, 1278, 1279, 1280, 1281, 1388, -1, -1278):
        remainder = npc % 1000 if npc >= 0 else -(-npc % 1000)
        for name, result in (
            ("Portrait_GetBaseNpcId", remainder),
            ("Portrait_GetBustupId", replacements.get(npc, remainder)),
        ):
            cpu.reg_write(UC_ARM_REG_R0, npc & 0xFFFFFFFF)
            cpu.reg_write(UC_ARM_REG_LR, STOP)
            cpu.emu_start(addresses[name] | 1, STOP, count=500)
            check(f"{name} return", cpu.reg_read(UC_ARM_REG_PC), STOP)
            check(f"{name}({npc})", cpu.reg_read(UC_ARM_REG_R0), result & 0xFFFFFFFF)


def check_loaders(cpu, addresses):
    """Run both pairs of overlay calls with synthetic NTBG data and real string formatting."""
    stack = 0x023F0000
    face_file = PIXELS + 0x3000
    hair_file = PIXELS + 0x4000
    hair = PIXELS + 0x1000
    guard = b"\xA5" * 16
    events = []
    # An unrelated block precedes OBJD. A table length of five tests rounding to eight.
    header = struct.pack("<4sHHIHH", b"NTBG", 0xFEFF, 0x100, 0xA48, 16, 2)
    header += struct.pack("<4sI", b"PALT", 16) + bytes(8)
    header += struct.pack("<4sI4xI12xI", b"OBJD", 0xA28, 5, 0xA00) + bytes(8)
    tiles = bytes((i * 13 + i // 256) & 255 for i in range(0xA00))
    hair_tiles = bytes(value ^ 0xFF for value in tiles)
    cpu.mem_write(face_file, header + tiles)
    cpu.mem_write(hair_file, header + hair_tiles)

    def intercept(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        if name == "Heap_Free":
            events.append(("free", arg))
        else:
            path = bytes(uc.mem_read(arg, 64)).split(b"\0", 1)[0].decode("ascii")
            events.append(path)
            if name == "File_GetStoredSize":
                uc.reg_write(UC_ARM_REG_R0, len(header) + len(tiles) if present else 0)
            else:
                check("portrait alignment", uc.reg_read(UC_ARM_REG_R1), 4)
                check("portrait heap", uc.reg_read(UC_ARM_REG_R2), 0)
                uc.reg_write(UC_ARM_REG_R0, hair_file if "hair_" in path else face_file)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("Heap_Free", "File_GetStoredSize", "File_Load"):
        cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=addresses[name], end=addresses[name])

    # The tag loop takes slot 0's expression from SP+0x54 and slot 1's from SP+0x50.
    for slot, appearance, expression, face_stem, hair_stem in (
        (None, NPC | 7, 0, "chr/npc_007n", None),
        (None, FEMALE | 39, 0x10001, "F/editface/face_F0107s", "F/editHair/hair_F0107s"),
        (None, MARK | 98, 2, "M//Duel2D/mark_editface/face_M1902a", "M/editHair/hair_M0302a"),
        (0, NPC | 1055, 0x10002, "chr_tag/npc_1055a", None),
        (1, MARK | 41, 1, "M/editface_tag/face_M0109s", "M/editHair_tag/hair_M0109s"),
        (0, FEMALE | MARK | 34, 0x10000, "F//Duel2D/mark_editface_tag/face_F1702n", "F/editHair_tag/hair_F0102n"),
    ):
        tag = slot is not None
        face_size = 0x500 if tag else 0xA00
        hair_size = (0x280 if tag else 0x500) if hair_stem else 0
        for present in (True, False):
            events.clear()
            cpu.reg_write(UC_ARM_REG_SP, stack)
            cpu.mem_write(stack, bytes(0x58))
            if tag:
                caller = addresses["func_ov021_02158fb0"]
                start = caller + (0x021590F8 - 0x02158FB0)
                end = caller + (0x02159144 - 0x02158FB0)
                cpu.mem_write(stack + 8, struct.pack("<III", slot, hair, PIXELS))
                cpu.mem_write(stack + 0x14 + 4 * slot, struct.pack("<I", appearance))
                cpu.mem_write(stack + 0x54 - 4 * slot, struct.pack("<I", expression))
            else:
                caller = addresses["func_ov021_02158c5c"]
                start = caller + (0x02158D0C - 0x02158C5C)
                end = caller + (0x02158D34 - 0x02158C5C)
                cpu.mem_write(stack + 4, struct.pack("<II", hair, PIXELS))
                cpu.reg_write(UC_ARM_REG_R4, expression)
                cpu.reg_write(UC_ARM_REG_R5, 0)
                cpu.reg_write(UC_ARM_REG_R7, appearance)
            buffers = ((PIXELS, face_size, tiles), (hair, hair_size, hair_tiles))
            for dest, size, _ in buffers:
                cpu.mem_write(dest - 16, guard + bytes(size) + guard)
            after_face = end - 0x14
            cpu.emu_start(start, after_face, count=100000)
            check("portrait face exit", cpu.reg_read(UC_ARM_REG_PC), after_face)
            check("portrait face size", cpu.reg_read(UC_ARM_REG_R0), face_size)
            cpu.emu_start(after_face, end, count=100000)
            check("portrait load exit", cpu.reg_read(UC_ARM_REG_PC), end)
            check("portrait stack", cpu.reg_read(UC_ARM_REG_SP), stack)
            check("portrait hair size", cpu.reg_read(UC_ARM_REG_R0), hair_size)
            expected = []
            side = "_r" if expression & 0x10000 else "_l"
            for stem, source in ((face_stem, face_file), (hair_stem, hair_file)):
                if stem:
                    path = f"/Duel2D/{stem}"
                    probe = path + side + ".LZ5bg"
                    expected.extend((probe, probe if present else path + ".LZ5bg", ("free", source)))
            if events != expected:
                raise SystemExit(f"portrait requests {events}, expected {expected}")
            for dest, size, data in buffers:
                if cpu.mem_read(dest - 16, size + 32) != guard + data[:size] + guard:
                    raise SystemExit(f"{face_stem}: incorrect tiles or bounds at {dest:#x}")
