"""Check the two field effect presentations before the draw response window."""

import struct

import card_picture64
import lz
import ntbg
from check_phase_display import MAIN_OBJ, MAIN_PALETTE, display_uploads, phase_transfers
from check_shift import check
from check_turn_display import mix_palette
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
)

EXT = "Display_QueueOwnedObjExtPalette"
# Separate resident animation banks, temporary uploads and palette work buffers.
FRAME = 0x023B9000
PICTURE = 0x023BA000
PALETTES = 0x023BB000
ART = 0x0641F000


def animation(files, name, base, offset, size, *, extended=False):
    """The loader retains four banks and a work area until the last frame."""
    # Effect017 uses seven child animations and a double-size character bank.
    offsets = (0, 0x200, 0xA00, 0xC00, 0x1000, 0x2400, 0x2800)
    work = 0x5C if extended else 0xB8
    if name == "Effect017":
        offsets = (0, 0x200, 0xC00, 0xE00, 0x1000, 0x3200, 0x3400)
        work = 7 * 0x5C
    for i, suffix in enumerate(("ncer", "nanr", "nmcr", "nmar", "ncgr", "nclr")):
        path = f"/Duel2D/effect2d/{name}.LZ{suffix}"
        raw = lz.decompress(files[path.lower()])
        member = base + offsets[i]
        if i == 4:
            yield "Heap_Alloc", base + offsets[-1], work
        if len(raw) > offsets[i + 1] - offsets[i]:
            raise SystemExit(f"oversized effect member {path}")
        yield "File_Load", path, member, raw
        if i == 4:
            check("effect character bytes", len(raw) - 0x30, size)
            yield MAIN_OBJ, member + 0x30, offset, raw[0x30:]
            yield "release", member
        if i == 5:
            if extended:
                yield EXT, member + 0x28, 0x1800, raw[0x28:0x228], member
            else:
                yield MAIN_PALETTE, member + 0x28, 0x180, raw[0x28:0x48]
                yield "release", member


def effect_transfers(files, side, picture):
    effect, first, second = 0x023B0000, 0x023B3000, 0x023B6000
    palette = bytes([1]) * 512
    yield EXT, PALETTES + 0x200, 0x1E00, palette, 0
    yield EXT, PALETTES + 0x800, 0x1C00, bytes([2]) * 512, 0
    if side:
        yield from animation(files, "ef_card1_2011", first, 0x1A800, 0x800, extended=True)
        yield from animation(files, "ef_card2_2011", second, 0x1F000, 0x1000, extended=True)
        path = "/Duel2D/card_frame48_kouka.LZ5bg"
        frame = ntbg.decode(files[path.lower()])
        check("effect frame size", len(frame), 0xA40)
        yield "File_Load", path, FRAME, frame
        yield MAIN_OBJ, FRAME + 0x240, 0x1A800, frame[0x240:]
        yield "Card_LoadPicture64", 0x1DA5, PICTURE, picture
        # The frame supplies the last bank of the combined palette.
        palette = picture[0x1C:0x1FC] + frame[0x1FC:0x21C]
        yield EXT, PALETTES + 0x800, 0x1C00, palette, 0
        yield "release", FRAME
        yield EXT, PICTURE + 0x1C, 0x1800, palette, PICTURE
    yield from animation(files, "Effect001", effect, 0x15D80, 0x1000)
    white = palette[:2] + b"\xFF\x7F" * 255
    for start, end in ((palette, white), (white, palette)):
        for step in range(6):
            colors = mix_palette(start, end, step, duration=5)
            source = PALETTES + (0x800 if side else 0x200)
            yield "Display_QueueObjExtPalette", source, 0x1C00 if side else 0x1E00, colors
    for base in (effect, first, second) if side else (effect,):
        for delta in (0, 0x200, 0xA00, 0xC00, 0x2800):
            yield "release", base + delta
    yield from phase_transfers(0, files, False, restore_only=True)


def picture_tiles(picture):
    """Expand each packed pair in tile order with its DFPL bank in the high nibble."""
    _, banks = card_picture64.layout(picture)
    return bytes(
        picture[banks + i // 32] << 4 | pixel
        for i, pair in enumerate(picture[696:696 + 2048])
        for pixel in (pair & 15, pair >> 4)
    )


def play_effect(buttons, poll, side, slot, files, events):
    """Run the two update routines and the effect draw, stopping at renderer submission."""
    addr, cpu, word = buttons.addresses, buttons.cpu, buttons.word
    display = addr["data_ov003_022956c4"]
    model = addr["data_ov003_0229777c"]
    state = model + 0xC0C
    field = addr["data_ov003_022963f8"]
    location = 0x21 if side else slot * 2
    selection = 0x17 if side else 0x4000 | location
    check("effect selection and source", word(field + 0x8B8), selection | location << 16)
    check("effect selection copy", word(field + 0x8BC) & 0xFFFF, selection)
    check("effect model source", word(state + 0x14) & 0xFFFF, location)
    check("effect model card", word(state + 8), 0x1DA5)
    position = (4, 16, 200) if side else (144 if slot else -140, 1, 42)
    if struct.unpack("<3i", cpu.mem_read(state + 0x2C, 12)) != position:
        raise SystemExit(f"wrong effect model position for {side}/{slot}")

    # The lesson test skips the original palette allocations.
    for i in range(5):
        buttons.store(addr["data_ov003_022943e0"] + i * 4, PALETTES + i * 512)
    cpu.mem_write(PALETTES, bytes([2]) * 512 + bytes(512) + bytes([1]) * 512 + bytes(1024))
    picture = files["/card/card_5bg64x64.bin"]
    tiles = picture_tiles(picture)
    guard = b"\xCC" * 4
    blank = bytes([0xCC]) * len(tiles)
    cpu.mem_write(ART - 4, guard + blank + guard)
    draws = []
    x, y = (128, 96) if side else (194 if slot else 62, 123)

    def submit(uc, pc, size, data):
        check("effect renderer", uc.reg_read(UC_ARM_REG_R0), display + 0xBC4)
        xy = uc.reg_read(UC_ARM_REG_R1)
        check("effect X", word(xy), x << 12)
        check("effect Y", word(xy + 4), y << 12)
        draws.append(uc.reg_read(UC_ARM_REG_R2) - display)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    transfers = list(effect_transfers(files, side, picture))
    pc = addr["func_ov003_0215f9b8"]
    hook = cpu.hook_add(UC_HOOK_CODE, submit, begin=pc, end=pc)
    try:
        with display_uploads(buttons, events, transfers, "func_ov003_02163808", []):
            for tick in range(77):
                check("effect display", word(display + 0xCE8), 6 if tick == 0 else 16 if tick < 75 else 0)
                check("effect model", word(state), 5)
                check("effect model clock", word(state + 16), tick if tick < 76 else 1)
                poll(busy=1)
                check("waiting for effect", word(addr["data_ov003_0229a360"] + 16), 3)
                draws.clear()
                for owner, name in (
                    (display, "func_ov003_02168820"),
                    (model, "func_ov003_0218d324"),
                    (display, "func_ov003_021688dc"),
                ):
                    cpu.reg_write(UC_ARM_REG_R0, owner)
                    buttons.call(addr[name], limit=500000)
                expected = [0xCC] if 13 <= tick <= 72 else []
                if side and 1 <= tick <= 73:
                    expected.extend((0x358, 0x424))
                if draws != expected:
                    raise SystemExit(f"effect draw {side}/{slot} at {tick}: {draws}, expected {expected}")
    finally:
        cpu.hook_del(hook)
    check("effect model stopped", word(state), 0)
    if cpu.mem_read(ART - 4, len(tiles) + 8) != guard + (tiles if side else blank) + guard:
        raise SystemExit("effect picture expansion or bounds")
