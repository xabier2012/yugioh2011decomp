"""Run New Game setup and the country selector on a copy of the title handoff."""

import struct

from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc, UcError
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_SP,
)

# One row per row of flags on the touch screen.
COUNTRIES = [
    code
    for row in (
        "ARG AUS AUT BEL BRA CAN CHL",
        "CYP DNK EST FIN FRA DEU GRC",
        "HKG HUN IRL ITA JPN KOR LVA",
        "LUX MYS MLT MEX NZL NOR PHL",
        "POL PRT SGP SVN ZAF ESP SWE",
        "CHE TWN CZE NLD SVK GBR USA",
    )
    for code in row.split()
]
GRAPHICS = [
    ("/charamake/cmakebg_up.lz5bg", 3),
    ("/charamake/cmakebg_under.lz5bg", 8),
    ("/charamake/flag_bg.lz5bg", 7),
    ("/common/mojiwaku.lz5bg", 2),
    ("/common/touch_obj.lz5bg", 4),
    ("/charamake/flag_obj.lz5bg", 9),
    ("/charamake/kuniname_obj.lz5bg", 9),
]
FOLLOW_UP = ("func_ov013_02151cf8", "func_ov013_02152448", "func_ov013_021529a8")
STUBS = (
    *FOLLOW_UP,
    "func_02017708",
    "func_02034df4",
    "Card_InitFiles",
    "Card_LoadAll",
    "Display_AllocBuffers",
    "func_02015a28",
    "func_02003344",
    "func_020031ac",
    "func_02003468",
    "func_02003368",
    "File_Load",
    "Display_LoadGraphics",
    "File_Free",
    "func_0201d094",
    "func_0201d8cc",
    "func_0201d09c",
    "func_ov013_021531bc",
    "func_02003438",
    "func_02007418",
    "func_02006e44",
    "func_ov013_0214d0e4",
    "Display_FlushSprites",
    "Display_ClearSprites",
    "func_02034b80",
    "func_0203e328",
    "func_0204038c",
    "Display_FreeBuffer",
)


def check_country(title: Uc, addresses: dict[str, int], members: set[str]) -> None:
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, bytes(title.mem_read(0x02000000, 0x400000)))
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_map(0x06600000, 0x10000)
    cpu.mem_map(0x06800000, 0xA4000)
    cpu.mem_map(0x07000000, 0x1000)
    current = addresses["gGameState"]
    setup = addresses["data_ov013_02154104"]
    selector = addresses["data_ov013_021d4180"]
    profile = addresses["gSaveProfile"]
    name_buffer = addresses["data_ov013_02154110"]
    keys = addresses["gDuelSetup"]
    touch = addresses["data_020b6a30"]

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def path(ptr):
        value = bytes(cpu.mem_read(ptr, 64)).split(b"\0", 1)[0].decode("ascii").lower()
        if value not in members:
            raise SystemExit(f"missing country resource {value}")
        return value

    def invoke(entry, expected):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
        try:
            cpu.emu_start(entry, 0x023F8000, count=350000)
        except UcError as error:
            raise SystemExit(
                f"country selector at {cpu.reg_read(UC_ARM_REG_PC):#x}, LR {cpu.reg_read(UC_ARM_REG_LR):#x}: {error}"
            ) from error
        check("country return", cpu.reg_read(UC_ARM_REG_PC), 0x023F8000)
        check("setup result", cpu.reg_read(UC_ARM_REG_R0), expected)

    def frame():
        invoke(word(current), 0)
        check("pending overlay", word(addresses["gOverlayState"] + 32), 0)

    files = {}
    graphics = []
    released = []
    cursors = []
    labels = []
    cues = []
    freed = []
    cards = []
    languages = []
    prompts = []
    stages = []

    def hook(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name in FOLLOW_UP:
            stages.append(name)
            result = 1
        elif name == "Card_InitFiles":
            check("card file state", arg, addresses["data_ov013_0215413c"])
        elif name == "Card_LoadAll":
            cards.append(arg)
        elif name == "func_02003468":
            languages.append(arg)
        elif name == "func_ov013_021531bc":
            prompts.append((arg, word(uc.reg_read(UC_ARM_REG_SP) + 4)))
        elif name == "File_Load":
            check("file alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            result = 0x02310000 + 4 * len(files)
            files[result] = path(arg)
        elif name == "Display_LoadGraphics":
            graphics.append((files[word(arg)], word(arg + 0x14) & 15))
        elif name == "File_Free":
            released.append(files[arg])
        elif name == "func_0201d8cc":
            paths = word(uc.reg_read(UC_ARM_REG_SP) + 8)
            cursors.extend(path(word(paths + i * 4)) for i in range(4))
        elif name == "func_02007418":
            check("country text size", uc.reg_read(UC_ARM_REG_R1), 12)
            labels.append(bytes(uc.mem_read(arg, 4)))
        elif name == "func_02034b80":
            cues.append(arg)
        elif name == "Display_FreeBuffer":
            freed.append(arg)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in STUBS:
        cpu.hook_add(
            UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name]
        )

    def start(language, text):
        store(setup, 0)
        store(profile + 0x2438, 0xFFFFF8FF | language << 8)
        cpu.mem_write(profile + 12, bytes([0xF8 | text]) + b"Test\0")
        cpu.mem_write(name_buffer, b"\xa5" * 32)
        buffers = [
            (selector, 40),
            (addresses["data_ov013_021d41a8"], 40),
            (addresses["data_ov013_021d42e4"], 168),
        ]
        for ptr, length in buffers:
            cpu.mem_write(ptr, b"\xa5" * length)
        cards.clear()
        frame()
        check("setup stage", word(setup), 1)
        check("setup defaults", word(setup + 0x30), 0x1FFFF)
        check("setup flag", word(setup + 0x34), 1)
        expected = (
            b"Test\0" + b"\xa5" * 27 if bool(language) == bool(text) else bytes(32)
        )
        if cpu.mem_read(name_buffer, 32) != expected or cards != [language]:
            raise SystemExit(
                f"setup profile mismatch for {language=}, {text=}, {cards=}"
            )
        for ptr, length in buffers:
            if any(cpu.mem_read(ptr, length)):
                raise SystemExit(f"setup buffer at {ptr:#x} not cleared")
        check(
            "name pointer", word(addresses["data_ov001_0214c3d4"] + 0x98), name_buffer
        )
        check("name parameter", word(addresses["data_ov001_0214c3d4"] + 8), 5)
        scratch = addresses["data_ov001_0214c3b4"]
        check("scratch pointer", word(scratch + 8), addresses["data_ov013_02154180"])
        check("scratch size", word(scratch + 12), 0x80000)

    def cursor(index):
        check("country index", word(selector + 8), index)
        check(
            "country display index", word(addresses["data_ov013_021d42c0"] + 12), index
        )
        if labels != [COUNTRIES[index].encode() + b"\0"]:
            raise SystemExit(f"country {index} requested {labels}")
        labels.clear()
        eligible = COUNTRIES[index] in {
            "FRA",
            "DEU",
            "ITA",
            "JPN",
            "KOR",
            "ESP",
            "GBR",
            "USA",
        }
        invoke(addresses["func_ov013_02151b64"], int(eligible))

    def initialize(region, expected):
        store(current + 0x30, region)
        language = (word(profile + 0x2438) >> 8) & 7
        cards.clear()
        languages.clear()
        prompts.clear()
        files.clear()
        graphics.clear()
        released.clear()
        cursors.clear()
        frame()
        check("selector update", word(selector), 1)
        cursor(expected)
        if cards != [language] or languages != (
            [6, 1, 6] if language == 6 else [language]
        ):
            raise SystemExit(
                f"country language mismatch: {language=}, {cards=}, {languages=}"
            )
        if prompts != [(0x6AB, 1 if language == 4 else 2)]:
            raise SystemExit(f"country prompt mismatch: {language=}, {prompts=}")
        if graphics != GRAPHICS or released != [
            p for i, (p, _) in enumerate(GRAPHICS) if i != 3
        ]:
            raise SystemExit(f"country graphics mismatch: {graphics}, {released}")
        if cursors != [
            "/menucommon/select_cursor01.lz" + ext
            for ext in ("ncer", "nanr", "ncgr", "nclr")
        ]:
            raise SystemExit(f"country cursor mismatch: {cursors}")
        check("main planes", word(0x04000000) & 0x1F00, 0x1D00)
        check("sub planes", word(0x04001000) & 0x1F00, 0x1C00)

    for language in range(8):
        for text in range(8):
            start(language, text)
        initialize(2, (18, 40, 12, 11, 17, 33, 18, 18)[language])
    for region, expected in ((0, 18), (3, 19)):
        start(1, 1)
        initialize(region, expected)

    def point(x, y, release=False):
        store(keys + 0x50, 0)
        store(touch + 0x24, int(not release))
        store(touch + 0x30, int(release))
        ptr = touch + (0x18 if release else 0)
        store(ptr, x)
        store(ptr + 4, y)
        frame()

    for stylus in (False, True):
        start(5, 5)
        initialize(1, 41)
        cpu.mem_write(touch, bytes(0x34))
        store(keys + 0x54, 0)
        cues.clear()
        freed.clear()
        for _ in range(16):
            frame()
        check("selector ready", word(selector), 0x10001)
        for display in (0x0400006C, 0x0400106C):
            check("fade in", word(display) & 0xFFFF, 0)
        if stylus:
            for x, y in ((3, 4), (36, 4), (4, 3), (4, 28)):
                point(x, y)
                point(x, y, True)
                check("outside flags", word(selector + 8), 41)
                check("outside release", word(selector), 0x10001)
            for index in range(42):
                x, y = 4 + 36 * (index % 7), 4 + 28 * (index // 7)
                point(x, y)
                cursor(index)
            # Release on the last pixel of a different flag.
            index = 0
            point(35, 27, True)
            moves = 42
        else:
            store(keys + 0x50, 1 << 16)
            index = 41
            moves = 0
            for key, delta, count in (
                (16, 1, 42),
                (32, -1, 42),
                (128, 7, 6),
                (64, -7, 7),
            ):
                for _ in range(count):
                    store(keys + 0x54, key << 16)
                    frame()
                    index = (index + delta) % 42
                    cursor(index)
                    moves += 1
            store(keys + 0x54, 1)
            frame()
        check("confirmed", word(selector), 0x20001)
        check("confirmed country", word(selector + 8), index)
        if cues != [0x49] * moves + [0x4A]:
            raise SystemExit(f"country cues: {cues}")
        for i in range(1, 33):
            frame()
            check("blink", word(selector + 16), (i >> 2) & 1)
        check("fading out", word(selector), 0x30001)
        for _ in range(16):
            frame()
        for display in (0x0400006C, 0x0400106C):
            check("fade out", word(display) & 0xFFFF, 0x8010)
        check("selector cleanup", word(selector), 2)
        frame()
        check("selector terminator", word(selector), 3)
        check("saved country", word(setup + 0x30), 0x10000 | index)
        for display in (0x04000000, 0x04001000):
            check("hidden planes", word(display) & 0x1F00, 0)
        if freed != [2, 1]:
            raise SystemExit(f"country buffers released: {freed}")
        frame()
        check("next setup stage", word(setup), 2)
        # Stage 2 tests the displayed code. The synthetic release on ARG
        # leaves USA displayed, while the D-pad route finishes on SWE.
        stages.clear()
        if stylus:
            for step in range(1, 4):
                frame()
                check(
                    "follow-up step",
                    word(addresses["data_ov013_021d42e4"] + 0x58),
                    step,
                )
                check("follow-up stage", word(setup), 2)
        frame()
        check("follow-up exit", word(setup), 3)
        if stages != (list(FOLLOW_UP) if stylus else []):
            raise SystemExit(f"country follow-up calls: {stages}")
        # Re-enter the selector with a different default and the previous choice.
        store(setup, 1)
        store(selector, 0)
        initialize(2, index)
