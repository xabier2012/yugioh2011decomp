"""Replay race object damage and protection on course 1 with controlled contacts."""

import argparse
import struct
from functools import partial
from pathlib import Path

import lz
import pac
import race_gimmick
import race_road
from check_display_cells import expect
from check_race import check_archive
from check_race_edge import CENTER_Z, OBJECTS
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R6,
    UC_ARM_REG_R9,
    UC_ARM_REG_SP,
)

CONTEXT = 0x02200000
OBJECT = CONTEXT + 0x7428
MODEL = 0x02220000
RIDER = 0x02230000
ROAD = 0x02250000
FRAME = MODEL + 0x800
STRIDE = 0x3E0
STOP = 0x023F8000


def fixture(archive):
    """Supply the missing type 2 and 3 objects and reuse one stock point for type 1."""
    members = pac.parse_pac(archive)
    by_name = dict(members)
    for course in range(7):
        slots = race_gimmick.decode(lz.decompress(by_name[f"racegimmickdata{course}.lzbin"]))
        expect("unused slots", ("3" in slots, "4" in slots), (False, False))
    source = by_name[OBJECTS]
    slots = race_gimmick.decode(lz.decompress(source))
    expect("type 0 count", len(slots["1"]), 6)
    slots["2"] = [slots["1"].pop()]
    slots["3"] = [slots["5"][0]]
    slots["4"] = [[-862550, 1310721, 18882560]]
    changed = lz.compress(race_gimmick.encode(slots), source[0])
    return pac.pack_pac([(name, changed if name == OBJECTS else data) for name, data in members])


def load_objects(cpu, addresses):
    """Keep the original constructors and road lookups. Supply model and animation handles."""
    loader = addresses["func_ov029_021751c8"]
    resume = loader + 0x3D0
    gate = OBJECT + 9 * STRIDE
    last = gate + STRIDE

    def intercept(uc, pc, size, name):
        if pc == resume:
            if struct.unpack("<I", uc.mem_read(last + 0x78, 4))[0]:
                uc.emu_stop()
            return
        result = {"resource": MODEL, "model": MODEL + 0x400, "animation": 0}[name]
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    try:
        for pc, name in ((addresses["func_ov028_02150184"], "resource"),
                         (addresses["func_ov028_02150124"], "model"),
                         (addresses["func_ov029_02174068"], "animation"), (resume, "return")):
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))
        cpu.mem_write(CONTEXT, struct.pack("<I", CONTEXT + 0x10000))
        cpu.reg_write(UC_ARM_REG_R0, CONTEXT)
        cpu.reg_write(UC_ARM_REG_R1, 0)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(loader, STOP, count=4000000)
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
    expect("last constructor", cpu.reg_read(UC_ARM_REG_PC), resume)
    first = OBJECT + 3 * STRIDE
    for obj, kind, segments in ((first, 0, 2), (gate, 2, 1), (last, 3, 2)):
        expect("type", struct.unpack("<I", cpu.mem_read(obj, 4))[0], kind)
        expect("segments", struct.unpack("<I", cpu.mem_read(obj + 0x78, 4))[0], segments)
    expect("type 2 row", struct.unpack("<I", cpu.mem_read(gate + 8, 4))[0], 35)
    expect("type 3 row", struct.unpack("<I", cpu.mem_read(last + 8, 4))[0], 10)
    expect("type 3 radius", struct.unpack("<I", cpu.mem_read(last + 0x48, 4))[0], 0x30000)
    timed = gate - STRIDE
    expect("type 1 control", struct.unpack("<I", cpu.mem_read(timed, 4))[0], 1)
    return tuple(bytes(cpu.mem_read(obj, STRIDE)) for obj in (first, timed, gate, last))


def replay(cpu, addresses, loaded, *, common, type0, type2, type3, type8, duration, cooldown):
    def store(addr, value):
        cpu.mem_write(addr, struct.pack("<I", value))

    def word(offset):
        return struct.unpack("<I", cpu.mem_read(RIDER + offset, 4))[0]

    def call(name, *args):
        for reg, arg in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), args):
            cpu.reg_write(reg, arg)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        cpu.emu_start(addresses[name], STOP, count=200000)
        expect("return from " + name, cpu.reg_read(UC_ARM_REG_PC), STOP)
        return cpu.reg_read(UC_ARM_REG_R0)

    ordinary, timed, gate, radial = load_objects(cpu, addresses)
    store(CONTEXT + 0x178, RIDER)
    store(CONTEXT + 0x1BC, MODEL + 0x1000)
    store(CONTEXT + 0x7424, 1)
    store(MODEL + 0x460, FRAME)

    def setup(obj, *, life=42, timer=12, effect=0):
        cpu.mem_write(OBJECT, obj)
        descriptor, row = struct.unpack_from("<II", obj, 4)
        # One object and one rider on the same row. Supply a zero distance table.
        cpu.mem_write(ROAD, bytes(cpu.mem_read(descriptor, 0x6C)))
        store(ROAD + 0x5C, 0x02260000)
        store(OBJECT + 4, ROAD)
        cpu.mem_write(RIDER, bytes(0x800))
        cpu.mem_write(RIDER, struct.pack("<II", row, ROAD))
        cpu.mem_write(RIDER + 0x534, struct.pack("<4I", timer, effect, 0, life))
        store(RIDER + 0x1C0, 0x5000)
        store(RIDER + 0x104, 4096)
        for offset in (0xC8, 0xF8):
            cpu.mem_write(RIDER + offset, obj[12:24])

    def dispatch():
        call("Race_DispatchObjectContacts", CONTEXT, 0)
        return word(0x540), word(0x534), word(0x1C0), word(0x70C), word(0x764)

    def position(offset):
        return struct.unpack("<3i", cpu.mem_read(RIDER + offset, 12))

    def check_transform(obj, contact):
        expect("contact timer", word(0x714), 15)
        expect("display position", cpu.mem_read(MODEL + 0x1024, 12), struct.pack("<3i", *contact))
        expect("display rotation", cpu.mem_read(MODEL + 0x1030, 36), obj[0x18:0x3C])

    unchanged = (42, 12, 0x5000, 0, 0)
    setup(ordinary)
    store(RIDER + 0x500, 8192)
    store(RIDER + 0x504, 6144)
    remaining = 12 - (type0 + 2) // 3
    expect("type 0", dispatch(), (42 - type0, remaining, 0x37FF, cooldown, 0x10))
    x, y, z = position(0xC8)
    check_transform(ordinary, (x, y, z))
    expect("rider position", position(0xBC), (x - 8192, y, z))
    expect("second point", position(0xD4), (x - 2048, y, z))
    for offset in (0xC8, 0xF8):
        cpu.mem_write(RIDER + offset, ordinary[12:24])
    expect("type 0 cooldown", dispatch(), (42 - type0, remaining, 10034, cooldown, 0x10))
    setup(ordinary, life=type0)
    expect("fatal obstacle", dispatch(), (0, 12, 0, cooldown, 0x40))
    setup(ordinary, effect=1)
    expect("protected rider", dispatch(), (42 - type0 // 2, remaining, 0x37FF, cooldown, 0x10))

    # Type 1 must still ask the dispatcher for the shared amount.
    shared = (42 - common, 12 - (common + 2) // 3, 0x37FF, cooldown, 0x10)
    for frame in (0, 120 * 4096 - 1, 120 * 4096, 239 * 4096, 239 * 4096 + 1):
        setup(timed)
        store(FRAME, frame)
        if 120 * 4096 <= frame <= 239 * 4096:
            expect("inactive type 1", dispatch(), unchanged)
            expect("no contact", word(0x714), 0)
        else:
            expect("type 1", dispatch(), shared)
            check_transform(timed, position(0xC8))

    # Only the second point intersects. The displayed contact precedes repositioning.
    for obj, expected in ((ordinary, unchanged), (timed, shared)):
        setup(obj)
        store(FRAME, 0)
        store(RIDER + 0x500, 8192)
        store(RIDER + 0x504, 6144)
        x, y, z = struct.unpack_from("<3i", obj, 12)
        outside = (x + 0x100000, y, z)
        for offset in (0xC8, 0xF8):
            cpu.mem_write(RIDER + offset, struct.pack("<3i", *outside))
        cpu.mem_write(RIDER + 0xD4, obj[12:24])
        expect("second point only", dispatch(), expected)
        if obj == timed:
            check_transform(timed, outside)
            x, y, z = position(0xD4)
            expect("second point position", position(0xBC), (x - 6144, y, z))
            expect("rebuilt contact", position(0xC8), (x + 2048, y, z))
        else:
            expect("type 0 miss", word(0x714), 0)

    def cross(frame, hit=True, **kwargs):
        setup(gate, **kwargs)
        store(FRAME, frame)
        x, y = struct.unpack_from("<2i", gate, 12)
        for offset, delta in ((0xF8, 0x3000), (0xC8, -0x3000 if hit else 0x4000)):
            cpu.mem_write(RIDER + offset, struct.pack("<3i", x + delta, y, CENTER_Z))
        return dispatch()

    remaining = 12 - (type2 + 2) // 3
    normal = (42 - type2, remaining, 0x3002, cooldown, 0x410)
    for frame in (0, 39 * 4096, 90 * 4096):
        expect("inactive frame", cross(frame), unchanged)
    for frame in (39 * 4096 + 1, 48 * 4096, 90 * 4096 - 1):
        expect("active frame", cross(frame), normal)
    expect("no crossing", cross(48 * 4096, False), unchanged)
    for effect in (1, 3):
        expect("half damage", cross(48 * 4096, effect=effect), (42 - type2 // 2, remaining, 0x3002, cooldown, 0x410))
    expect("fatal crossing", cross(48 * 4096, life=type2), (0, 12, 0, cooldown, 0x440))
    expect("crash flag", word(0x56C), 4)
    expect("first hit", cross(48 * 4096), normal)
    expect("cooldown still scales speed", dispatch(), (42 - type2, remaining, 0x1CCF, cooldown, 0x410))

    inner, outer, first_frame = (22, 20, 45) if type3 == "edited" else (10, 8, 30)
    threshold = first_frame * 4096
    inner_hit = (42 - inner, 12 - (inner + 2) // 3, 0x37FF, cooldown, 0x10)
    outer_hit = (42 - outer, 12 - (outer + 2) // 3, 0x4402, cooldown, 0x210)

    # Keep both constructed segments for the first check on the opening straight.
    setup(radial)
    store(FRAME, 0)
    expect("type 3 center", dispatch(), inner_hit)
    check_transform(radial, position(0xC8))

    def radial_hit(distance, frame, *, previous=None, **kwargs):
        setup(radial, **kwargs)
        store(FRAME, frame)
        # Isolate the two radii at the origin. A supplied segment starts at the previous point.
        cpu.mem_write(OBJECT + 12, bytes(12))
        store(OBJECT + 0x78, int(previous is not None))
        point = struct.pack("<3i", distance, 0, 0)
        cpu.mem_write(RIDER + 0xC8, point)
        if previous is not None:
            point = struct.pack("<3i", previous, 0, 0)
            cpu.mem_write(OBJECT + 0x7C, point)
        cpu.mem_write(RIDER + 0xF8, point)
        result = dispatch()
        expect("restored outer radius", struct.unpack("<I", cpu.mem_read(OBJECT + 0x48, 4))[0], 0x30000)
        return result

    expect("type 3 early center", radial_hit(0, threshold - 1), inner_hit)
    check_transform(radial, (-0x1E000, 0, -4096))
    expect("type 3 inner only", radial_hit(0x1DFFF, threshold), (*inner_hit[:4], 0x210))
    check_transform(radial, (0x1E000, 0, -4096))
    for distance in (0x1E000, 0x22000, 0x2FFFF):
        expect("type 3 inactive ring", radial_hit(distance, threshold - 1), unchanged)
        expect("type 3 active ring", radial_hit(distance, threshold), outer_hit)
        expect("no inner display", word(0x714), 0)
    expect("type 3 outer limit", radial_hit(0x30000, threshold), unchanged)
    expect("early segment", radial_hit(0x24000, threshold - 1, previous=0x22000), unchanged)
    expect("restored contact", position(0xC8), (0x24000, 0, 0))
    expect("active segment", radial_hit(0x24000, threshold, previous=0x22000), outer_hit)
    expect("adjusted contact", position(0xC8), (0x22000, 0, 0))
    expect("protected ring", radial_hit(0x22000, threshold, effect=3), (42 - outer // 2, *outer_hit[1:]))
    expect("fatal center", radial_hit(0, threshold, life=inner), (0, 12, 0, cooldown, 0x240))

    setup(ordinary, effect=1)
    expect("driver damage", call("Race_ApplyDriverImpact", RIDER, 5), 2)
    expect("driver event", (word(0x540), word(0x534), word(0x764)), (40, 10, 0x80))
    expect("driver cooldown", call("Race_ApplyDriverImpact", RIDER, 5), 0)
    setup(ordinary, timer=1)
    expect("other rider", call("Race_HitOtherDriver", RIDER + 0x800, RIDER), 3)
    expect("expired timer", (word(0x540), word(0x534), word(0x764)), (39, 0, 0x10))
    expect("other rider cooldown", word(0x70C), 150)

    # Enter the timer block in the driver update, with periodic road damage off.
    # The model's display byte follows bit 1 of the decremented counter.
    update = addresses["Race_UpdateDriverEffects"] + 0xA00
    model = MODEL + 0x2000
    store(addresses["gRaceState"] + 12, CONTEXT)
    store(CONTEXT + 0x190, model)

    # Race setup clears 0x78C bytes per driver and copies life from 0x8C-byte records.
    settings = 0x02270000
    store(CONTEXT, settings)
    lives = (42, 75, 38, 66)
    for i, life in enumerate(lives):
        rider = RIDER + 0x800 * i
        store(CONTEXT + 0x178 + i * 4, rider)
        record = settings + 0x8C * i
        store(record + 0x84, 1)
        store(record + 0x88, 50)
        store(record + 0x8C, life)
        store(record + 0x90, 10 + i)
        store(record + 0x94, 20 + i)
        store(record + 0x98, i % 2)
        cpu.mem_write(rider, b"\xA5" * 0x790)
    store(CONTEXT + 0x4C, 0)
    call("Race_InitDrivers")
    expect("empty race", word(0x70C), 0xA5A5A5A5)
    for course, mode, lineup, count in ((2, 0, 0, 1), (1, 1, 0, 1), (1, 0, 1, 1), (1, 0, 0, 2), (1, 2, 0, 4)):
        store(settings, course)
        store(settings + 4, mode)
        store(settings + 0x78, lineup)
        store(CONTEXT + 0x4C, count)
        call("Race_InitDrivers")
        for i in range(count):
            base = 0x800 * i
            expect("initial life and protection", (word(base + 0x540), word(base + 0x70C)), (lives[i], 0))
            expect("driver boundary", word(base + 0x78C), 0xA5A5A5A5)
            expect("active effect", (word(base + 0x550), word(base + 0x554)), (16, 8))
            store(RIDER + base + 0x538, 7)
            store(RIDER + base + 0x660, 1)
    call("Race_UpdateLifeGauge")
    expect("half effect window", struct.unpack("<H", cpu.mem_read(0x04000042, 2))[0], 0x182A)

    # Stop at route selection, which needs a complete road for each opponent.
    opponents = []

    def route(uc, pc, size, data):
        opponents.append(uc.reg_read(UC_ARM_REG_R0))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    entry = addresses["func_ov029_021729bc"]
    hook = cpu.hook_add(UC_HOOK_CODE, route, begin=entry, end=entry)
    try:
        call("Race_InitOpponents")
    finally:
        cpu.hook_del(hook)
    expect("opponents only", opponents, [RIDER + i * 0x800 for i in (1, 2, 3)])
    expect("player preserved", (word(0x538), word(0x660)), (7, 1))
    for i in (1, 2, 3):
        expect("opponent setup", [word(i * 0x800 + offset) for offset in (0x578, 0x57C, 0x580, 0x584, 0x538, 0x660)],
               [i, 4, 10 + i, 20 + i, i % 2 or 7, 0])
    store(CONTEXT + 0x4C, 1)
    store(settings + 4, 0)

    def advance(start, end):
        for left in range(start - 1, end - 1, -1):
            cpu.reg_write(UC_ARM_REG_R6, RIDER)
            cpu.reg_write(UC_ARM_REG_R9, 0)
            cpu.mem_write(model + 0x5B, b"\xFF")
            cpu.emu_start(update, update + 0x6C, count=32)
            expect("end of timer block", cpu.reg_read(UC_ARM_REG_PC), update + 0x6C)
            expect("protection and display", (word(0x70C), cpu.mem_read(model + 0x5B, 1)[0]),
                   (left, int((left & 2) == 0)))

    def repeat_contact():
        for offset in (0xC8, 0xF8):
            cpu.mem_write(RIDER + offset, ordinary[12:24])
        return dispatch()

    # Keep one constructed two-segment shape fixed while changing its dispatch type.
    for kind, bit in ((7, 8), (8, 16)):
        for effect in (2, 3):
            setup(ordinary, effect=effect)
            store(OBJECT, kind)
            expect("protected hazard", dispatch(), unchanged)
            expect("detection before protection", (word(0x770), word(0x74C), word(0x718)), (bit, 0, 0))
        setup(ordinary)
        store(OBJECT, kind)
        for offset in (0xC8, 0xF8):
            store(RIDER + offset, word(offset) + 0x100000)
        expect("missed hazard", dispatch(), unchanged)
        expect("no hazard effect", (word(0x770), word(0x74C), word(0x718)), (0, 0, 0))

    setup(ordinary, timer=0, effect=3)
    store(OBJECT, 7)
    expect("type 7 after protection", dispatch(), (42, 0, 0x5000, 0, 0x1000))
    expect("type 7 marks", (word(0x770), word(0x74C), word(0x718)), (8, 8, 0))
    expect("type 7 local point", cpu.mem_read(RIDER + 0xC8, 12), ordinary[12:24])

    setup(ordinary, life=70, effect=1)
    store(OBJECT, 8)
    store(RIDER + 0x70C, 1)
    store(RIDER + 0x500, 8192)
    store(RIDER + 0x504, 6144)
    rotation = bytes(range(36))
    cpu.mem_write(RIDER + 0x17C, rotation)
    expect("type 8 direct damage", dispatch(), (70 - type8, 12, 4095, 150, 0xA0))
    expect("type 8 marks", (word(0x770), word(0x74C), word(0x714)), (16, 4, 0))
    expect("type 8 duration", word(0x718), duration)
    store(RIDER + 0x53C, 170)
    store(RIDER + 0x530, 16)
    call("Race_UpdateLifeGauge")
    window = struct.unpack("<H", cpu.mem_read(0x04000040, 2))[0]
    expect("type 8 life window", window, 0x0E2A if type8 == 30 else 0x112A)
    x, y, z = position(0xC8)
    expect("type 8 rider", position(0xBC), (x - 8192, y, z))
    expect("type 8 second point", position(0xD4), (x - 2048, y, z))
    snapshot = struct.pack("<3i", x, y, z) + rotation
    expect("type 8 snapshot", cpu.mem_read(RIDER + 0x71C, 48), snapshot)

    # Run only the type 8 display block. A count of one still draws this update.
    display = MODEL + 0x3000
    store(addresses["gRaceState"] + 12, CONTEXT)
    store(CONTEXT + 0x1C0, display)
    store(CONTEXT + 0x200, display + 0x100)
    cpu.mem_write(display + 0x100, b"\xA5" * 0x60)
    start = addresses["Race_UpdateDriverEffects"] + 0x8F8
    for before in range(duration, -1, -1):
        if before == 1:
            store(RIDER + 0x764, 0)
            store(RIDER + 0x770, 0)
            store(RIDER + 0x74C, 0)
            store(RIDER + 0x1C0, 0x5000)
            expect("last protected type 8 hit", repeat_contact(), (70 - type8, 12, 0x5000, 150, 0))
            expect("type 8 still detected", (word(0x770), word(0x74C)), (16, 0))
        cpu.mem_write(display, bytes(0x60))
        cpu.mem_write(display + 0x5B, b"\xFF")
        cpu.reg_write(UC_ARM_REG_R0, 1)
        cpu.reg_write(UC_ARM_REG_R2, addresses["gRaceState"])
        cpu.reg_write(UC_ARM_REG_R4, 0)
        cpu.reg_write(UC_ARM_REG_R6, RIDER)
        cpu.reg_write(UC_ARM_REG_R9, 0)
        cpu.emu_start(start, start + 0x8C, count=40)
        expect("type 8 display exit", cpu.reg_read(UC_ARM_REG_PC), start + 0x8C)
        expect("type 8 countdown", word(0x718), max(0, before - 1))
        expect("visibility", cpu.mem_read(display + 0x5B, 1)[0], int(before > 0))
        expect("display transform", cpu.mem_read(display + 0x24, 48), snapshot if before else bytes(48))
    expect("other rider display", cpu.mem_read(display + 0x100, 0x60), b"\xA5" * 0x60)
    expect("type 8 repeat", repeat_contact(), (70 - 2 * type8, 12, 4095, 150, 0xA0))
    expect("type 8 restarted", word(0x718), duration)

    setup(ordinary)
    remaining = 12 - (type0 + 2) // 3
    expect("first contact", dispatch(), (42 - type0, remaining, 0x37FF, cooldown, 0x10))
    advance(cooldown, 1)
    expect("driver blocked by object", call("Race_ApplyDriverImpact", RIDER, 5), 0)
    expect("other driver blocked by object", call("Race_HitOtherDriver", RIDER + 0x800, RIDER), 0)
    expect("last protected contact", repeat_contact(), (42 - type0, remaining, 10034, 1, 0x10))
    advance(1, 0)
    expect("first unprotected contact", repeat_contact(),
           (42 - 2 * type0, 2 * remaining - 12, 10034 * 0xB33 >> 12, cooldown, 0x10))
    expect("direct damage during protection", call("Race_ApplyDamage", RIDER, 3), 3)
    expect("direct damage restarts full timer", (word(0x540), word(0x70C)), (39 - 2 * type0, 150))

    setup(ordinary)
    expect("driver hit", call("Race_ApplyDriverImpact", RIDER, 5), 5)
    expect("driver timer", word(0x70C), 150)
    advance(150, 1)
    expect("object blocked by driver", call("Race_ApplyObjectImpact", RIDER, 5), 0)
    expect("driver timer not refreshed", word(0x70C), 1)
    advance(1, 0)
    expect("object after driver", call("Race_ApplyObjectImpact", RIDER, 5), common)
    expect("new object timer", word(0x70C), cooldown)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--common", type=int, choices=(5, 9), default=5)
    parser.add_argument("--type0", type=int, choices=(5, 9), help="override the shared damage for type 0")
    parser.add_argument("--type2", type=int, choices=(10, 7), default=10)
    parser.add_argument("--type3", choices=("stock", "edited"), default="stock",
                        help="expect inner damage, outer damage and first outer frame of 10/8/30 or 22/20/45")
    parser.add_argument("--type8", type=int, choices=(30, 15), default=30)
    parser.add_argument("--type8-duration", type=int, choices=(60, 90), default=60)
    parser.add_argument("--object-cooldown", type=int, choices=(15, 150), default=150)
    args = parser.parse_args()
    type0 = args.type0 or args.common
    for root in args.links:
        files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
        run = partial(replay, common=args.common, type0=type0, type2=args.type2,
                      type3=args.type3, type8=args.type8, duration=args.type8_duration, cooldown=args.object_cooldown)
        check_archive(root, fixture(files[race_road.ARCHIVE]), first_course=run)
        print(f"{root} OK: type 0 damage {type0}, type 1 damage {args.common}, type 2 damage {args.type2}, "
              f"type 3 {args.type3}, type 8 damage {args.type8}, type 8 timer {args.type8_duration}, "
              f"object protection {args.object_cooldown}, driver protection 150, crash and speed checks")


if __name__ == "__main__":
    main()
