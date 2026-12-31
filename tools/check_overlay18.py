"""Run overlay 18's menu stages on a private copy of the transition state."""

import argparse
import struct
from pathlib import Path

import card_prop
import lz
import pac
from card_text import LANGUAGES
from check_country import gradient
from check_display_cells import Machine
from check_shift import check, overlays
from menu_pulse import DEFAULT_RGB, add_pulse_options, save_ramp
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc, UcError
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

# The collection loop at 0x0214D404 skips these CIDs before Card_IsToken.
EXCLUDED = {
    0xD48, 0xDAC, 0xF09, 0xF0A, 0xF0B, 0xF0D, 0xF11,
    0xF12, 0xF13, 0x1386, 0x1387, 0x1388, 0x204B,
}

# Keep the GX bank setters, profile accessors, card loop, event queue and
# work-list update intact. Suppress unrelated reward predicates and drawing.
STUBS = (
    "func_ov018_021538f8", "func_02034b80", "func_ov018_02153530", "OS_WaitVBlankIntr",
    "TextPage_Init", "TextPage_DrawOutlined", "Save_CommitProfile", "Save_ReadDownload",
    "Save_StoreDownload", "MainMenuDialog_UpdateButtonPalette", "Display_FreeBuffer", "GameText_Free",
    "Card_FreeAll", "Heap_FreeTransitionGroups", "func_ov018_0214ed90",
    "Display_AllocBuffers", "Touch_Init", "Card_LoadAll", "GameText_Load",
    "Font_Reset", "Font_LoadInto", "Font_SetLanguage", "func_ov018_0214ed00",
    "func_ov018_0215b14c", "func_ov018_0215a544", "func_ov018_0215a9e8",
    "func_ov018_0215aaa0", "func_ov018_0215ab44", "MainMenu_UnlockCardLists",
    "func_ov018_0215ad84", "func_ov018_0215adc0", "func_ov018_0215b094",
    "func_ov018_0215b214", "MainMenu_RegisterPacks", "MainMenu_ApplyStoryUnlocks",
    "MainMenu_HasDuelFlags", "MainMenu_HasDuelResults", "func_ov001_02146088",
    "File_Load", "File_Free", "Display_LoadPalette", "Display_LoadBackground", "Display_LoadObject",
    "DC_StoreAll", "func_ov018_02151ea0", "func_ov018_02152d34",
    "func_ov018_02155774", "func_ov018_021514d4", "func_ov018_02150ed8",
    "func_ov018_021512fc", "func_ov018_02151350", "func_ov018_02154f04",
    "TextPage_Draw", "func_ov018_0214e590", "func_ov018_02158878", "func_02034df4",
    "DuelSetup_SetOpponentFromRow",
    "Display_FlushSprites", "Display_ClearSprites", "func_02033b5c",
)


def eligible_cards(props, ids):
    cids = card_prop.cids_by_index(ids)
    records = card_prop.PROPERTIES.record
    check("card property size", len(props), len(cids) * records.size)
    eligible = []
    for i, (record,) in enumerate(records.iter_unpack(props)):
        check("card property CID", record & card_prop.CID_MASK, cids[i])
        if i and cids[i] not in EXCLUDED and (record >> 33) & 31 != 10:
            eligible.append(i)
    if not eligible:
        raise ValueError("no cards eligible for the overlay 18 collection check")
    return eligible


# Each tuple gives the expected handler calls before File_Free. The first
# graphic supplies both displays. Some sprites reuse an existing palette.
GRAPHICS = {
    "/common/mojiwaku.lz5bg": ("PALT", "BGDT", "PALT", "BGDT"),
    "/common/dialog_cursor.lz5bg": ("PALT", "OBJD"),
    "/mainmenu/ue_bg.lz5bg": ("PALT", "BGDT"),
    "/mainmenu/sita_bg.lz5bg": ("PALT", "BGDT"),
    "/mainmenu/sita_bar.lz5bg": ("PALT", "BGDT"),
    "/mainmenu/scroll.lz5bg": ("PALT", "BGDT"),
    "/mainmenu/subtitle_bar.lz5bg": ("PALT", "BGDT"),
    "/mainmenu/wlink_icon.lz5bg": ("OBJD",),
    "/mainmenu/cursor_sub_s.lz5bg": ("OBJD",),
    "/mainmenu/sita_bottan_off.lz5bg": ("OBJD",),
    "/mainmenu/sita_bottan_on.lz5bg": ("OBJD",),
    "/mainmenu/sita_bottan_off_l.lz5bg": ("PALT", "OBJD"),
    "/mainmenu/sita_bottan_on_l.lz5bg": ("OBJD",),
}


# Rows of 20 bytes, in grid order. The second tuple in each row lists
# the action IDs visible immediately after the new profile is created.
SUBMENUS = (
    ("data_ov018_0215c3a8", (0x2001, 0x2006)),
    ("data_ov018_0215c498", (0x3001, 0x3002, 0x3005, 0x3006)),
    ("data_ov018_0215c420", (0x4001, 0x4004, 0x4005, 0x4006)),
    ("data_ov018_0215c524", (0x5001, 0x5002, 0x5003, 0x5004, 0x5005, 0x5006, 0x5008)),
    ("data_ov018_0215c344", (0x6001, 0x6002, 0x6003, 0x6004, 0x6005)),
    ("data_ov018_0215c308", (0x7001, 0x7002, 0x7003)),
)

# Request indices from the exit dispatcher, not the physical overlay IDs.
# Action 0x7003 opens a local handler instead of leaving the menu.
SUBMENU_EXITS = {
    **{action: (7, 5, "func_ov007_02157000") for action in range(0x2001, 0x2005)},
    0x2005: (7, 8, "func_ov008_0214e5d4"),
    0x2006: (3, 7, "func_ov004_0214cd40"),
    0x3001: (6, 1, "func_ov006_02151fb8"),
    0x3002: (6, 1, "func_ov006_021a369c"),
    0x3003: (6, 1, "func_ov006_0219155c"),
    0x3004: (6, 1, "func_ov006_02152150"),
    0x3005: (7, 14, "func_ov014_0214d97c"),
    0x3006: (7, 14, "func_ov014_0214d5ec"),
    0x3007: (7, 39, "func_ov039_0215230c"),
    0x4001: (7, 15, "func_ov015_0214d490"),
    0x4002: (7, 30, "func_ov030_0215d730"),
    0x4003: (7, 25, "func_ov025_0214d250"),
    0x4004: (19, 7, "func_ov019_02152348"),
    0x4005: (7, 43, "func_ov043_0214d814"),
    0x4006: (37, 7, "func_ov037_0214d09c"),
    0x5001: (7, 8, "func_ov008_0214c8a8"),
    0x5002: (7, 8, "func_ov008_0214c94c"),
    0x5003: (7, 10, "func_ov010_0214d6f4"),
    0x5004: (7, 8, "func_ov008_02150174"),
    0x5005: (11, 0xFFFFFFFF, "func_ov011_021454a0"),
    0x5006: (7, 40, "func_ov040_0214dc9c"),
    0x5008: (7, 8, "func_ov008_0214f214"),
    0x6001: (36, 7, "func_ov036_0214d360"),
    0x6002: (39, 7, "func_ov039_0215230c"),
    0x6003: (20, 7, "func_ov020_021522e8"),
    0x6004: (33, 7, "func_ov033_02152320"),
    0x6005: (46, 7, "ReplayList_Update"),
    0x7001: (44, 7, "func_ov044_0214d6b0"),
    0x7002: (45, 7, "func_ov045_0214d698"),
    0x7003: None,
}

SUBMENU_GRAPHICS = ["/mainmenu/sita_subtitle.lz5bg", "/mainmenu/sita_bar.lz5bg"]
TUTORIAL_GRAPHICS = [SUBMENU_GRAPHICS[1], "/mainmenu/scroll.lz5bg"]
TUTORIAL_IDS = (
    1, 2, 3, 4, 117, 5, 118, 6, 119, 7, 120, 8, 9, 121, 10, 11,
    122, 12, 13, 14, 15, 17, 18, 16, 123,
)


def check_overlay18_menu(parent, addresses, messages, graphics, main_size, save_text_x=2):
    props, ids = messages["card_prop.bin"], messages["card_intid.bin"]
    eligible = eligible_cards(props, ids)
    threshold = (9 * len(eligible) + 9) // 10
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    ram = bytes(parent.mem_read(0x02000000, 0x400000))
    cpu.mem_map(0x02000000, len(ram))
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_map(0x06800000, 0xA4000)
    cpu.mem_map(0x07000000, 0x1000)
    cpu.mem_map(0x06000000, 0x800000)
    menu = addresses["data_ov018_02236450"]
    keys = addresses["gDuelSetup"]
    touch = addresses["gTouch"]
    dialog = addresses["gMainMenuDialog"]
    tutorial = addresses["data_ov018_022370b0"]
    index_at, text_at = 0x02320000, 0x02380000
    state = addresses["data_ov018_0215e68c"]
    work = addresses["data_ov018_0215e740"]
    pointer = addresses["data_ov018_0215e680"]
    game = addresses["gGameState"]
    profile = addresses["gSaveProfile"]
    timer = addresses["gSoundTimer"]
    flags = addresses["data_020b98fc"]
    props_at, ids_at = 0x02350000, 0x02360000

    graphic_at = 0x02370000

    def word(address):
        return struct.unpack("<I", cpu.mem_read(address, 4))[0]

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def frame():
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
        try:
            cpu.emu_start(word(game), 0x023F8000, count=2000000)
        except UcError as error:
            raise SystemExit(
                f"overlay 18 at {cpu.reg_read(UC_ARM_REG_PC):#x}, LR {cpu.reg_read(UC_ARM_REG_LR):#x}: {error}"
            ) from error
        check("overlay 18 return address", cpu.reg_read(UC_ARM_REG_PC), 0x023F8000)
        check("overlay 18 dispatcher result", cpu.reg_read(UC_ARM_REG_R0), 0)

    def hook(uc, pc, size, name):
        arg = uc.reg_read(UC_ARM_REG_R0)
        if name in observe:
            seen.append(name)
            return
        result = 0
        if name == "File_Load":
            path = bytes(uc.mem_read(arg, 64)).split(b"\0", 1)[0].decode("ascii").lower()
            if path == "/common/yesnobutton_obj_#.lz5bg":
                path = path.replace("#", LANGUAGES[language])
            if path not in graphics:
                raise SystemExit(f"missing overlay 18 graphic {path}")
            check("menu file alignment", uc.reg_read(UC_ARM_REG_R1), 4)
            check("menu file group", uc.reg_read(UC_ARM_REG_R2), 0)
            data = lz.decompress(graphics[path])
            if not data.startswith(b"NTBG") or len(data) > 0x10000:
                raise SystemExit(f"unexpected menu graphic {path}")
            uc.mem_write(graphic_at, data)
            paths.append(path)
            result = graphic_at
        elif name == "File_Free":
            check("menu release", arg, graphic_at)
            expected = GRAPHICS.get(paths[-1])
            if paths[-1] == SUBMENU_GRAPHICS[0]:
                expected = ("PALT", "BGDT")
            elif paths[-1] == SUBMENU_GRAPHICS[1] and len(paths) > len(GRAPHICS):
                rows = word(menu + 0x18) & 0xFFFF
                if paths[-2:] != SUBMENU_GRAPHICS and (word(menu) == 4 or word(state + 8) == 0x7003):
                    rows = 6
                expected = ("PALT", "BGDT") * rows
            if word(state) == 1:
                if paths[-1] in ("/common/okbutton_obj.lz5bg", f"/common/yesnobutton_obj_{LANGUAGES[language]}.lz5bg"):
                    expected = ("OBJD",)
                elif paths[-1] == "/common/mojiwaku.lz5bg":
                    kind = word(dialog + 0x20) >> 16
                    if kind == 2 and not paths[-2].startswith("/common/yesnobutton_obj_"):
                        expected = ("PALT", "BGDT") * 2
                    else:
                        expected = ("PALT", "BGDT") * (4 if kind == 3 else 6)
            if tuple(blocks) != expected:
                raise SystemExit(f"overlay 18 {paths[-1]} handlers: {blocks}")
            blocks.clear()
            releases.append(paths[-1])
        elif name in ("Display_LoadPalette", "Display_LoadBackground", "Display_LoadObject"):
            check("menu buffer", word(arg), graphic_at)
            blocks.append(bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_R1), 4)).decode("ascii"))
        elif name == "Card_LoadAll":
            check("card language", arg, language)
            store(state + 0x70 + 0x38, props_at)
            store(state + 0x70 + 0x3C, ids_at)
        elif name == "GameText_Load":
            check("text language", arg, language)
            index = messages[f"game_indx_{LANGUAGES[arg]}.bin"]
            text = messages[f"game_text_{LANGUAGES[arg]}.bin"]
            if len(index) > props_at - index_at or len(text) > 0x023E0000 - text_at:
                raise SystemExit("menu text exceeds test workspace")
            cpu.mem_write(index_at, index)
            cpu.mem_write(text_at, text)
            store(state + 0x70 + 0x1C, index_at)
            store(state + 0x70 + 0x20, text_at)
        elif name == "func_ov018_02152d34":
            # The suppressed graphics setup also installs the touch work pointer.
            check("menu touch owner", arg, menu)
            store(addresses["data_ov018_02236348"], menu + 0xBC)
        elif name == "func_ov018_02158878":
            path = bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_R2), 32)).split(b"\0", 1)[0]
            sprites.append((arg - work, path))
        elif name == "DuelSetup_SetOpponentFromRow":
            participants.append(arg)
        elif name == "func_ov018_0214e590":
            labels.append((arg, uc.reg_read(UC_ARM_REG_R2)))
        elif name == "TextPage_Draw":
            descriptions.append(uc.reg_read(UC_ARM_REG_R1))
        elif name == "TextPage_DrawOutlined":
            sp = uc.reg_read(UC_ARM_REG_SP)
            texts.append((uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R3)))
            check("dialog text y", word(sp), 2)
            check("dialog font size", word(sp + 4), 12)
        elif name == "func_02034b80":
            sounds.append(arg)
        elif name == "Save_CommitProfile":
            check("save callback", word(game + 4), addresses["MainMenuDialog_SaveVBlank"])
            commits.append(word(game + 0x34))
            result = 1
        elif name in ("Save_ReadDownload", "Save_StoreDownload"):
            raise SystemExit(f"unexpected download access: {name}")
        elif name == "Display_FreeBuffer":
            freed.append(arg)
        elif name in ("GameText_Free", "Card_FreeAll", "Heap_FreeTransitionGroups"):
            cleanup.append(name)
        elif name == "Font_LoadInto":
            check("arena", uc.reg_read(UC_ARM_REG_R1), addresses["data_ov018_0215f348"])
            check("arena size", uc.reg_read(UC_ARM_REG_R2), 0xD7000)
        elif name == "func_ov018_0215173c":
            check("menu state", arg, addresses["data_ov018_02236450"])
            check("stage argument", uc.reg_read(UC_ARM_REG_R1), 0)
            return
        elif name == "func_02033b5c":
            cues.append(arg)
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    observe = ("func_ov001_02146374", "func_ov001_02146400")
    for name in (*observe, "func_ov018_0215173c", *STUBS):
        cpu.hook_add(UC_HOOK_CODE, hook, name, begin=addresses[name], end=addresses[name])

    def reset():
        sprites.clear()
        participants.clear()
        labels.clear()
        descriptions.clear()
        for events in (texts, sounds, commits, freed, cleanup, seen, cues, paths, blocks, releases):
            events.clear()
        cpu.mem_write(0x02000000, ram)
        cpu.mem_write(0x04000000, bytes(0x2000))
        cpu.mem_write(0x05000000, b"\xff" * 0x800)
        cpu.mem_write(0x06800000, b"\xff" * 0xA4000)
        cpu.mem_write(0x07000000, b"\xff" * 0x800)
        cpu.mem_write(props_at, props)
        cpu.mem_write(ids_at, ids)

    def enter_menu(mode):
        frame()
        check("overlay 18 active stage", word(state), 1)
        check("overlay 18 substage", word(state + 4), 0)
        check("consumed menu mode", word(game + 0x12B0), 0)
        check("menu mode", word(state + 8), mode)
        page = (mode >> 12) - 1 if mode else 0
        check("menu page", word(menu + 0x10), page)
        check("menu row", word(menu + 0x34), addresses["data_ov018_0215c5b0"] + page * 20)
        check("main planes", word(0x04000000) & 0x1F00, 0x1F00)
        check("sub planes", word(0x04001000) & 0x1F00, 0x1C00)
        expected = list(GRAPHICS) + (SUBMENU_GRAPHICS if mode else [])
        if mode == 0x7003:
            expected += TUTORIAL_GRAPHICS
        if paths != expected or releases != paths:
            raise SystemExit(f"menu graphic order: {paths}, released {releases}")
        palette = bytearray(0x800)
        colors = cpu.mem_read(addresses["gTextGrayPalette"], 32)
        palette[0x4C0:0x4E0] = palette[0x600:0x620] = colors
        palette[0x680:0x6E0] = gradient(0x66F7, 0) + gradient(0, 0x7FFF) + gradient(0x1F, 0x3FF)
        if cpu.mem_read(0x05000000, 0x800) != palette:
            raise SystemExit("overlay 18 palette reset and gradients")

    def tick(key=0, point=None):
        cpu.mem_write(keys + 0x52, struct.pack("<3H", key, key, key))
        cpu.mem_write(touch, bytes(0x34))
        if point is not None:
            cpu.mem_write(touch, struct.pack("<2I", *point))
            store(touch + 0x24, 1)
        frame()

    def notifications(mode, queue):
        if mode == 0x7003:
            for _ in range(11):
                tick()
                check("tutorial fade", word(menu), 0)
        tick()
        expected = 4 if mode == 0x7003 else 2 if mode else 1
        check("menu input state", word(menu), expected)
        check("consumed input mode", word(state + 8), 0)
        for i, notice in enumerate(queue):
            check("next notification", word(state + 0x24) & 0xFFFF, notice)
            saving = notice == 26
            before = len(paths)
            page = word(menu + 0x10)
            tick(0x10)  # Pending dialogs take priority over moving right.
            check("active dialog", word(dialog + 4), 1)
            check("dialog kind", word(dialog + 0x20) >> 16, 3 if saving else 1)
            check("menu behind dialog", word(menu), expected)
            check("page behind dialog", word(menu + 0x10), page)
            check("dialog messages", len(texts), i + 1)
            message = {7: 0xC98, 15: 0xC8D, 26: 0x2E}[notice]
            check("dialog text", texts[i][0], text_at + word(index_at + 4 * message))
            check("dialog text x", texts[i][1], save_text_x if saving else 2)
            files = ["/common/mojiwaku.lz5bg"]
            if not saving:
                files.insert(0, "/common/okbutton_obj.lz5bg")
            if paths[before:] != files or releases != paths:
                raise SystemExit(f"dialog files for {notice}: {paths[before:]}")
            for j in range(8):
                tick()
                check("dialog opening", word(dialog + 0x18), j + 1)
            check("dialog ready", word(dialog), 1)
            check("early profile commit", len(commits), 0)
            if saving:
                tick()
                check("save call", len(commits), 1)
                check("save callback removed", word(game + 4), 0)
                check("pending at save call", commits[0], 1)
            else:
                tick(1)
                check("dialog confirmation", word(dialog + 0x18), 40)
                for _ in range(32):
                    tick()
            check("dialog closing", word(dialog), 2)
            for _ in range(8):
                tick()
            check("dismissed dialog", word(dialog + 4), 0)
            check("pending changes after dialog", word(game + 0x34), int(not saving))
        if any(cpu.mem_read(state + 0x24, 27 * 2)):
            raise SystemExit("unconsumed menu notifications")
        check("profile commit count", len(commits), int(26 in queue))

    def select_page(page):
        check("menu selection", word(menu + 0x10), page)
        check("selected row", word(menu + 0x34), addresses["data_ov018_0215c5b0"] + page * 20)

    def countdown():
        check("menu confirmation", word(menu + 12) & 0xFFFF, 32)
        for _ in range(11):
            tick()
            check("countdown during fade", word(menu + 12) & 0xFFFF, 32)
        for remaining in reversed(range(32)):
            tick()
            check("exit countdown", word(menu + 12) & 0xFFFF, remaining)

    def finish_exit(action, first, second, callback):
        check("menu action", word(state + 8), action)
        check("menu exit", word(menu), 7)
        tick()
        check("cleanup stage", word(state), 2)
        request = addresses["gOverlayState"]
        check("premature menu transition", word(request + 32), 0)
        tick()
        if 0x3001 <= action <= 0x3004:
            check("menu delay armed", word(timer + 4), 30)
            check("waiting for timer", word(pointer + 8), 1)
            check("early transition", word(request + 32), 0)
            if freed or cleanup:
                raise SystemExit("menu cleanup before timer expired")
            # The menu polls the timer. Its external clock is not running here.
            store(timer + 4, 0)
            tick()
        if freed != [1, 2] or cleanup != ["GameText_Free", "Card_FreeAll", "Heap_FreeTransitionGroups"]:
            raise SystemExit(f"menu cleanup: {freed}, {cleanup}")
        # The comparison at 0x0214D998 exempts just this action.
        check("main exit planes", word(0x04000000) & 0x1F00, 0x1F00 if action == 0x3003 else 0)
        check("sub exit planes", word(0x04001000) & 0x1F00, 0x1C00 if action == 0x3003 else 0)
        check("saved menu selection", word(game + 0x12B0), action)
        check("menu request", word(request), first)
        check("menu companion", word(request + 4), second)
        check("pending menu transition", word(request + 32), 1)
        check("next callback", word(request + 36), addresses[callback])

    def exit_menu(page, action, first, callback):
        initial_delay = word(timer + 4)
        select_page(page)
        check("fade target", word(work + 0x78), 0xFFFFFFF0 if page == 0 else 16)
        countdown()
        finish_exit(action, first, 28, callback)
        check("exit delay", word(timer + 4), 30 if page == 0 else initial_delay)

    def buttons():
        for key, page in ((32, 7), (16, 0), (64, 4), (128, 0)):
            tick(key)
            select_page(page)
            check("movement sound", sounds[-1], 0x49)
        for value in (1, 0):
            tick(0x800)
            check("Y toggle", word(menu + 0xA0), value)
            check("toggle sound", sounds[-1], 0x4A)
        tick(1)
        check("button confirmation", word(menu + 0xB0), 1)
        exit_menu(0, 0x1000, 31, "func_ov031_0215f568")

    def stylus():
        for page in range(8):
            x = 23 + 56 * (page % 4)
            y = 51 + 68 * (page // 4)
            tick(point=(x, y))
            select_page(page)
            check("touch selection", word(menu + 0xA4), page + 1)
            check("touch cursor X", word(menu + 0xB4), x - 1)
            check("touch cursor Y", word(menu + 0xB8), y - 1)
            count = len(sounds)
            tick(point=(x + 40, y + 40))
            check("same touch", len(sounds), count)
            check("touch upper edge", word(menu + 0xA8), page + 1)
        tick(point=(x + 41, y))
        tick()
        check("cancelled touch", word(menu + 12) & 0xFFFF, 0)
        tick(point=(x, y))
        tick()
        check("touch confirmation", word(menu + 0xB0), 1)
        exit_menu(7, 0x8000, 35, "func_ov035_021650c8")

    def menu_text(row, offset):
        # The table stores signed offsets relative to message 3000.
        message = (3000 + word(row + offset)) & 0xFFFFFFFF
        return text_at + word(index_at + 4 * message)

    def open_submenu(page, table, visible):
        tick(16)
        select_page(page)
        labels.clear()
        descriptions.clear()
        before = len(paths)
        tick(1)
        countdown()
        check("submenu state", word(menu), 2)
        check("submenu cursor", word(menu + 0x14), 0)
        check("visible options", word(menu + 0x18) & 0xFFFF, len(visible))
        if paths[before:] != SUBMENU_GRAPHICS or paths != releases:
            raise SystemExit(f"submenu graphics for page {page}: {paths[before:]}")
        row = word(menu + 0x34)
        base = addresses[table]
        actions = [a for a in SUBMENU_EXITS if a >> 12 == page + 1]
        check("submenu table", word(row + 16), base)
        check("submenu rows", word(row + 12), len(actions))
        for index, action in enumerate(actions):
            check("submenu action ID", word(base + 20 * index), action)
        check("submenu labels", len(labels), len(visible))
        for index, action in enumerate(visible):
            option = base + 20 * actions.index(action)
            check("filtered option", word(menu + 0x38 + 4 * index), option)
            slot, text = labels[index]
            check("label slot", slot, 0x4088 + 13 * index)
            check("label text", text, menu_text(option, 4))
        check("opening description", descriptions[-1], menu_text(word(menu + 0x38), 8))

    def cancel_submenu(page):
        tick(2)
        check("submenu cancel", word(menu), 8)
        check("previous mode", word(menu + 4), 2)
        for _ in range(12):
            tick()
            check("closing submenu", word(menu), 9)
        tick()
        check("returned to grid", word(menu), 1)
        select_page(page)
        check("cancelled action", word(state + 8), 0)
        for _ in range(11):
            tick()

    def tutorial_text(index):
        lesson = TUTORIAL_IDS[index]
        # Labels 17 and 18 use distinct text from 117 and 118.
        number = {17: 25, 18: 26}.get(lesson, lesson % 100)
        return text_at + word(index_at + 4 * (0xC26 + number))

    def tutorial_prompt(accept):
        check("tutorial confirmation", word(tutorial), 2)
        check("confirm dialog kind", word(dialog + 0x20) >> 16, 2)
        check("tutorial text x", texts[-1][1], 2)
        check("tutorial prompt", texts[-1][0], text_at + word(index_at + 4 * 0xC95))
        frame_path = "/common/mojiwaku.lz5bg"
        buttons_path = f"/common/yesnobutton_obj_{LANGUAGES[language]}.lz5bg"
        if paths[-3:] != [frame_path, buttons_path, frame_path] or paths != releases:
            raise SystemExit(f"tutorial dialog graphics: {paths[-3:]}")
        for _ in range(8):
            tick()
        check("tutorial dialog ready", word(dialog), 1)
        tick(1 if accept else 2)
        check("tutorial dialog choice", word(dialog + 12), int(not accept))
        if accept:
            check("tutorial dialog timer", word(dialog + 24), 40)
            for _ in range(32):
                tick()
        check("tutorial dialog closing", word(dialog), 2)
        for _ in range(8):
            tick()
        check("tutorial dialog closed", word(dialog + 4), 0)
        tick()
        check("tutorial selection state", word(tutorial), 3 if accept else 1)
        check("tutorial accepted", word(tutorial + 0x28), int(accept))

    def launch_tutorial(index):
        lesson = TUTORIAL_IDS[index]
        number = lesson - (97 if lesson > 100 else 1)
        tick(1)
        tutorial_prompt(True)
        tick()
        check("tutorial exit", word(menu), 7)
        check("tutorial action", word(state + 8), 0x7003)
        check("selected tutorial", word(game + 0x12B4), lesson << 16)
        check("tutorial duel mode", word(keys + 0x80), 9)
        check("tutorial duel index", word(keys + 0x88), number)
        paired = number in (15, 26)
        check("tutorial pair flag", word(keys + 0xBC), int(paired))
        if participants != ([1, 2, 3] if paired else [1]):
            raise SystemExit(f"tutorial {lesson} participants: {participants}")
        for _ in range(11):
            tick()
            check("tutorial exit fade", word(state), 1)
        tick()
        check("tutorial cleanup", word(state), 2)
        tick()
        request = addresses["gOverlayState"]
        check("tutorial saved action", word(game + 0x12B0), 0x7003)
        check("tutorial direct callback", word(game), addresses["DuelSetup_Update"] | 1)
        check("early tutorial transition", word(request + 32), 0)
        if freed != [1, 2] or cleanup != ["GameText_Free", "Card_FreeAll", "Heap_FreeTransitionGroups"]:
            raise SystemExit(f"tutorial cleanup: {freed}, {cleanup}")
        tick()
        check("tutorial transition", word(request + 32), 1)
        check("tutorial first index", word(request), 2)
        check("tutorial second index", word(request + 4), 4)
        check("tutorial callback", word(request + 36), addresses["func_ov003_0214651c"])

    def replay_lesson(index, *, capture=False):
        snapshot = bytes(cpu.mem_read(0x02000000, len(ram)))
        registers = bytes(cpu.mem_read(0x04000000, 0x2000))
        launch_tutorial(index)
        if capture:
            lessons[TUTORIAL_IDS[index]] = bytes(cpu.mem_read(0x02000000, main_size))
        cpu.mem_write(0x02000000, snapshot)
        cpu.mem_write(0x04000000, registers)
        participants.clear()
        freed.clear()
        cleanup.clear()

    def tutorial_list(expanded):
        count = 25 if expanded else 23
        check("tutorial menu", word(menu), 4)
        check("tutorial page", word(tutorial + 0x24), 6)
        check("tutorial row count", word(tutorial + 0x10), count)
        table = addresses["data_ov018_0215ce08"]
        if struct.unpack("<25H", cpu.mem_read(table, 50)) != TUTORIAL_IDS:
            raise SystemExit("unexpected tutorial ordering")
        if sprites != [(0x898, b"/TutorialMenu/duelrole_title"), (0x974, b"/TutorialMenu/tutorial_256OBJ")]:
            raise SystemExit(f"tutorial sprite requests: {sprites}")
        if paths[-2:] != TUTORIAL_GRAPHICS or paths != releases:
            raise SystemExit(f"tutorial backgrounds: {paths[-2:]}")
        check("tutorial labels", len(labels[-7:]), 7)
        for i, (slot, text) in enumerate(labels[-7:]):
            check("tutorial label slot", slot, 0x4088 + 12 * i)
            check("tutorial label text", text, tutorial_text(i))
        for _ in range(11):
            tick()
            check("tutorial entry fade", word(tutorial), 0)
        tick()
        check("tutorial ready", word(tutorial), 1)
        if not expanded:
            # Exercise both ends of each hit box and cancel a drag outside.
            for row in range(6):
                for point in ((6, 24 * (row + 1)), (222, 24 * (row + 1) + 20)):
                    tick(point=point)
                    check("tutorial touch", word(menu + 0xCC), row + 1)
                    check("tutorial cursor", word(tutorial + 8), row)
            tick(point=(223, 164))
            tick()
            check("tutorial drag outside", word(tutorial), 1)
            tick(point=(6, 48))
            tick()
            tutorial_prompt(False)
            check("declined lesson", word(tutorial + 8), 1)
            replay_lesson(1)
            tick(2)
            for _ in range(11):
                tick()
                check("leaving tutorial list", word(menu), 4)
            tick()
            check("tutorial back to submenu", word(menu), 2)
            check("tutorial submenu row", word(menu + 0x14), 2)
            check("cancelled lesson", word(state + 8), 0)
            check("no tutorial request", word(addresses["gOverlayState"] + 32), 0)
            for _ in range(12):
                tick()
            return

        # Replay every selection from the same scrolling list without loading a duel.
        tick(64)
        for i in range(count):
            if i:
                tick(128)
            check("tutorial visible row", word(tutorial + 8), min(i, 5))
            check("tutorial scroll offset", word(tutorial + 12), max(0, i - 5))
            check("tutorial description", descriptions[-1], tutorial_text(i))
            replay_lesson(i, capture=True)
        tick(128)
        check("last tutorial page", word(tutorial + 12), count - 6)
        tick(32)
        check("previous tutorial page", word(tutorial + 12), count - 12)
        tick(16)
        check("next tutorial page", word(tutorial + 12), count - 6)

    def submenus(expanded):
        reset()
        enter_menu(0)
        notifications(0, [26])
        if expanded:
            # Exercise the actual visibility predicate with a synthetic profile.
            store(profile + 0x2444, 0x11F)
            store(profile + 0x854, 1)
            store(state + 0x1C, 1)
            store(state + 0x20, 1)
        for page, (table, fresh) in enumerate(SUBMENUS, 1):
            if not expanded:
                open_submenu(page, table, fresh)
                tick(64)
                check("wrap up", word(menu + 0x14), len(fresh) - 1)
                tick(128)
                check("wrap down", word(menu + 0x14), 0)
                for i in range(len(fresh)):
                    y = 8 + 24 * i
                    for point in ((6, y), (222, y + 20)):
                        tick(point=point)
                        check("submenu touch", word(menu + 0xCC), i + 1)
                        check("touch selection", word(menu + 0x14), i)
                tick(point=(223, y))
                tick()
                check("drag outside", word(menu + 12) & 0xFFFF, 0)
                if page == 6:
                    tick(1)
                    countdown()
                    tutorial_list(False)
                cancel_submenu(page)
                continue

            actions = [a for a in SUBMENU_EXITS if a >> 12 == page + 1]
            open_submenu(page, table, actions)
            snapshot = bytes(cpu.mem_read(0x02000000, len(ram)))
            registers = bytes(cpu.mem_read(0x04000000, 0x2000))

            def restore_page(index=0, snapshot=snapshot, registers=registers):
                cpu.mem_write(0x02000000, snapshot)
                cpu.mem_write(0x04000000, registers)
                freed.clear()
                cleanup.clear()
                descriptions.clear()
                for _ in range(index):
                    tick(128)

            for index, action in enumerate(actions):
                restore_page(index)
                check("option index", word(menu + 0x14), index)
                if index:
                    option = word(menu + 0x38 + 4 * index)
                    check("option description", descriptions[-1], menu_text(option, 8))
                if action in (0x2003, 0x2004):
                    # An empty selection queues notice 2 even if the row is visible.
                    store(profile + 0x2440, 0)
                    tick(1)
                    check("missing selection", word(state + 0x24) & 0xFFFF, 2)
                    check("rejected action", word(menu + 12) & 0xFFFF, 0)
                    restore_page(index)
                    store(profile + 0x2440, 64)
                if index == len(actions) - 1:
                    tick(point=(6, 8 + 24 * index))
                    tick()
                else:
                    tick(1)
                countdown()
                route = SUBMENU_EXITS[action]
                if route is None:
                    check("local transition", word(addresses["gOverlayState"] + 32), 0)
                    tutorial_list(True)
                else:
                    finish_exit(action, *route)
            restore_page()
            cancel_submenu(page)
        if cpu.mem_read(profile + 12, len(identity)) != identity:
            raise SystemExit("submenu replay changed the setup profile identity")

    # Replay the setup handoff before each input route, without replacing profile fields.
    texts, sounds, commits, freed, cleanup = [], [], [], [], []
    sprites, participants = [], []
    labels, descriptions = [], []
    seen, cues, paths, blocks, releases = [], [], [], [], []
    language = 5
    identity = parent.mem_read(profile + 12, 0x70)
    if identity[1:5] != b"Tes\0":
        raise SystemExit("missing setup name entering overlay 18")
    exits = []
    lessons = {}
    for route in (buttons, stylus):
        reset()
        enter_menu(0)
        notifications(0, [26])
        route()
        if cpu.mem_read(profile + 12, len(identity)) != identity:
            raise SystemExit("overlay 18 changed the setup name, region or appearance")
        exits.append(bytes(cpu.mem_read(0x02000000, main_size)))

    submenus(False)
    submenus(True)

    # Exercise remaining cases on independent synthetic profiles.
    for mode, acquired, already, language in (
        (0, 0, False, 0),
        (0x7003, threshold - 1, False, 1),
        (0x5003, threshold, False, 5),
        (0x3004, len(eligible), True, 7),
    ):
        reset()
        cpu.mem_write(profile, bytes(0x2900))
        cpu.mem_write(addresses["gStorySave"] + 0x24, bytes(0xA0))
        store(profile + 0x2438, language << 8)
        store(profile + 0x2444, int(already))
        store(game + 0x12B0, mode)
        if mode == 0x7003:
            store(game + 0x12B4, 18 << 16)
        store(game + 0x34, 0)
        store(addresses["gSaveProfileMode"], 3)
        store(0x0400006C, 0x4003)
        store(0x0400106C, 0x8007)
        store(flags, 0xA0 if already else 0x20)
        store(timer, 0x1234)
        # Below the threshold also mark every ignored card. At the threshold
        # mark only eligible cards. Leave the owned-copy counters at zero.
        card_flags = bytearray(card_prop.RECORD_COUNT)
        if acquired == threshold - 1:
            card_flags[:] = b"\x01" * len(card_flags)
        for rank, i in enumerate(eligible):
            card_flags[i] = int(rank < acquired)
        cpu.mem_write(profile + 0x116F, bytes(card_flags))
        for delay in (30, 1):
            store(timer + 4, delay)
            frame()
            check("waiting stage", word(state), 0)
            check("unchanged delay", word(timer + 4), delay)
            check("work pointer", word(pointer), work)
            check("work kind", word(work), 7)
            check("work terminator", word(work + 13 * 0xDC), 0xFFFFFFFF)
            check("waiting profile mode", word(addresses["gSaveProfileMode"]), 3)
            check("waiting overlay 1 calls", len(seen), 0)
        store(timer + 4, 0 if mode else 0xFFFFFFFF)
        enter_menu(mode)
        check("overlay 18 ready", word(flags), 0xA0)
        if seen != ([] if already else list(observe)):
            raise SystemExit(f"overlay 18 startup checks: {seen}")
        if cues != ([0x1234] if mode else []):
            raise SystemExit(f"overlay 18 timer cue: {cues}")
        check("consumed cue", word(timer), 0xFFFFFFFF if mode else 0x1234)
        check("profile mode", word(addresses["gSaveProfileMode"]), 0)
        check("overlay 18 game word", word(game + 0x12AC), 1)
        check("overlay 18 game halfword", word(game + 0x12A8) >> 16, 1)
        for offset, level in ((12, 3), (16, -7)):
            expected = -16 if mode else level
            check("saved brightness", word(state + offset), expected & 0xFFFFFFFF)
        masks = struct.unpack("<13H", cpu.mem_read(addresses["data_0213e264"], 26))
        if masks != (0, 1, 2, 0, 0, 0, 0, 16, 32, 4, 8, 128, 256):
            raise SystemExit(f"overlay 18 VRAM masks: {masks}")
        if any(cpu.mem_read(0x06800000, 0xA4000)):
            raise SystemExit("overlay 18 did not clear LCDC memory")
        if cpu.mem_read(0x07000000, 0x800) != struct.pack("<I", 192) * 512:
            raise SystemExit("overlay 18 OAM reset")
        unlocked = not already and acquired >= threshold
        check("collection bit", word(profile + 0x2444), int(already or unlocked))
        check("list flag", word(profile + 0x23B4), 4 if unlocked else 0)
        check("pending change", word(game + 0x34), int(unlocked))
        expected = (7, 15, 26, 0) if unlocked else (0, 0, 0, 0)
        if struct.unpack("<4H", cpu.mem_read(state + 0x24, 8)) != expected:
            raise SystemExit("unexpected overlay 18 collection notifications")
        notifications(mode, [7, 15, 26] if unlocked else [])
        if mode == 0x7003:
            check("restored tutorial cursor", word(tutorial + 8), 5)
            check("restored tutorial offset", word(tutorial + 12), 17)
            check("restored tutorial text", descriptions[-1], tutorial_text(22))
        if mode == 0:
            stylus()
    if tuple(lessons) != TUTORIAL_IDS:
        raise SystemExit("missing tutorial handoff")
    return exits, lessons


# Requests made by the dispatcher at 0x0215F568, indexed by the halfword
# at data_020b908c + 0xAC. Entry zero installs a Thumb callback directly.
MENU_ROUTES = (
    None,
    (29, 28, "func_ov029_0216a170"),
    (7, 10, "func_ov010_0214d6f4"),
    (7, 38, "func_ov038_0214ccdc"),
    (7, 30, "func_ov030_0215d780"),
    (7, 23, "func_ov023_0214cd00"),
    (32, 0xFFFFFFFF, "func_ov032_02161338"),
    (25, 7, "func_ov025_0214d328"),
    (7, 8, "func_ov008_0215096c"),
    (7, 18, "func_ov018_0214e1f4"),
    (31, 28, "Overlay31_RunThreeStages"),
    (31, 28, "func_ov031_0217e474"),
    (31, 28, "func_ov031_0215f568"),
    (7, 8, "func_ov008_0214c94c"),
)


def check_menu_destination(cpu, addresses, module, call, consume, word, store):
    """Run the installed dispatcher with controlled stage results and real transitions."""
    game = addresses["gGameState"]
    state = addresses["gOverlayState"]
    stage = addresses["gDuelSetup"] + 0x64
    flag = addresses["data_ov028_0215c64c"]
    entry = word(game)
    before = "func_ov028_0214ca5c"
    if module == 31:
        stages = ("func_ov031_0215f3cc", "func_ov031_0215f49c", "func_ov031_0215f558")
        context = addresses["data_ov031_021982f8"]
        update = (before, "StoryInput_Update", stages[1])
    else:
        stages = ("func_ov035_0215dd60", "func_ov035_0215e6f0", "func_ov035_02164184")
        context = addresses["data_ov035_02167b0c"]
        update = (before, "func_01ffa15c", stages[1], "func_ov035_0215e758")
    calls = []

    def hook(uc, pc, size, name):
        calls.append(name)
        if name in stages or name == "func_ov035_0215e758":
            check(name + " context", uc.reg_read(UC_ARM_REG_R0), context)
        # Overlay 35 must use the update's result even when the last call disagrees.
        uc.reg_write(UC_ARM_REG_R0, result if name in stages else int(result != 1))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def dispatch(index):
        calls.clear()
        store(flag, 123)
        call(word(game))
        expected = update if index == 1 else (stages[index],)
        if tuple(calls) != expected:
            raise SystemExit(f"overlay {module} stage {index} called {calls}, expected {expected}")
        check("menu destination return", cpu.reg_read(UC_ARM_REG_R0), 0)
        check("menu companion flag", word(flag), 0)

    def transfer(first, second, callback):
        expected = [("free",), ("unload", module), ("unload", 28)]
        for index in (first, second):
            if index != 0xFFFFFFFF:
                expected.append(("load", 1 if index == 7 else index))
        consume(first, second, callback, expected)

    # Map the ITCM page for the intercepted pre-update call only.
    page = addresses[update[1]] & ~0xFFF
    cpu.mem_map(page, 0x1000)
    hooks = []
    for name in (stages[0], *update, stages[2]):
        address = addresses[name]
        hooks.append(cpu.hook_add(UC_HOOK_CODE, hook, name, begin=address, end=address))
    for index in range(3):
        for result in ((0, 2, 1) if index < 2 else (0, 2)):
            dispatch(index)
            check("menu destination stage", word(stage), index + int(result == 1))
            check("premature destination request", word(state + 32), 0)

    result = 1
    if module == 35:
        dispatch(2)
        check("overlay 35 cleared action", word(game + 0x12B0), 0)
        transfer(7, 18, "func_ov018_0214e104")
    else:
        selector = addresses["data_020b908c"] + 0xAC
        snapshot = bytes(cpu.mem_read(0x02000000, 0x400000))
        for value, route in enumerate((*MENU_ROUTES, None)):
            cpu.mem_write(0x02000000, snapshot)
            cpu.mem_write(selector, struct.pack("<H", value))
            dispatch(2)
            if route:
                transfer(*route)
            else:
                check("no overlay request", word(state + 32), 0)
                check("direct callback", word(game), addresses["DuelSetup_Update"] | 1 if value == 0 else entry)
                check("direct stage", word(stage), 0 if value == 0 else 3)
    for handle in hooks:
        cpu.hook_del(handle)
    cpu.mem_unmap(page, 0x1000)


def check_menu_link(root, *, palettes_only=False, dim=False, rgb=DEFAULT_RGB, save_text_x=2):
    """Start at the menu entry with the setup name and a pending profile save."""
    rom = (root / "yugioh2011_eur.nds").read_bytes()
    table = overlays(rom)
    machine = Machine(root, duel=False, hooks=[])
    cpu, addr = machine.cpu, machine.addr
    for module in ("ov001", "ov018"):
        cpu.mem_write(table[module][1], (root / f"build/arm9_{module}.bin").read_bytes())
    if palettes_only:
        check_save_indicator(machine, dim, rgb)
        return
    game = addr["gGameState"]
    profile = addr["gSaveProfile"]
    cpu.mem_write(game, struct.pack("<I", addr["func_ov018_0214e104"]))
    cpu.mem_write(game + 0x34, struct.pack("<I", 1))
    cpu.mem_write(profile + 0x0D, b"Tes\0")
    cpu.mem_write(profile + 0x2438, struct.pack("<I", 5 << 8))
    cpu.mem_write(addr["gSoundTimer"] + 4, b"\xff" * 4)
    archives = pac.nitrofs_files(rom)
    messages = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))
    graphics = {
        f"/{group.lower()}/{name}": data
        for group in ("Common", "MainMenu")
        for name, data in pac.parse_pac(archives[f"Data_arc_pac/{group}.pac"])
        if name.endswith(".lz5bg")
    }
    check_overlay18_menu(cpu, addr, messages, graphics, table["ov001"][1] - 0x02000000, save_text_x)
    check_save_indicator(machine, dim, rgb)


def check_buttons(machine):
    """The button colors use the game clock, independently of the save pulse."""
    cpu = machine.cpu
    clock = machine.addr["gGameState"] + 0x38
    dialog = machine.addr["gMainMenuDialog"]
    before = cpu.mem_read(dialog, 0x34)
    for bank in (2, 5):
        for tick in range(33):
            cpu.mem_write(clock, struct.pack("<I", tick))
            for closing in (False, True):
                expected = bytearray(b"\xA5" * 512)
                cpu.mem_write(0x05000600, bytes(expected))
                machine.call("MainMenuDialog_UpdateButtonPalette", dialog, bank, int(closing), thumb=False)
                phase = 0 if closing else min(tick, 32 - tick)
                for index, base in ((1, 15), (15, 31)):
                    shade = base + (31 - base) * phase // 16
                    color = 31 * phase // 16 | shade << 5 | shade << 10
                    struct.pack_into("<H", expected, bank * 32 + index * 2, color)
                if cpu.mem_read(0x05000600, 512) != expected:
                    raise SystemExit(f"button palette {bank}, tick {tick}, closing {closing}")
    if cpu.mem_read(dialog, 0x34) != before:
        raise SystemExit("button palette wrote to the dialog")


def check_pulse_inputs(machine, dim):
    """Test different source colors and a full counter past the first period."""
    cpu = machine.cpu
    dialog = machine.addr["gMainMenuDialog"]
    source, dest = 0x05000400, 0x05000420
    for color, peak in ((0xFFFF, 0x7FFF), (0x7BDE, 0x7BDE), (0x8000, 0x1CE7 if dim else 0x3DEF)):
        data = bytearray(b"\xA5" * 0x34)
        struct.pack_into("<I", data, 0x24, 95)
        cpu.mem_write(dialog, bytes(data))
        cpu.mem_write(source, struct.pack("<H", color))
        cpu.mem_write(dest - 2, b"\xA5" * 6)
        machine.call("MainMenuDialog_PulseColor", dialog, dest, source, thumb=False)
        struct.pack_into("<I", data, 0x24, 96)
        if cpu.mem_read(dialog, 0x34) != data or cpu.mem_read(source, 2) != struct.pack("<H", color):
            raise SystemExit("pulse changed the source, dialog or full counter")
        if cpu.mem_read(dest - 2, 6) != struct.pack("<3H", 0xA5A5, peak, 0xA5A5):
            raise SystemExit(f"pulse peak or adjacent color for {color:#06x}")


def check_save_indicator(machine, dim, rgb):
    """Drive the installed callback directly, once per simulated VBlank."""
    cpu = machine.cpu
    dialog = machine.addr["gMainMenuDialog"]
    cpu.mem_map(0x05000000, 0x1000)
    check_buttons(machine)
    check_pulse_inputs(machine, dim)
    ramp = save_ramp(rgb, dim)
    cpu.mem_write(0x050004A2, b"\xA5" * 6)
    cpu.mem_write(dialog, bytes(0x34))
    for tick in range(1, 65):
        machine.call("MainMenuDialog_SaveVBlank", thumb=False)
        amplitude = min(tick, 64 - tick)
        color = ramp[amplitude]
        expected = struct.pack("<3H", 0xA5A5, color, 0xA5A5)
        if cpu.mem_read(0x050004A2, 6) != expected:
            raise SystemExit(f"unexpected save indicator or adjacent color at tick {tick}")
    check("pulse counter", struct.unpack("<I", cpu.mem_read(dialog + 0x24, 4))[0], 64)

    # Use the pulse counter as a marker for the two one-shot actions.
    cpu.mem_map(0x04001000, 0x1000)
    action = machine.addr["MainMenuDialog_SaveVBlank"]
    cpu.mem_write(dialog + 0x2C, struct.pack("<II", action, action))
    cpu.mem_write(dialog + 0x10, struct.pack("<I", 64))
    cpu.mem_write(dialog + 0x22, struct.pack("<H", 3))
    for tick in range(8):
        check("still opening", machine.call("MainMenuDialog_Update", dialog, thumb=False), 0)
        check("open once", struct.unpack("<I", cpu.mem_read(dialog + 0x24, 4))[0], 65)
    check("open action cleared", struct.unpack("<I", cpu.mem_read(dialog + 0x2C, 4))[0], 0)
    # Skip the actual commit here. The cartridge test runs the active phase.
    cpu.mem_write(dialog, struct.pack("<I", 2))
    for tick in range(8):
        done = machine.call("MainMenuDialog_Update", dialog, thumb=False)
        check("close after eight updates", done, int(tick == 7))
        check("close once", struct.unpack("<I", cpu.mem_read(dialog + 0x24, 4))[0], 65 + done)
    check("close action cleared", struct.unpack("<I", cpu.mem_read(dialog + 0x30, 4))[0], 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save-text-x", type=int, default=2, help="expected save text origin in pixels")
    mode.add_argument("--palettes-only", action="store_true", help="skip the full menu navigation replay")
    add_pulse_options(parser)
    args = parser.parse_args()
    for link in args.links:
        check_menu_link(link, palettes_only=args.palettes_only, dim=args.dim_save, rgb=args.save_rgb,
                        save_text_x=args.save_text_x)
        menu = "" if args.palettes_only else f"menu, save text x={args.save_text_x}, notifications, tutorial prompts, "
        peak = f"{save_ramp(args.save_rgb, args.dim_save)[-1]:#06x}"
        print(f"{link} OK: {menu}button palettes and 64 save indicator updates, peak {peak}")
