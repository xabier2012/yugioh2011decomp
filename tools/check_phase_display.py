"""Replay phase display notifications in the linked duel overlay."""

import struct
from contextlib import contextmanager

import bgmap
import bgtiles
import ntbg
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
)

NAME_VRAM = 0x06608580
SCRATCH = 0x023D0000
SUBMIT = "NNS_G2dEntryOamManagerOam"
MAP = "GX_LoadBG3Scr"
MAIN_TILES = "func_02083800"
MAIN_OBJ = "func_020833d0"
SUB_OBJ = "func_0208340c"
MAIN_PALETTE = "GX_LoadOBJPltt"
SUB_PALETTE = "GXS_LoadOBJPltt"


def phase_transfers(slot, files, opponent, *, icons_only=False, restore_only=False):
    """Expected calls and payloads, with separate addresses to identify each release."""
    phase = {0: "dp", 1: "sp", 2: "m1", 3: "bp", 4: "m2", 5: "ep"}[slot]
    stage, variant = (2, "b") if opponent else (1, "a")
    paths = (
        f"/Duel2D/phase_name_{phase}.LZ5bg", f"/Duel2D/duel_stage_phase{stage}_P.LZ5bg",
        f"/duel2d/phase_{phase}_{variant}_2011.LZ5bg", f"/duel2d/phase_{phase}_c_2011.LZ5bg",
        "/duel2d/thinking_bg.LZ5bg", "/Duel2D/chain_anime_pal16.LZ5bg",
        "/Duel2D/info_icons_3.LZ5bg", "/Duel2D/info_icons_31.LZ5bg",
    )
    # Several commands reload the two icons without displaying another banner.
    indices = range(4, 6) if restore_only else range(6 if icons_only else 0, len(paths))
    for i in indices:
        path = paths[i]
        member = 0x023B0000 + i * 0x4000
        raw = ntbg.decode(files[path.lower()])
        if len(raw) > 0x4000:
            raise SystemExit(f"oversized phase asset {path}")
        yield "File_Load", path, member, raw
        parts = ntbg.blocks(raw)
        if b"OBJD" in parts:
            sheet, pos = bgtiles.object_layout(raw, *parts[b"OBJD"])
            tiles = raw[pos:pos + sheet.byte_count]
            if i == 0:
                check("phase name size", len(tiles), 0x600)
                yield "MIi_CpuCopyFast", member + pos, NAME_VRAM, tiles
            else:
                if i != 5:
                    palette = MAIN_PALETTE if i == 3 else SUB_PALETTE
                    yield palette, member + 0x1C, 0xE0 if i == 3 else 0x1C0, raw[0x1C:0x3C]
                offset = {3: 0x15D80, 5: 0x16580, 6: 0x200, 7: 0x380}[i]
                yield MAIN_OBJ if i in (3, 5) else SUB_OBJ, member + pos, offset, tiles
        else:
            grid = bgmap.layout(raw)
            if i == 4:
                yield "GX_LoadBGPltt", member + 0x1C, 0x1E0, raw[0x1C:0x3C]
            if i != 1:
                yield "Heap_Alloc", SCRATCH, 0x2000
                size, base = (198, 0x1240) if i == 2 else (768, 0xF280)
                check("phase map cells", grid.width * grid.height, size)
                cells = struct.unpack_from(f"<{size}H", raw, grid.start)
                screen = struct.pack(f"<{size}H", *(base + cell for cell in cells))
                # The narrow banner uses nine rows with a 32-cell destination pitch.
                pitch = 44 if i == 2 else len(screen)
                for row in range(len(screen) // pitch):
                    pos = row * pitch
                    yield MAP, SCRATCH + pos, row * 64, screen[pos:pos + pitch]
                yield "release", SCRATCH
            offset = {1: 0xF2C0, 2: 0x9000, 4: 0x5000}[i]
            block, length = parts[b"BGDT"]
            tiles = raw[grid.tile_start:block + length]
            yield "func_020836f0" if i == 1 else MAIN_TILES, member + grid.tile_start, offset, tiles
        yield "release", member


def display_transfers(buttons, files, events, player, slot=None):
    """Check a full banner load or just the two icon transfers."""
    opponent = buttons.word(buttons.player) != player
    transfers = list(phase_transfers(slot or 0, files, opponent, icons_only=slot is None))
    offsets = [] if slot is None else [0xC8, 0x148]
    return display_uploads(buttons, events, transfers, "func_ov003_021607f8", offsets)


@contextmanager
def display_uploads(buttons, events, transfers, caller, offsets):
    """Check the ordered allocations, transfers and releases during one display."""
    cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
    wrapper = "func_ov003_0214673c"
    check("phase file slot", word(addr["data_ov003_02294570"]), addr[wrapper])
    callers = []
    pending = iter(transfers)
    sprites = []

    def consume(name):
        item = next(pending, None)
        while item and item[0] == "release":
            if not events or events.pop(0) != ("buffer", item[1]):
                raise SystemExit(f"missing phase release at {item[1]:#x}")
            item = next(pending, None)
        if events or (item and item[0]) != name:
            raise SystemExit(f"phase display got {name}, expected {item and item[0]}, events {events}")
        return item and item[1:]

    def intercept(uc, pc, size, name):
        if name == wrapper:
            callers.append(uc.reg_read(UC_ARM_REG_LR) - addr[caller])
            return
        a, b, c = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 0
        if name == SUBMIT:
            check("phase OAM manager", a, addr["data_ov003_0229444c"])
            check("phase OAM count", c, 1)
            sprites.append(struct.unpack("<3H", uc.mem_read(b, 6)))
        elif name == "File_Load":
            path, result, raw = consume(name)
            if uc.mem_read(a, len(path) + 1) != path.encode() + b"\0" or (b, c) != (4, 0):
                raise SystemExit(f"expected phase file {path}, alignment 4 and group 0")
            if raw is None:
                # The localized turn maps use the linked loader and decoder.
                return
            uc.mem_write(result, raw)
        elif name == "Card_LoadPicture64":
            cid, result, raw = consume(name)
            check("effect artwork CID", a, cid)
            uc.mem_write(result, raw)
        elif name == "Heap_Alloc":
            result, length = consume(name)
            if (a, b, c) != (length, 4, 0):
                raise SystemExit(f"expected display allocation of {length} bytes")
        elif name != "DC_FlushRange":
            if name == "MIi_CpuCopyFast" and b != NAME_VRAM:
                return
            if name == "Display_QueueOwnedObjExtPalette":
                source, offset, data, owner = consume(name)
                check("extended palette owner", uc.reg_read(UC_ARM_REG_R3), owner)
            else:
                source, offset, data = consume(name)
            check(name + " source", a, source)
            check(name + " offset", b, offset)
            check(name + " size", c, len(data))
            if uc.mem_read(a, c) != data:
                raise SystemExit(f"phase transfer mismatch at {name} +{b:#x}")
            if name == MAIN_PALETTE:
                # Turn animation reads the two palettes back from OBJ memory.
                uc.mem_write(0x05000200 + b, data)
            if name == "MIi_CpuCopyFast":
                return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    try:
        names = {item[0] for item in transfers} - {"release"}
        if "Display_QueueOwnedObjExtPalette" in names:
            # A slot-local effect must not request the centered card picture.
            names.add("Card_LoadPicture64")
        for name in names | {SUBMIT, "DC_FlushRange", wrapper}:
            pc = addr[name]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))
        yield transfers, sprites
        consume(None)
        if callers != offsets:
            raise SystemExit(f"unexpected phase loader return offsets {callers}")
    finally:
        for handle in hooks:
            cpu.hook_del(handle)


@contextmanager
def phase_display(buttons, files, events, player, slot):
    """Run one banner and its completion before the response windows load their buttons."""
    cpu, addr, word = buttons.cpu, buttons.addresses, buttons.word
    hud = addr["data_ov003_022972d4"]
    state = buttons.start_state
    control = addr["data_ov003_0229a360"]
    check("phase HUD enabled", word(hud), 1)
    owner = word(hud + 12)
    side_timer = 128 if owner == 0xFFFFFFFF else 256 if owner != player else 0
    phase = word(hud + 16)
    guard = b"\xA5" * 4

    def advance():
        check("display owner", word(hud + 12), player)
        check("display phase", word(hud + 16), slot)
        check("previous display phase", word(hud + 20), phase)
        check("phase button selection", word(buttons.owner + 4), slot)
        if cpu.mem_read(NAME_VRAM - 4, len(name_tiles) + 8) != guard + name_tiles + guard:
            raise SystemExit("phase name copy or bounds")
        # All phases except Battle skip from clock 8 to 18. The two HUD countdowns
        # advance independently, even after the banner has disappeared.
        duration = 59 if slot == 3 else 49
        for elapsed in range(max(duration, side_timer // 4)):
            clock = elapsed + (10 if slot != 3 and elapsed >= 8 else 0)
            check("phase banner active", word(state), 4 if elapsed < duration else 0)
            check("phase banner kind", word(state + 4), slot)
            check("phase banner clock", word(state + 8), clock if elapsed < duration else 0)
            check("side countdown", word(hud + 0x1C), max(side_timer - 4 * elapsed, 0))
            check("phase countdown", word(hud + 0x20), max(256 - 8 * elapsed, 0))
            buttons.call(addr["func_ov003_021c4028"] | 1)
            check("phase command still active", word(control + 12), 1)
            sprites.clear()
            for owner, update in ((hud, "func_ov003_02185690"), (state - 0xCE8, "func_ov003_02168820")):
                cpu.reg_write(UC_ARM_REG_R0, owner)
                buttons.call(addr[update], limit=150000)
            check("phase sprite count", len(sprites), 2 if 35 <= clock + 1 <= 52 else 0)
            for i, (attr0, attr1, attr2) in enumerate(sprites):
                check("phase sprite tile and palette", attr2, 0x72BB + 4 * i)
                check("phase sprite affine", attr0 >> 8, int(clock >= 44))
                if clock < 44:
                    x = ((55, 116), (37, 131), (56, 173), (54, 119), (55, 172), (63, 107))[slot]
                    check("phase sprite position", attr1, 0x8000 | x[i])
        check("phase banner idle", word(state), 0)
        check("phase banner reset", word(state + 8), 0)
        check("side countdown finished", word(hud + 0x1C), 0)
        check("phase countdown finished", word(hud + 0x20), 0)

    with display_transfers(buttons, files, events, player, slot) as (transfers, sprites):
        name_tiles = transfers[1][-1]
        cpu.mem_write(NAME_VRAM - 4, guard + b"\xCC" * len(name_tiles) + guard)
        yield advance
