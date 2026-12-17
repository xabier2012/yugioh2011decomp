"""Check New Game part colors and the one- and two-player LP bar palettes."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

STOP = 0x023F8000
STACK = 0x023F0000
BUFFER = 0x02360000
NPC = 1 << 31


def check_duelist_colors(root, addresses, table, bar):
    main = (root / "build/arm9.bin").read_bytes()
    for module in ("ov013", "ov021"):
        cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        cpu.mem_map(0x02000000, 0x400000)
        cpu.mem_write(0x02000000, main)
        cpu.mem_write(table[module][1], (root / f"build/arm9_{module}.bin").read_bytes())
        if module == "ov013":
            check_preview(cpu, addresses)
        else:
            check_lp_bar(cpu, addresses, bar)


def check_preview(cpu, addresses):
    """Stop where the two preview wrappers pass the color and gender to overlay 1."""
    setup = addresses["data_ov013_02154104"]
    for field, colors, caller, target in (
        (0, "gFacePartColors", "func_ov013_02151688", "func_ov001_02143f78"),
        (2, "gThirdPartColors", "func_ov013_021516e4", "func_ov001_02144218"),
    ):
        base = addresses[colors]
        original = struct.unpack("<26H", cpu.mem_read(base, 52))
        # Some consecutive entries have the same color. Distinguish every index in RAM.
        probes = tuple(0x8120 + field * 32 + i for i in range(26))
        for values in (original, probes):
            cpu.mem_write(base, struct.pack("<26H", *values))
            for gender in (0, 1):
                cpu.mem_write(setup + 0x2C, struct.pack("<I", 0xCAFE0000 | gender))
                for index in range(14):
                    color = values[13 * gender + index - 1] if index else 0x4210
                    for override in ((0, 7) if field == 0 else (0,)):
                        cpu.mem_write(BUFFER, bytes(16))
                        cpu.mem_write(BUFFER + field, bytes((index, 0xA5)))
                        cpu.mem_write(BUFFER + 12, struct.pack("<I", override))
                        cpu.reg_write(UC_ARM_REG_R0, BUFFER)
                        cpu.reg_write(UC_ARM_REG_SP, STACK)
                        cpu.emu_start(addresses[caller], addresses[target], count=200)
                        check("preview target", cpu.reg_read(UC_ARM_REG_PC), addresses[target])
                        check("preview state", cpu.reg_read(UC_ARM_REG_R0), addresses["data_ov001_0214c2c8"])
                        expected = values[13 * gender + override - 1] if override else color
                        check("preview BGR555", cpu.reg_read(UC_ARM_REG_R1), expected & 0x7FFF)
                        check("preview gender", cpu.reg_read(UC_ARM_REG_R2), gender << 20)
        cpu.mem_write(base, struct.pack("<26H", *original))


def lp_shades(color):
    def ramp(channel):
        half = (31 - channel) // 2
        return [channel * i // 5 for i in range(6)] + [channel + half // 2, channel + half]

    channels = [ramp((color >> shift) & 31) for shift in (0, 5, 10)]
    return struct.pack("<8H", *(r | g << 5 | b << 10 for r, g, b in zip(*channels)))


def check_lp_bar(cpu, addresses, bar):
    source = BUFFER + 0x1000
    temp = BUFFER + 0x2000
    guard = b"\xA5" * 16
    if bar[:4] != b"NTBG" or bar[16:20] != b"PALT" or bar[440:444] != b"OBJD":
        raise SystemExit("unexpected LP bar blocks")
    check("LP bar colors", struct.unpack_from("<H", bar, 24)[0], 206)
    if not 28 + 0x1C0 <= len(bar) <= temp - source - 16:
        raise SystemExit("LP bar size outside replay buffer")
    cpu.mem_write(source, bar)
    events = []

    def intercept(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        if name in ("File_Load", "Heap_Alloc"):
            check("LP alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("LP heap", uc.reg_read(UC_ARM_REG_R2), 0)
            if name == "File_Load":
                path = bytes(uc.mem_read(arg, 64)).split(b"\0")[0]
                if path != b"/Duel2D/MOBJ/LP_Bar.LZ5bg":
                    raise SystemExit(f"LP bar path {path!r}")
                uc.reg_write(UC_ARM_REG_R0, source)
            else:
                check("LP ramp allocation", arg, 16)
                uc.mem_write(temp - 16, guard * 3)
                uc.reg_write(UC_ARM_REG_R0, temp)
        elif name == "Heap_Free":
            check("LP ramp release", arg, temp)
            if uc.mem_read(temp - 16, 48) != guard + ramps.pop(0) + guard:
                raise SystemExit("LP ramp or bounds differ")
        else:
            check("LP file release", arg, source)
        events.append(name)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("File_Load", "File_Free", "Heap_Alloc", "Heap_Free"):
        cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=addresses[name], end=addresses[name])

    # Sweep every channel independently, then cover mixed input and both values of bit 15.
    colors = [value << shift for shift in (0, 5, 10) for value in range(32)]
    for color in colors + [0x4210, 0x7FFF, 0x8000, 0xA9B2]:
        cpu.mem_write(temp - 16, guard * 3)
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, STOP)
        cpu.reg_write(UC_ARM_REG_R0, temp)
        cpu.reg_write(UC_ARM_REG_R1, color)
        cpu.emu_start(addresses["Duelist_BuildLpBarGradient"] | 1, STOP, count=5000)
        check("LP ramp return", cpu.reg_read(UC_ARM_REG_PC), STOP)
        if cpu.mem_read(temp - 16, 48) != guard + lp_shades(color) + guard:
            raise SystemExit(f"LP gradient mismatch for {color:#x}")

    for other in (0x1234, NPC | 55):
        cpu.mem_write(addresses["gSaveProfile"] + 0x54, struct.pack("<IHH", 39, 0xA9B2, 0x1234))
        cpu.mem_write(addresses["data_020b8fd8"] + 0x34, struct.pack("<IHH", other, 0x7E10, 0x7890))
        for first in (0, 1, 2, NPC | 1):
            for second in (None, 0, 1, 2, NPC | 1):
                events.clear()
                ramps = []
                # The 0x1C0-byte copy includes the first 36 bytes of OBJD.
                expected = bytearray(bar[28:28 + 0x1C0] + guard)
                for slot, player in enumerate((first, second)):
                    if player is None or player & NPC or (player == 2 and other & NPC):
                        continue
                    ramps.append(lp_shades(0x7E10 if player == 2 else 0xA9B2))
                    offset = 0x1A0 + slot * 32
                    expected[offset:offset + 16] = ramps[-1]
                calls = ["File_Load", *(["Heap_Alloc", "Heap_Free"] * len(ramps)), "File_Free"]
                image = guard + expected + guard
                cpu.mem_write(BUFFER - 16, b"\xA5" * len(image))
                cpu.reg_write(UC_ARM_REG_SP, STACK)
                cpu.reg_write(UC_ARM_REG_LR, STOP)
                cpu.reg_write(UC_ARM_REG_R1, BUFFER)
                cpu.reg_write(UC_ARM_REG_R2, first)
                cpu.reg_write(UC_ARM_REG_R3, second or 0)
                caller = "func_ov021_02159330" if second is None else "func_ov021_02159440"
                cpu.emu_start(addresses[caller], STOP, count=20000)
                check("LP bar exit", cpu.reg_read(UC_ARM_REG_PC), STOP)
                check("LP bar stack", cpu.reg_read(UC_ARM_REG_SP), STACK)
                if ramps or events != calls or cpu.mem_read(BUFFER - 16, len(image)) != image:
                    raise SystemExit(f"LP bar mismatch for {first}, {second}, {other:#x}: {events}")
