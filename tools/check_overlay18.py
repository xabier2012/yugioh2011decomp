"""Run overlay 18's first stage on a private copy of the transition state."""

import struct

import card_prop
import lz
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


def check_overlay18_init(parent, addresses, props, ids, graphics):
    eligible = eligible_cards(props, ids)
    threshold = (9 * len(eligible) + 9) // 10
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    ram = bytes(parent.mem_read(0x02000000, 0x400000))
    cpu.mem_map(0x02000000, len(ram))
    cpu.mem_map(0x04000000, 0x2000)
    cpu.mem_map(0x05000000, 0x1000)
    cpu.mem_map(0x06800000, 0xA4000)
    cpu.mem_map(0x07000000, 0x1000)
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
            if tuple(blocks) != GRAPHICS.get(paths[-1]):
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
        seen.clear()
        cues.clear()
        paths.clear()
        blocks.clear()
        releases.clear()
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
        menu = addresses["data_ov018_02236450"]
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

    # First consume the actual button route without replacing profile fields.
    seen, cues, paths, blocks, releases = [], [], [], [], []
    reset()
    language = 5
    identity = cpu.mem_read(profile + 12, 0x70)
    if identity[1:5] != b"Tes\0":
        raise SystemExit("missing setup name entering overlay 18")
    enter_menu(0)
    if cpu.mem_read(profile + 12, len(identity)) != identity:
        raise SystemExit("overlay 18 changed the setup name, region or appearance")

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
