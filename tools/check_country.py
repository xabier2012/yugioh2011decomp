"""Run all eight New Game stages through the request for overlay 18."""

import struct

from card_text import LANGUAGES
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
# Temporary language and row count including the unspecified choice.
REGIONS = {
    "FRA": (3, 27),
    "DEU": (2, 17),
    "ITA": (4, 21),
    "JPN": (0, 48),
    "KOR": (6, 17),
    "ESP": (5, 19),
    "GBR": (1, 11),
    "USA": (1, 51),
}
STUBS = (
    "Font_LoadMask",
    "func_ov001_02147764",
    "func_ov001_02146d54",
    "func_ov001_02148850",
    "Display_DrawCell",
    "Display_FreeCellResources",
    "func_02032894",
    "func_020358b8",
    "func_0203641c",
    "func_02033b5c",
    "GameText_Free",
    "Card_FreeAll",
    "Heap_FreeTransitionGroups",
    "Save_CommitProfile",
    "func_02034df4",
    "Card_InitFiles",
    "Card_LoadAll",
    "Display_AllocBuffers",
    "Display_AllocSprite",
    "Touch_Init",
    "Font_Reset",
    "Font_LoadInto",
    "Font_SetLanguage",
    "TextPage_SetPageColors",
    "func_ov001_02143f78",
    "func_ov001_02144218",
    "func_ov001_021436d4",
    "func_ov001_02143234",
    "func_ov013_0214fbc4",
    "File_Load",
    "Display_LoadGraphics",
    "File_Free",
    "func_0201d094",
    "Display_LoadCellResources",
    "Display_SetCellAnimationActive",
    "func_ov013_021531bc",
    "TextPage_Init",
    "TextPage_FillTilemap",
    "TextPage_SetTilemapPalette",
    "TextPage_DrawOutlined",
    "NNS_G2dTickCellAnimation",
    "Display_DrawCellAnimation",
    "Text_MeasureWidth",
    "TextPage_Draw",
    "func_ov013_0214d0e4",
    "Display_FlushSprites",
    "Display_ClearSprites",
    "func_02034b80",
    "NNS_G2dGetAnimSequenceByIdx",
    "NNS_G2dSetCellAnimationSequence",
    "Display_FreeBuffer",
)


def gradient(start, end):
    """Interpolate RGB555 channels in sixteenths, with explicit endpoints."""
    colors = [start]
    for i in range(1, 15):
        color = 0
        for shift in (0, 5, 10):
            a, b = (start >> shift) & 31, (end >> shift) & 31
            color |= ((a * (16 - i) + b * i + 8) // 16) << shift
        colors.append(color)
    return struct.pack("<16H", *colors, end)


def check_country(
    title: Uc,
    addresses: dict[str, int],
    members: set[str],
    messages: dict[str, bytes],
    name_files: dict[str, bytes],
    scan_filters: bool = False,
) -> bytes:
    """Run all setup routes and return RAM at the button route's request."""
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x02000000, 0x400000)
    cpu.mem_write(0x02000000, bytes(title.mem_read(0x02000000, 0x400000)))
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_map(0x06200000, 0x20000)
    cpu.mem_map(0x06600000, 0x10000)
    cpu.mem_map(0x06800000, 0xA4000)
    cpu.mem_map(0x07000000, 0x1000)
    current = addresses["gGameState"]
    setup = addresses["data_ov013_02154104"]
    selector = addresses["data_ov013_021d4180"]
    gender = addresses["data_ov013_021d41a8"]
    region_list = addresses["data_ov013_021d42c0"]
    region_state = addresses["data_ov013_021d42e4"]
    scroll = addresses["data_ov001_0214c22c"]
    card_files = addresses["data_ov013_0215413c"]
    profile = addresses["gSaveProfile"]
    name_buffer = addresses["data_ov013_02154110"]
    keys = addresses["gDuelSetup"]
    touch = addresses["gTouch"]
    buffers = ((selector, 40), (gender, 40), (region_state, 168))
    dialog = addresses["data_ov013_021d41dc"]
    menu = addresses["data_ov013_021d4224"]
    parts_state = addresses["data_ov013_021d42b0"]

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def path(ptr):
        value = bytes(cpu.mem_read(ptr, 64)).split(b"\0", 1)[0].decode("ascii").lower()
        if "#" in value:
            value = value.replace("#", LANGUAGES[(word(profile + 0x2438) >> 8) & 7])
        if value not in members and value not in name_files:
            raise SystemExit(f"missing setup resource {value}")
        return value

    def invoke(entry, expected=None):
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
        try:
            cpu.emu_start(entry, 0x023F8000, count=350000)
        except UcError as error:
            raise SystemExit(
                f"New Game at {cpu.reg_read(UC_ARM_REG_PC):#x}, LR {cpu.reg_read(UC_ARM_REG_LR):#x}: {error}"
            ) from error
        check("setup return", cpu.reg_read(UC_ARM_REG_PC), 0x023F8000)
        if expected is not None:
            check("setup result", cpu.reg_read(UC_ARM_REG_R0), expected)

    def frame():
        invoke(word(current), 0)
        check("pending overlay", word(addresses["gOverlayState"] + 32), 0)

    files = {}
    graphics = []
    released = []
    cursors = []
    labels = []
    name_glyphs = []
    cues = []
    freed = []
    cards = []
    languages = []
    prompts = []
    rows = []
    cleanup = []
    palettes = []
    game_index = 0x02320000
    game_text = 0x02330000

    def hook(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        result = 0
        if name == "Card_InitFiles":
            check("card file state", arg, card_files)
            return  # Let Card_InitFiles register and clear the table.
        elif name == "Card_LoadAll":
            cards.append(arg)
            if word(setup) in (2, 5):
                # Supply the in-memory path of GameText_Get from this build's PAC.
                suffix = LANGUAGES[arg]
                index = messages[f"game_indx_{suffix}.bin"]
                text = messages[f"game_text_{suffix}.bin"]
                if len(index) > game_text - game_index or len(text) > 0x80000:
                    raise SystemExit("GAME tables exceed test workspace")
                uc.mem_write(game_index, index)
                uc.mem_write(game_text, text)
                store(card_files + 0x1C, game_index)
                store(card_files + 0x20, game_text)
        elif name == "Display_AllocSprite":
            # Display buffers are stubbed. Supply one reusable sprite slot.
            if word(setup) == 6:
                check("dialog sprite display", arg, 2)
            elif word(setup) != 3:
                check("region sprite display", arg, 1)
            result = 0x02311000
        elif name == "Font_SetLanguage":
            languages.append(arg)
        elif name == "func_ov013_021531bc":
            prompts.append((arg, word(uc.reg_read(UC_ARM_REG_SP) + 4)))
        elif name == "File_Load":
            check("file alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            resource = path(arg)
            result = 0x02310000 + 4 * len(files)
            if resource in name_files:
                data = name_files[resource]
                # GAME text ends at 0x023B0000. Reserve separate 64 KiB slots
                # for variable-length filter data and its index.
                if len(data) > 0x10000:
                    raise SystemExit(f"{resource} exceeds test workspace")
                result = 0x023B0000 if "_text_" in resource else 0x023C0000
                uc.mem_write(result, data)
            files[result] = resource
        elif name == "Display_LoadGraphics":
            graphics.append((files[word(arg)], word(arg + 0x14) & 15))
        elif name == "File_Free":
            released.append(files[arg])
        elif name == "Display_LoadCellResources":
            if word(setup) == 3:
                # The draw routine reads a cursor descriptor through this slot.
                store(gender + 0x1C, 0x02311800)
                store(0x02311830, 0x02311900)
                store(gender + 0x20, 1)
            paths = word(uc.reg_read(UC_ARM_REG_SP) + 8)
            cursors.extend(path(word(paths + i * 4)) for i in range(4))
        elif name == "Text_MeasureWidth":
            check("setup text size", uc.reg_read(UC_ARM_REG_R1), 12)
            if word(setup) == 4:
                name_glyphs.append(uc.mem_read(arg, 1)[0])
                result = 6  # Synthetic width for the name editor.
            elif word(setup) == 2:
                rows.append(arg)
            else:
                labels.append(bytes(uc.mem_read(arg, 4)))
        elif name == "func_02034b80":
            cues.append(arg)
        elif name == "Display_FreeBuffer":
            freed.append(arg)
        elif name == "Save_CommitProfile":
            raise SystemExit("unexpected backup write in the New Game route")
        elif name in ("GameText_Free", "Card_FreeAll", "Heap_FreeTransitionGroups"):
            cleanup.append(name)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in STUBS:
        cpu.hook_add(
            UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name]
        )

    def before_menu(uc, pc, size, data):
        # The menu replaces this palette in the same frame.
        palettes.append(bytes(uc.mem_read(0x05000400, 32)))

    entry = addresses["func_ov013_0214fad0"]
    cpu.hook_add(UC_HOOK_CODE, before_menu, begin=entry, end=entry)

    def start(language, text):
        store(setup, 0)
        store(profile + 0x2438, 0xFFFFF8FF | language << 8)
        cpu.mem_write(profile + 12, bytes([0xF8 | text]) + b"Test\0")
        cpu.mem_write(name_buffer, b"\xa5" * 32)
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
        check("country display index", word(region_list + 12), index)
        if labels != [COUNTRIES[index].encode() + b"\0"]:
            raise SystemExit(f"country {index} requested {labels}")
        labels.clear()
        eligible = COUNTRIES[index] in REGIONS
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

    def select_region(code, stylus):
        language, count = REGIONS[code]
        settings = word(profile + 0x2438)
        original = (settings >> 8) & 7
        store(profile + 0x2C, 0xA5A5FFFF)
        cpu.mem_write(touch, bytes(0x34))
        store(keys + 0x54, 0)
        cards.clear()
        languages.clear()
        prompts.clear()
        graphics.clear()
        released.clear()
        cursors.clear()
        freed.clear()
        cues.clear()
        frame()
        check("region update", word(region_state + 0x58), 1)
        check("region count", word(region_list + 4), count)
        check("last page", word(region_list + 8), count - 6)
        check("scroll limit", word(scroll + 12), count - 6)
        check("page size", word(scroll + 16), 6)
        check(
            "temporary language",
            word(profile + 0x2438),
            settings & ~0x700 | language << 8,
        )
        if (
            cards != [original, language]
            or languages != [language]
            or prompts != [(0x6D6, 2)]
        ):
            raise SystemExit(f"{code} region setup: {cards}, {languages}, {prompts}")
        expected = [GRAPHICS[0], ("/charamake/chiikibg_under.lz5bg", 8), *GRAPHICS[3:5]]
        if graphics != expected or released != [
            p for p, target in expected if target != 2
        ]:
            raise SystemExit(f"{code} region graphics: {graphics}, {released}")
        if cursors != [
            base + ext
            for base in ("/charamake/chiikiobj.lz", "/menucommon/select_cursor02.lz")
            for ext in ("ncer", "nanr", "ncgr", "nclr")
        ]:
            raise SystemExit(f"{code} region cursor: {cursors}")
        for display in (0x04000000, 0x04001000):
            check("region planes", word(display) & 0x1F00, 0x1D00)

        def page(top):
            check("region page", word(region_list + 0x1C), top)
            check("scroll position", word(scroll + 8), top)
            # GBR follows the 50 US states in the English table.
            base = 0x173E if code == "GBR" else 0x170C
            ids = [base + i if i else 0x1749 for i in range(top, top + 6)]
            expected = [game_text + word(game_index + 4 * i) for i in ids]
            if rows != expected:
                raise SystemExit(f"{code} page {top}: {rows}, expected {expected}")
            rows.clear()

        page(0)
        for _ in range(16):
            frame()
        check("region ready", word(region_state + 0x58), 0x10001)
        if stylus:
            for x, y in ((11, 28), (224, 28), (12, 27), (12, 42)):
                point(x, y)
                point(x, y, True)
                check("outside region", word(region_state + 0x58), 0x10001)
            for i in range(6):
                point(12, 28 + i * 24)
                check("region row", word(region_list + 0x18), i)
            point(223, 161, True)
            cpu.mem_write(touch, bytes(0x34))
            choice = 5
            moves = 5
        else:
            store(keys + 0x50, 1 << 16)
            moves = 0
            top = 0
            for key, delta in ((16, 6), (32, -6)):
                while True:
                    store(keys + 0x54, key << 16)
                    frame()
                    new_top = min(count - 6, max(0, top + delta))
                    if new_top == top:
                        break
                    top = new_top
                    page(top)
                    moves += 1
            for i in range(count):
                store(keys + 0x54, 128 << 16)
                frame()
                check("region row", word(region_list + 0x18), min(i + 1, 5))
                if 5 <= i < count - 1:
                    page(i - 4)
            choice = count - 1
            moves += choice
            for i in range(6):
                store(keys + 0x54, 64 << 16)
                frame()
                check("region row up", word(region_list + 0x18), max(4 - i, 0))
            page(count - 7)
            for _ in range(6):
                store(keys + 0x54, 128 << 16)
                frame()
            page(count - 6)
            moves += 12
            store(keys + 0x54, 1)
            frame()
            store(keys + 0x54, 0)
            # A delays the blink. A valid touch release enters it immediately.
            for _ in range(29):
                frame()
        check("region confirmed", word(region_state + 0x58), 0x20001)
        check("region before blink", word(profile + 0x2C), 0xA5A5FFFF)
        if rows or cues != [0x49] * moves + [0x4A]:
            raise SystemExit(f"{code} unexpected redraws or cues: {rows}, {cues}")
        for i in range(1, 33):
            frame()
            check("region choice", word(profile + 0x2C), 0xA5A50000 | choice)
            check("region blink", word(region_state + 0x68), (i >> 2) & 1)
        check("region fading out", word(region_state + 0x58), 0x30001)
        for _ in range(16):
            frame()
        check("region cleanup", word(region_state + 0x58), 2)
        frame()
        check("region terminator", word(region_state + 0x58), 3)
        check("language restored", word(profile + 0x2438), settings)
        check("setup still active", word(setup), 2)
        for display in (0x04000000, 0x04001000):
            check("region hidden", word(display) & 0x1F00, 0)
        if freed != [2, 1] or cards != [original, language, original]:
            raise SystemExit(f"{code} region cleanup: {freed}, {cards}")

    def select_gender(stylus, initial, parts):
        # The two +0x2C halfwords belong to separate structures.
        region = word(profile + 0x2C)
        store(setup + 0x2C, 0xCAFE0000 | initial)
        store(profile + 0x54, parts[0] | parts[1] << 10)
        cpu.mem_write(profile + 0x58, b"\xa5" * 36)
        cpu.mem_write(touch, bytes(0x34))
        store(keys + 0x54, 0)
        for log in (cards, languages, prompts, graphics, released, cursors, freed, cues):
            log.clear()
        frame()
        check("gender update", word(gender), 1)
        check("initial gender", word(gender + 8), initial)
        if cards != [5] or languages != [5] or prompts != [(0x6AA, 2)]:
            raise SystemExit(f"gender setup: {cards}, {languages}, {prompts}")
        expected = [
            *GRAPHICS[:2], GRAPHICS[3], ("/charamake/genderbutton.lz5bg", 9), GRAPHICS[4]
        ]
        if graphics != expected or released != [p for p, target in expected if target != 2]:
            raise SystemExit(f"gender graphics: {graphics}, {released}")
        if cursors != [
            "/menucommon/select_cursor03.lz" + ext
            for ext in ("ncer", "nanr", "ncgr", "nclr")
        ]:
            raise SystemExit(f"gender cursor: {cursors}")
        check("gender main planes", word(0x04000000) & 0x1F00, 0x1D00)
        check("gender sub planes", word(0x04001000) & 0x1F00, 0x1800)
        for _ in range(16):
            frame()
        check("gender ready", word(gender), 0x10001)
        choice = 1 - initial
        if stylus:
            for x in (56, 158):
                for px, py in ((x - 1, 76), (x + 40, 76), (x, 75), (x, 116)):
                    point(px, py)
                    point(px, py, True)
                    check("outside gender buttons", word(gender), 0x10001)
                    check("unchanged gender", word(gender + 8), initial)
            x = (56, 158)[choice]
            point(x, 76)
            check("gender highlight", word(gender + 8), choice)
            point(x + 39, 115, True)
            moves = 1
        else:
            store(keys + 0x50, 1 << 16)
            for key, selected in ((16, choice), (32, initial), (32, choice)):
                store(keys + 0x54, key << 16)
                frame()
                check("gender toggle", word(gender + 8), selected)
            store(keys + 0x54, 1)
            frame()
            moves = 3
        check("gender confirmed", word(gender), 0x20001)
        if cues != [0x49] * moves + [0x4A]:
            raise SystemExit(f"gender cues: {cues}")
        cpu.mem_write(touch, bytes(0x34))
        store(keys + 0x54, 0)
        for i in range(1, 33):
            frame()
            check("gender blink", word(gender + 16), (i >> 2) & 1)
        check("gender fading out", word(gender), 0x30001)
        for _ in range(16):
            frame()
        check("gender cleanup", word(gender), 2)
        check("uncommitted choice", word(setup + 0x2C), 0xCAFE0000 | initial)
        check("uncommitted colors", word(profile + 0x58), 0xA5A5A5A5)
        frame()
        check("gender terminator", word(gender), 3)
        check("gender saved", word(setup + 0x2C), 0xCAFE0000 | choice)
        check("region retained", word(profile + 0x2C), region)
        if freed != [2, 1]:
            raise SystemExit(f"gender buffer release: {freed}")
        for display in (0x04000000, 0x04001000):
            check("gender planes hidden", word(display) & 0x1F00, 0)
        for offset, table, part in (
            (0x58, "gFacePartColors", parts[0]),
            (0x5A, "gThirdPartColors", parts[1]),
        ):
            color = 0x4210
            if part:
                color = word(addresses[table] + 2 * (13 * choice + part - 1)) & 0xFFFF
            check("profile color", word(profile + offset) & 0xFFFF, color)
        value = 0x44 if choice else 6
        if cpu.mem_read(profile + 0x5C, 29) != bytes([value]) * 29:
            raise SystemExit("gender profile defaults mismatch")
        if cpu.mem_read(profile + 0x79, 3) != b"\xa5" * 3:
            raise SystemExit("gender defaults crossed their boundary")
        frame()
        check("gender exit", word(setup), 4)

    def check_filter(editor):
        # The Japanese table has a final entry where the E table has an end offset.
        settings = word(profile + 0x2438)
        for suffix, language, count in (("e", 5, 1446), ("j", 0, 555)):
            text = f"/bin/bw_text_{suffix}.bin"
            index = f"/bin/bw_indx_{suffix}.bin"
            offsets = [offset for offset, in struct.iter_unpack("<H", name_files[index])]
            if suffix == "e":
                check("filter end offset", offsets.pop(), len(name_files[text]))
            check(f"filter {suffix} count", len(offsets), count)
            store(profile + 0x2438, settings & ~0x700 | language << 8)
            accepted = []
            skipped = []
            for entry in range(count) if scan_filters else (0, count - 1):
                sample = name_files[text][offsets[entry]:].split(b"\0", 1)[0]
                if suffix == "e":
                    sample = sample.upper()
                # The validator normalizes into a 32-byte stack buffer.
                if scan_filters and len(sample) >= 32:
                    skipped.append(entry)
                    continue
                if not 0 < len(sample) < 32:
                    raise SystemExit(f"invalid {suffix} filter entry {entry}")
                released.clear()
                cpu.mem_write(0x0231A000, sample + b"\0")
                cpu.reg_write(UC_ARM_REG_R0, editor)
                cpu.reg_write(UC_ARM_REG_R1, 0x0231A000)
                invoke(addresses["func_ov001_0214919c"])
                result = cpu.reg_read(UC_ARM_REG_R0)
                if result not in (0, 1):
                    raise SystemExit(f"filter {suffix} entry {entry} returned {result}")
                if result:
                    accepted.append(entry)
                # A Japanese miss can trigger additional searches in both tables.
                if not scan_filters and (result or released != [text, index]):
                    raise SystemExit(f"filter {suffix} entry {entry}: {released}")
            if scan_filters:
                blocked = count - len(accepted) - len(skipped)
                print(f"filter {suffix}: {blocked}/{count} blocked, accepted indices {accepted}, skipped {skipped}")
        store(profile + 0x2438, settings)

    def edit_name(probe_filter):
        scratch = addresses["data_ov001_0214c3b4"]
        editor = addresses["data_ov001_0214c3d4"]
        name_glyphs.clear()
        freed.clear()
        released.clear()
        graphics.clear()
        files.clear()
        frame()
        check("name update", word(scratch), 1)
        check("name pointer", word(editor + 0x98), name_buffer)
        check("initial name length", word(editor + 0x28) & 0xFFFF, 4)
        if cpu.mem_read(editor + 0x9C, 5) != b"Test\0" or bytes(name_glyphs) != b"Test":
            raise SystemExit("name initialization lost the profile text")
        if probe_filter:
            check_filter(editor)
        released.clear()
        for _ in range(16):
            frame()
        check("name ready", word(editor), 1)
        store(keys + 0x50, 1 << 16)
        store(keys + 0x54, 2)  # B deletes the last character.
        frame()
        if cpu.mem_read(editor + 0x9C, 4) != b"Tes\0":
            raise SystemExit("name deletion failed")
        store(keys + 0x54, 8)  # Start selects the confirmation button.
        frame()
        check("name button row", word(editor + 0x18), 1)
        check("name confirm button", word(editor + 0x1C), 3)
        store(keys + 0x54, 1)
        frame()
        store(keys + 0x54, 0)
        check("name accepted", word(editor + 0xDC), 1)
        if released != ["/bin/bw_text_e.bin", "/bin/bw_indx_e.bin"]:
            raise SystemExit(f"name filter resources: {released}")
        check("name fading out", word(editor), 2)
        for _ in range(16):
            frame()
        check("name cleanup", word(scratch), 2)
        if cpu.mem_read(name_buffer, 5) != b"Test\0":
            raise SystemExit("name committed before cleanup")
        frame()
        check("name terminator", word(scratch), 3)
        check("name result", word(scratch + 16), 1)
        if freed != [1, 2] or cpu.mem_read(name_buffer, 4) != b"Tes\0":
            raise SystemExit(f"name cleanup failed: {freed}")
        check("outer stage", word(setup), 4)
        frame()
        check("name exit", word(setup), 5)
        for offset in (0, 8, 12):
            check("name workspace reset", word(scratch + offset), 0)

    def initialize_appearance(parts):
        for log in (cards, languages, graphics, released, labels, cursors, palettes):
            log.clear()
        for ptr, length in buffers:
            cpu.mem_write(ptr, b"\xa5" * length)
        store(setup + 8, 0xA5A5A5A5)
        frame()
        check("appearance entry", word(setup), 6)
        check("appearance return stage", word(setup + 8), 0)
        for ptr, length in buffers:
            if any(cpu.mem_read(ptr, length)):
                raise SystemExit(f"stale selector state at {ptr:#x}")
        if palettes != [gradient(0x7FFF, 0)]:
            raise SystemExit("incorrect palette before appearance setup")
        expected = gradient(0, 0x7FFF) + gradient(0x2CC0, 0x7AE8)
        if cpu.mem_read(0x05000400, 64) != expected:
            raise SystemExit("incorrect appearance palettes")
        if cards != [5] or languages != [5] or len(labels) != 8 or labels[1] != b"Tes\0":
            raise SystemExit(f"appearance labels: {cards}, {languages}, {labels}")
        labels.clear()
        panel = "/common/mojiwaku.lz5bg"
        expected = [
            (panel, 6), (panel, 9), ("/common/dialog_cursor.lz5bg", 9),
            GRAPHICS[0], ("/charamake/cmakesitabg.lz5bg", 8),
            ("/common/okbutton_obj.lz5bg", 9), *[(panel, 6)] * 6,
        ]
        # The panel loads twice. Each load feeds several targets before release.
        if graphics != expected or released != [path for path, _ in expected[1:7]]:
            raise SystemExit(f"appearance graphics: {graphics}, {released}")
        if cursors != [
            base + ext
            for base in ("/charamake/cmakebutton.lz", "/menucommon/select_cursor08.lz",
                         "/menucommon/select_cursor07.lz", "/menucommon/select_cursor09.lz")
            for ext in ("ncer", "nanr", "ncgr", "nclr")
        ]:
            raise SystemExit(f"appearance cursors: {cursors}")
        check("appearance VBlank", word(current + 4), addresses["func_ov013_02151674"])
        fields = bytes([parts[0] or 1, 1, parts[1] or 1, 1, 1])
        if cpu.mem_read(parts_state, 5) != fields:
            raise SystemExit("appearance did not normalize zero parts")
        return fields

    def customize(index, parts):
        region = word(profile + 0x2C)
        choice = 1 - (index & 1)
        fields = initialize_appearance(parts)
        check("appearance gender", word(setup + 0x2C), 0xCAFE0000 | choice)
        check("appearance country", word(setup + 0x30), 0x10000 | index)
        store(keys + 0x50, 1 << 16)
        cues.clear()

        def advance(frames, key=0):
            store(keys + 0x54, key)
            for _ in range(frames):
                frame()
            store(keys + 0x54, 0)

        advance(16)
        check("appearance fade complete", word(menu), 1)
        check("intro dialog", word(menu + 4), 3)
        advance(8)
        check("intro open", word(dialog), 1)
        advance(1, 1)
        advance(40)
        check("appearance ready", word(menu + 4), 0)
        if cues != [0x5C, 0x4A]:
            raise SystemExit(f"intro cues: {cues}")

        # Down moves between rows without resetting the arrow column.
        for row, field in enumerate((1, 4, 0), 1):
            advance(1, 128)
            check("appearance row", word(menu + 0x14), row)
            advance(1, 1)
            if cpu.mem_read(parts_state + field, 1)[0] == fields[field]:
                raise SystemExit(f"appearance row {row} had no effect")
            advance(1, 16)
            advance(1, 1)
            if cpu.mem_read(parts_state, 5) != fields:
                raise SystemExit(f"appearance row {row} did not reverse")
        labels.clear()
        advance(1, 8)
        check("confirmation row", word(menu + 0x14), 4)
        for key in (2, 1):
            released.clear()
            advance(1, 1)
            if "/common/yesnobutton_obj_s.lz5bg" not in released:
                raise SystemExit(f"missing localized confirmation buttons: {released}")
            advance(8)
            check("confirmation open", word(dialog), 1)
            advance(1, key)
            if key == 2:
                advance(9)
                check("confirmation canceled", word(menu + 4), 0)
                check("cancel cue", cues[-1], 0x4E)
            else:
                advance(41)
                check("confirmation accepted", word(menu), 2)
        advance(15)
        check("appearance before final fade", word(setup), 6)
        if cpu.mem_read(profile + 13, 5) != b"Test\0":
            raise SystemExit("profile name changed before final fade")
        advance(1)
        check("appearance exit", word(setup), 7)
        if cpu.mem_read(profile + 13, 4) != b"Tes\0":
            raise SystemExit("profile name was not updated")
        packed = sum(value << shift for value, shift in zip(fields, (0, 5, 10, 15, 28)))
        check("profile appearance", word(profile + 0x54), packed | choice << 20 | index << 21)
        check("profile region", word(profile + 0x2C), region)
        check("profile language", word(profile + 0x243C) >> 27 & 7, 5)

    def finish_setup():
        timer = addresses["gSoundTimer"] + 4
        freed.clear()
        cleanup.clear()
        frame()
        for remaining in range(30, 0, -1):
            check("setup countdown", word(timer), remaining)
            check("waiting for cleanup", word(setup), 7)
            invoke(addresses["Sound_Update"] | 1)
            frame()
        check("setup terminator", word(setup), 8)
        check("cleared VBlank", word(current + 4), 0)
        expected = ["GameText_Free", "Card_FreeAll", "Heap_FreeTransitionGroups"]
        if freed != [2, 1] or cleanup != expected:
            raise SystemExit(f"setup cleanup: {freed}, {cleanup}")
        invoke(word(current), 0)
        request = addresses["gOverlayState"]
        check("setup first request", word(request), 7)
        check("setup second request", word(request + 4), 18)
        check("setup pending", word(request + 32), 1)
        check("setup callback", word(request + 36), addresses["func_ov018_0214e104"])

    # Each complete run changes the profile and requests the next overlay.
    snapshot = bytes(cpu.mem_read(0x02000000, 0x400000))
    for route in ("buttons", "drag", *REGIONS):
        cpu.mem_write(0x02000000, snapshot)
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
        if route in REGIONS:
            index = COUNTRIES.index(route)
            x, y = 4 + 36 * (index % 7), 4 + 28 * (index // 7)
            point(x, y)
            if index != 41:
                cursor(index)
            point(x, y, True)
            moves = int(index != 41)
        elif route == "drag":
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
        cpu.mem_write(touch, bytes(0x34))
        store(keys + 0x54, 0)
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
        if route != "buttons":
            select_region("USA" if route == "drag" else route, route == "drag")
        frame()
        check("region exit", word(setup), 3)
        check("country preserved", word(setup + 0x30), 0x10000 | index)
        parts = ((0, 13), (1, 0), (13, 1))[index % 3]
        select_gender(route != "buttons", index & 1, parts)
        edit_name(probe_filter=route == "buttons")
        check("country after name dispatch", word(setup + 0x30), 0x10000 | index)
        after_name = bytes(cpu.mem_read(0x02000000, 0x400000))
        customize(index, parts)
        appearance = word(profile + 0x54)
        finish_setup()
        check("appearance after cleanup", word(profile + 0x54), appearance)
        if route == "buttons":
            handoff = bytes(cpu.mem_read(0x02000000, len(snapshot)))
        # Replay from before the overlay request to test selector re-entry.
        cpu.mem_write(0x02000000, after_name)
        store(setup, 1)
        store(selector, 0)
        initialize(2, index)
    return handoff
