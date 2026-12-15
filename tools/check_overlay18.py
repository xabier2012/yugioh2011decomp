"""Run overlay 18's menu stages on a private copy of the transition state."""

import struct

import card_prop
import lz
from card_text import LANGUAGES
from check_country import gradient
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc, UcError
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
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
    "func_ov018_021538f8", "func_02034b80", "func_ov018_02153530", "func_02052f50",
    "func_02003438", "func_02006fac", "Save_CommitProfile", "Save_ReadDownload",
    "Save_StoreDownload", "func_ov018_021575bc", "Display_FreeBuffer", "GameText_Free",
    "Card_FreeAll", "Heap_FreeTransitionGroups", "func_ov018_0214ed90",
    "Display_AllocBuffers", "func_02015a28", "Card_LoadAll", "GameText_Load",
    "func_02003344", "func_020031ac", "func_02003468", "func_ov018_0214ed00",
    "func_ov018_0215b14c", "func_ov018_0215a544", "func_ov018_0215a9e8",
    "func_ov018_0215aaa0", "func_ov018_0215ab44", "func_ov018_0215b64c",
    "func_ov018_0215ad84", "func_ov018_0215adc0", "func_ov018_0215b094",
    "func_ov018_0215b214", "func_ov018_0215b4cc", "func_ov018_0215b548",
    "func_ov018_0215b6b4", "func_ov018_0215b798", "func_ov001_02146088",
    "File_Load", "File_Free", "func_0201b5e0", "func_0201ba04", "func_0201bf58",
    "func_02051a80", "func_ov018_02151ea0", "func_ov018_02152d34",
    "func_ov018_02155774", "func_ov018_021514d4", "func_ov018_02150ed8",
    "func_ov018_021512fc", "func_ov018_02151350", "func_ov018_02154f04",
    "func_ov018_021550a4", "func_ov018_02158eb8", "func_02034df4",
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


def check_overlay18_menu(parent, addresses, messages, graphics, main_size):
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
    touch = addresses["data_020b6a30"]
    dialog = addresses["data_ov018_02236d40"]
    index_at, text_at = 0x02320000, 0x02380000
    state = addresses["data_ov018_0215e68c"]
    work = addresses["data_ov018_0215e740"]
    pointer = addresses["data_ov018_0215e680"]
    game = addresses["gGameState"]
    profile = addresses["gSaveProfile"]
    timer = addresses["data_020a9e90"]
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
            if word(state) == 1:
                if paths[-1] == "/common/okbutton_obj.lz5bg":
                    expected = ("OBJD",)
                elif paths[-1] == "/common/mojiwaku.lz5bg":
                    saving = word(dialog + 0x20) >> 16 == 3
                    expected = ("PALT", "BGDT") * (4 if saving else 6)
            if tuple(blocks) != expected:
                raise SystemExit(f"overlay 18 {paths[-1]} handlers: {blocks}")
            blocks.clear()
            releases.append(paths[-1])
        elif name in ("func_0201b5e0", "func_0201ba04", "func_0201bf58"):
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
        elif name == "func_02006fac":
            texts.append(uc.reg_read(UC_ARM_REG_R1))
        elif name == "func_02034b80":
            sounds.append(arg)
        elif name == "Save_CommitProfile":
            commits.append(word(game + 0x34))
            result = 1
        elif name in ("Save_ReadDownload", "Save_StoreDownload"):
            raise SystemExit(f"unexpected download access: {name}")
        elif name == "Display_FreeBuffer":
            freed.append(arg)
        elif name in ("GameText_Free", "Card_FreeAll", "Heap_FreeTransitionGroups"):
            cleanup.append(name)
        elif name == "func_020031ac":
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
        if paths != list(GRAPHICS) or releases != paths:
            raise SystemExit(f"menu graphic order: {paths}, released {releases}")
        palette = bytearray(0x800)
        colors = cpu.mem_read(addresses["data_0209b4b4"], 32)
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
            check("dialog text", texts[i], text_at + word(index_at + 4 * message))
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

    def exit_menu(page, action, first, callback):
        initial_delay = word(timer + 4)
        select_page(page)
        check("menu confirmation", word(menu + 12) & 0xFFFF, 32)
        check("fade target", word(work + 0x78), 0xFFFFFFF0 if page == 0 else 16)
        for _ in range(11):
            tick()
            check("countdown during fade", word(menu + 12) & 0xFFFF, 32)
        for remaining in reversed(range(32)):
            tick()
            check("exit countdown", word(menu + 12) & 0xFFFF, remaining)
        check("menu action", word(state + 8), action)
        check("menu exit", word(menu), 7)
        tick()
        check("cleanup stage", word(state), 2)
        request = addresses["gOverlayState"]
        check("premature menu transition", word(request + 32), 0)
        tick()
        if freed != [1, 2] or cleanup != ["GameText_Free", "Card_FreeAll", "Heap_FreeTransitionGroups"]:
            raise SystemExit(f"menu cleanup: {freed}, {cleanup}")
        check("main planes off", word(0x04000000) & 0x1F00, 0)
        check("sub planes off", word(0x04001000) & 0x1F00, 0)
        check("saved menu selection", word(game + 0x12B0), action)
        check("menu request", word(request), first)
        check("menu companion", word(request + 4), 28)
        check("pending menu transition", word(request + 32), 1)
        check("next callback", word(request + 36), addresses[callback])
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

    # Replay the setup handoff before each input route, without replacing profile fields.
    texts, sounds, commits, freed, cleanup = [], [], [], [], []
    seen, cues, paths, blocks, releases = [], [], [], [], []
    language = 5
    identity = parent.mem_read(profile + 12, 0x70)
    if identity[1:5] != b"Tes\0":
        raise SystemExit("missing setup name entering overlay 18")
    exits = []
    for route in (buttons, stylus):
        reset()
        enter_menu(0)
        notifications(0, [26])
        route()
        if cpu.mem_read(profile + 12, len(identity)) != identity:
            raise SystemExit("overlay 18 changed the setup name, region or appearance")
        exits.append(bytes(cpu.mem_read(0x02000000, main_size)))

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
        if mode == 0:
            stylus()
    return exits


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
        update = (before, "func_01ff9da4", stages[1])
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
                check("direct callback", word(game), addresses["func_02019358"] | 1 if value == 0 else entry)
                check("direct stage", word(stage), 0 if value == 0 else 3)
    for handle in hooks:
        cpu.hook_del(handle)
    cpu.mem_unmap(page, 0x1000)
