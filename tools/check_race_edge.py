"""Check a surface patch or a paired road and object edit in the linked ARM code."""

import argparse
import csv
import json
import struct
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import lz
import pac
import race_gimmick
import race_road
from check_display_cells import expect
from check_race import check_archive, road_at
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R5,
    UC_ARM_REG_SP,
)

ROAD = "raceroaddatatbl01_00.lzbin"
OBJECTS = "racegimmickdata1.lzbin"
ORIGINAL = (-2944496, 1310721, 18726991)
MOVED = (-862550, 1310721, 19214336)
MIRRORED = (-2944496, 1310721, 19038129)
CLEAR = (-2944496, 1310721, 19128320)
CENTER_Z = 18882560
EDGE = 19210240
WIDER = EDGE + 8192


def construct(cpu, addresses, loaded, point, row, patch_factor, slowdown):
    """Inspect the first type 4 object's center subtraction or stop before OS_Terminate."""
    context, fake_model = 0x02200000, 0x02220000
    constructor = addresses["func_ov029_02174194"]
    dest = context + 0x7428 + 9 * 0x3E0
    loader = addresses["func_ov029_021751c8"]
    models, types, stops = [], [], []

    def intercept(uc, pc, size, name):
        result = 0
        if name == "func_ov028_02150184":
            ptr = uc.reg_read(UC_ARM_REG_R1)
            models.append(bytes(uc.mem_read(ptr, 80)).split(b"\0", 1)[0].lower())
            result = fake_model
        elif name == "func_ov028_02150124":
            # The constructor writes the model transform before setting the radius.
            result = fake_model + 0x400
        elif name == "func_ov029_02174194":
            obj = uc.reg_read(UC_ARM_REG_R3)
            kind, = struct.unpack("<I", uc.mem_read(obj, 4))
            types.append(kind)
            if kind == 4:
                check("object address", obj, dest)
                check("constructor caller", uc.reg_read(UC_ARM_REG_LR), loader + 0x3D0)
                check("point address", uc.reg_read(UC_ARM_REG_R2), loaded[-1][1] + 0x184)
                return
        elif name == "stop":
            stops.append(pc)
            uc.emu_stop()
            return
        uc.reg_write(UC_ARM_REG_R0, result)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    hooks = []
    try:
        # Keep the loader's model path selection and polygon traversal. Skip graphics
        # and the six unrelated ordinary objects before slot 5.
        for name in ("func_ov028_02150184", "func_ov028_02150124", "func_ov029_02174194"):
            pc = addresses[name]
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, name, begin=pc, end=pc))
        for pc in (constructor + 0x84, constructor + 0xC8):
            hooks.append(cpu.hook_add(UC_HOOK_CODE, intercept, "stop", begin=pc, end=pc))
        cpu.mem_write(context, bytes(0x10000))
        cpu.mem_write(context, struct.pack("<I", context + 0x10000))
        cpu.reg_write(UC_ARM_REG_R0, context)
        cpu.reg_write(UC_ARM_REG_R1, 0)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
        cpu.emu_start(loader, 0x023F8000, count=4000000)
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
    expect("model request", models.count(b"/race/race_gim10.lznsbmd"), 1)
    expect("order of ordinary objects", types, [0] * 6 + [4])
    expect("position", struct.unpack("<3i", cpu.mem_read(dest + 12, 12)), point)
    if row is None:
        expect("missing road reaches termination call", stops, [constructor + 0x84])
        return
    expect("reached center subtraction", stops, [constructor + 0xC8])
    descriptor, index = struct.unpack("<II", cpu.mem_read(dest + 4, 8))
    check("road descriptor", descriptor, addresses["data_ov029_0217deec"])
    check("road row", index, row)
    check("selected record", cpu.reg_read(UC_ARM_REG_R5), loaded[0][1] + 72 * row)
    center = struct.unpack_from("<3i", loaded[0][2], 72 * row + 60)
    delta = tuple(a - b for a, b in zip(point, center))
    sp = cpu.reg_read(UC_ARM_REG_SP)
    expect("offset from center", struct.unpack("<3i", cpu.mem_read(sp + 24, 12)), delta)
    if patch_factor is not None:
        check_patch_contact(cpu, addresses, context, dest, constructor, point, patch_factor, slowdown)


def check_impacts(cpu, call, rider):
    """Check both damage paths, including the state shared with the finish check."""
    def setup(life, speed=0x5000, *, timer=0, effect=0, flags=0):
        cpu.mem_write(rider, bytes(0x800))
        cpu.mem_write(rider + 0x1C0, struct.pack("<3I", speed, 0x4444, 17))
        cpu.mem_write(rider + 0x534, struct.pack("<4I", timer, effect, 0, life))
        cpu.mem_write(rider + 0x56C, struct.pack("<I", flags))

    def word(offset):
        return struct.unpack("<I", cpu.mem_read(rider + offset, 4))[0]

    for flags in (0, 4, 0x80):
        setup(10, flags=flags)
        expect("requested damage", call("Race_ApplyDamage", rider, 3), 3)
        expect("damage", (word(0x540), word(0x70C), word(0x764)), (10 if flags else 7, 150, 32))
    for effect in (2, 3):
        setup(10, timer=1, effect=effect)
        expect("blocked", call("Race_ApplyDamage", rider, 3), 0)
        expect("blocked state", (word(0x540), word(0x70C), word(0x764)), (10, 0, 4))
    for speed, event in ((0xF000, 16), (0xF001, 32)):
        for effect in range(4):
            setup(10, speed, timer=2, effect=effect, flags=2)
            call("Race_ApplyImpact", rider)
            expect("impact life", word(0x540), 8 if effect in (1, 3) else 5)
            expect("expired effect", (word(0x534), word(0x56C), word(0x70C), word(0x764)), (0, 0, 150, event))
            after = bytes(cpu.mem_read(rider, 0x800))
            call("Race_ApplyImpact", rider)
            expect("cooldown", cpu.mem_read(rider, 0x800) == after, True)
    for name in ("Race_ApplyImpact", "Race_ApplyDamage"):
        setup(4)
        call(name, rider, 5)
        expect("crash", (word(0x540), word(0x1C0), word(0x1C8), word(0x56C)), (0, 0, 0, 4))
        expect("report", (word(0x760), word(0x764)), (1, 64))


def check_factors(cpu, call, rider, context, factor):
    # The update shares the same multiplier with bit 4. A separate caller
    # can pass it for a different driver, without testing the 0x2000 threshold.
    for flags, slot, scale, cooldown, guarded, speed in (
        (1, 0, 3686, 0, 0, 0x1000),
        (1, 0, 3686, 0, 0, 0x1001),
        (1, 0, 3686, 1, 1, 0x5000),
        (1, 0, 3686, 0, 1, 0x5000),
        (1, 0, 3686, 1, 0, 0x5000),
        (1, 1, 3686, 0, 0, 0x5000),
        (0, 0, 3686, 0, 0, 0x5000),
        (1, 0, 0xD9A, 0, 0, 0x5000),
    ):
        cpu.mem_write(context + 0x178, struct.pack("<2I", rider + slot * 0x800, rider + (1 - slot) * 0x800))
        cpu.mem_write(rider + 0x1C0, struct.pack("<I", speed))
        cpu.mem_write(rider + 0x70C, struct.pack("<I", cooldown))
        cpu.mem_write(rider + 0x74C, struct.pack("<I", flags))
        call("Race_ScaleSpeed", rider, scale, guarded)
        if flags == 1 and not slot and not guarded and scale == 3686:
            scale = factor
        expected = speed if speed <= 0x1000 or guarded and cooldown else (speed * scale + 2048) >> 12
        expect("speed guard", struct.unpack("<I", cpu.mem_read(rider + 0x1C0, 4))[0], expected)
    cpu.mem_write(context + 0x17C, bytes(4))


def check_surface_contacts(cpu, call, rider, context, dest, factor, slowdown):
    """Dispatch one object on a copy of the patch road, without other obstacles or drag."""
    road = 0x02250000
    obj = context + 0x7428
    patch = bytes(cpu.mem_read(dest, 0x3E0))
    descriptor, row = struct.unpack_from("<II", patch, 4)

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def read(offset):
        return struct.unpack("<I", cpu.mem_read(rider + offset, 4))[0]

    def dispatch(kind, *, flags=0, effect=0, timer=1, speed=0x5000, delay=0, miss=False):
        cpu.mem_write(obj, patch if kind == 4 else bytes(0x3E0))
        cpu.mem_write(obj, struct.pack("<3I", kind, road, row))
        store(obj + 0x3D0, 0x02220000)
        store(road + 0x60, flags)
        cpu.mem_write(rider, bytes(0x800))
        cpu.mem_write(rider, struct.pack("<II", row, road))
        store(rider + 0x1C0, speed)
        store(rider + 0x534, timer)
        store(rider + 0x538, effect)
        store(rider + 0x754, delay)
        if kind == 4:
            for offset in (0xC8, 0xF8):
                cpu.mem_write(rider + offset, patch[12:24])
        else:
            # Types 5 and 6 use the first corner. Move beyond its plane for a miss.
            store(obj + 0x18, 4096)
            store(rider + 0xBC, 4096 if miss else 0)
        call("Race_DispatchObjectContacts", context, 0)
        return tuple(read(i) for i in (0x770, 0x74C, 0x764, 0x768))

    cpu.mem_write(road, bytes(cpu.mem_read(descriptor, 0x6C)))
    store(road + 0x5C, 0x02260000)  # Zero distances on the prepared row.
    store(context + 0x7424, 1)
    for flags in (0, 2):
        penalty = int(slowdown or flags == 2)
        expect("road and patch", dispatch(4, flags=flags), (1, penalty, 256, 256))
        call("func_ov029_0217049c", rider)
        expect("one surface penalty", read(0x1C0), 5 * factor if penalty else 0x5000)
        for effect in (2, 3):
            expect("protected patch", dispatch(4, flags=flags, effect=effect), (1, 0, 0, 0))
            expect("expired effect", dispatch(4, flags=flags, effect=effect, timer=0), (1, penalty, 256, 256))

    for kind, bit in ((5, 2), (6, 4)):
        expect("outside contact", dispatch(kind, miss=True), (0, 0, 0, 0))
        expect("miss speed and timer", (read(0x1C0), read(0x754)), (0x5000, 0))
        for effect in (2, 3):
            expect("protected contact", dispatch(kind, effect=effect), (bit, 0, 0, 0))
            expect("protected speed and timer", (read(0x1C0), read(0x754)), (0x5000, 0))

    expect("type 5", dispatch(5, effect=1), (2, 2, 256, 256))
    expect("type 5 before update", read(0x1C0), 0x5000)
    call("func_ov029_0217049c", rider)
    expect("type 5 after update", read(0x1C0), 0x4402)
    for speed, delay, result, remaining in (
        (0x5000, 0, 0x4402, 300), (0x5000, 1, 0x5000, 1), (0x1000, 0, 0x1000, 300),
    ):
        expect("type 6", dispatch(6, speed=speed, delay=delay), (4, 0, 0, 0))
        expect("type 6 immediate slowdown", (read(0x1C0), read(0x754)), (result, remaining))

    for miss, steering in ((True, 4096), (False, 2048)):
        dispatch(6, miss=miss)
        store(rider + 0x208, 4096)
        store(rider + 0x210, 8192)
        cpu.mem_write(rider + 0x51C, struct.pack("<H", 0x20))
        call("func_ov029_0217049c", rider)
        expect("type 6 steering step", read(0x1C8), steering)


def check_patch_contact(cpu, addresses, context, dest, constructor, point, patch_factor, slowdown):
    """Continue through positioning and radius selection, then probe a stationary rider."""
    resume = addresses["func_ov029_021751c8"] + 0x3D0
    # The loader already passed this return address for earlier objects.
    hook = cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=resume, end=resume)
    try:
        cpu.emu_start(constructor + 0xC8, resume, count=200000)
    finally:
        cpu.hook_del(hook)
    check("constructor returned", cpu.reg_read(UC_ARM_REG_PC), resume)
    check("shape count", struct.unpack("<I", cpu.mem_read(dest + 0x78, 4))[0], 2)
    x, y, z = struct.unpack("<3i", cpu.mem_read(dest + 12, 12))
    # Reprojection onto the road also adjusts X by a few fixed-point units.
    expected_x = -2944488 if point == CLEAR else -2944481
    expect("adjusted patch center", (x, y, z), (expected_x, 1310722, point[2]))
    radius, = struct.unpack("<I", cpu.mem_read(dest + 0x48, 4))
    check("type 4 radius", radius, 188416)

    def call(name, first, arg=0, second=0):
        cpu.reg_write(UC_ARM_REG_R0, first)
        cpu.reg_write(UC_ARM_REG_R1, arg)
        cpu.reg_write(UC_ARM_REG_R2, second)
        cpu.reg_write(UC_ARM_REG_SP, 0x023F0000)
        cpu.reg_write(UC_ARM_REG_LR, 0x023F8001)
        cpu.emu_start(addresses[name], 0x023F8000, count=10000)
        check(name + " returned", cpu.reg_read(UC_ARM_REG_PC), 0x023F8000)
        return cpu.reg_read(UC_ARM_REG_R0)

    side = call("func_ov029_02173460", context, 9)
    check("distance to A >= distance to B", side, int(point == ORIGINAL))
    rider = 0x02230000
    cpu.mem_write(addresses["gRaceState"] + 12, struct.pack("<I", context))
    if point == ORIGINAL:
        check_impacts(cpu, call, rider)
        check_factors(cpu, call, rider, context, patch_factor)
    cpu.mem_write(context + 0x178, struct.pack("<I", rider))
    # Probe the boundary toward the opposite lane to stay on the road.
    direction = 1 if point == ORIGINAL else -1
    for depth, hit in (
        (ORIGINAL[2], point == ORIGINAL),
        (MIRRORED[2], point != ORIGINAL),
        (CLEAR[2], point != ORIGINAL),
        (CENTER_Z, point != CLEAR),
        (z + direction * (radius - 1), True),
        (z + direction * radius, False),
    ):
        cpu.mem_write(rider, bytes(0x800))
        position = struct.pack("<3i", x, y, depth)
        cpu.mem_write(rider + 0xC8, position)
        cpu.mem_write(rider + 0xF8, position)
        call("Race_CheckType4Contact", context, dest)
        flags = tuple(struct.unpack("<I", cpu.mem_read(rider + offset, 4))[0]
                      for offset in (0x770, 0x74C, 0x764, 0x768))
        expect(f"contact at Z={depth}", flags, (1, int(slowdown), 256, 256) if hit else (0, 0, 0, 0))
        if depth == CENTER_Z:
            check_center_speed(cpu, call, rider, dest, position, hit and slowdown, patch_factor)
    if point == ORIGINAL:
        check_surface_contacts(cpu, call, rider, context, dest, patch_factor, slowdown)


def check_center_speed(cpu, call, rider, dest, position, hit, factor):
    """Feed contact flags into one speed and movement step without input or drag."""
    x, y, depth = struct.unpack("<3i", position)
    state = bytes(cpu.mem_read(rider, 0x800))
    for speed in (0x1FFF, 0x2000, 0x2001, 0x5000):
        cpu.mem_write(rider, state)
        cpu.mem_write(rider + 4, bytes(cpu.mem_read(dest + 4, 4)))
        cpu.mem_write(rider + 0x1C0, struct.pack("<I", speed))
        cpu.mem_write(rider + 0xBC, position)
        for offset in (0x104, 0x164):
            cpu.mem_write(rider + offset, struct.pack("<i", -4096))
        call("func_ov029_0217049c", rider)
        expected = (speed * factor + 0x800) >> 12 if hit and speed > 0x2000 else speed
        pair = struct.unpack("<2I", cpu.mem_read(rider + 0x1C0, 8))
        expect("new and previous speed", pair, (expected, speed))
        call("func_ov029_0216def8", rider)
        moved = struct.unpack("<3i", cpu.mem_read(rider + 0xC8, 12))
        expect("straight movement", moved, (x - expected, y, depth))

    for contacts, scales in ((16, [3686]), (17, [3686, 3686]), (3, [3686, 0xD9A])):
        cpu.mem_write(rider, state)
        cpu.mem_write(rider + 4, bytes(cpu.mem_read(dest + 4, 4)))
        cpu.mem_write(rider + 0x74C, struct.pack("<I", contacts))
        expected = 0x5000
        cpu.mem_write(rider + 0x1C0, struct.pack("<I", expected))
        call("func_ov029_0217049c", rider)
        for scale in scales:
            expected = (expected * scale + 2048) >> 12
        expect("other contacts", struct.unpack("<I", cpu.mem_read(rider + 0x1C0, 4))[0], expected)


def move_patch(archive, target, export=None):
    """Change only Z of the first slot 5 point on the original straight."""
    members = pac.parse_pac(archive)
    original = dict(members)
    road = lz.decompress(original[ROAD])
    for index in (35, 36):
        a, b, center = struct.unpack_from("<i8xi8xi", road, 72 * index + 0x2C)
        expect("straight edges and center", (a, b, center), (EDGE, 18554880, CENTER_Z))
        offset = center - ORIGINAL[2] if target == MIRRORED else 245760
        expect("offset from center", target[2] - center, offset)
    with TemporaryDirectory() as temp:
        template = Path(temp) / OBJECTS
        template.write_bytes(original[OBJECTS])
        path = template.with_suffix(".lzbin.json")
        race_gimmick.export(template, path)
        doc = json.loads(path.read_text(encoding="utf-8"))
        point = doc["slots"]["5"][0]
        expect("original patch", tuple(point), ORIGINAL)
        point[2] = target[2]
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")
        output = Path(temp) / "out" / OBJECTS
        race_gimmick.rebuild(template, path, output)
        changed = output.read_bytes()
        expected = bytearray(lz.decompress(original[OBJECTS]))
        struct.pack_into("<i", expected, 0x18C, target[2])
        expect("only the patch Z coordinate", lz.decompress(changed) == expected, True)
        if export:
            export.mkdir(parents=True, exist_ok=False)
            with (export / path.name).open("xb") as stream:
                stream.write(path.read_bytes())
        return pac.pack_pac([(name, changed if name == OBJECTS else data) for name, data in members])


def check_patch(files, actual, target, export=None):
    expected = move_patch(files[race_road.ARCHIVE], target, export)
    if actual is not None:
        expect("only the selected patch in NitroFS", actual == {**files, race_road.ARCHIVE: expected}, True)
    return expected


def make_edits(archive, export=None):
    """Produce the two example inputs through the regular CSV and JSON editors."""
    members = pac.parse_pac(archive)
    original = dict(members)
    with TemporaryDirectory() as temp:
        root = Path(temp)
        road, objects = root / ROAD, root / OBJECTS
        road.write_bytes(original[ROAD])
        objects.write_bytes(original[OBJECTS])
        csv_path = root / "roads" / (ROAD + ".csv")
        json_path = root / "gimmicks" / (OBJECTS + ".json")
        race_road.export(road, csv_path)
        race_gimmick.export(objects, json_path)
        saved = csv_path.read_bytes(), json_path.read_bytes()
        with csv_path.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        column = rows[0].index("edge_a_z")
        for index in (10, 11):
            expect("original edge", rows[index + 1][column], str(EDGE))
            rows[index + 1][column] = str(WIDER)
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows(rows)
        doc = json.loads(json_path.read_text(encoding="utf-8"))
        expect("slot 5 first point", tuple(doc["slots"]["5"][0]), ORIGINAL)
        doc["slots"]["5"][0] = MOVED
        json_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")

        def rebuild():
            race_road.rebuild(road, csv_path, root / "out" / ROAD)
            race_gimmick.rebuild(objects, json_path, root / "out" / OBJECTS)
            return {key: (root / "out" / key).read_bytes() for key in (ROAD, OBJECTS)}

        def pack(changes):
            return pac.pack_pac([(name, changes.get(name, data)) for name, data in members])

        changed = rebuild()
        expected = bytearray(lz.decompress(original[ROAD]))
        for index in (10, 11):
            struct.pack_into("<i", expected, 72 * index + 0x2C, WIDER)
        expect("only two edge values", lz.decompress(changed[ROAD]) == expected, True)
        expected = bytearray(lz.decompress(original[OBJECTS]))
        struct.pack_into("<3i", expected, 0x184, *MOVED)
        expect("only one point", lz.decompress(changed[OBJECTS]) == expected, True)
        if export:
            export.mkdir(parents=True, exist_ok=False)
            for path in (csv_path, json_path):
                output = export / path.relative_to(root)
                output.parent.mkdir()
                with output.open("xb") as stream:
                    stream.write(path.read_bytes())
        csv_path.write_bytes(saved[0])
        json_path.write_bytes(saved[1])
        expect("restored archive", pack(rebuild()) == archive, True)
        return pack({OBJECTS: changed[OBJECTS]}), pack(changed)


def check_course(cpu, addresses, loaded, point, row, patch_factor=None, slowdown=True):
    """Check both edges, height, unaffected rows and the placement made by the loader."""
    for index in (3, 10, 20, 35):
        centers = [struct.unpack_from("<3i", loaded[0][2], 72 * i + 60) for i in (index, index + 1)]
        x, y, z = (sum(pair) // 2 for pair in zip(*centers))
        edge = WIDER if index == 10 and row == 10 else EDGE
        for height, depth, hit in (
            (y, z, True), (y + 0x20000, z, False), (y - 0x20000, z, False),
            (y, edge, True), (y, edge + 1, False), (y, EDGE + 1, edge == WIDER),
            (y, 18554880, True), (y, 18554879, False),
        ):
            actual = road_at(cpu, addresses, loaded, (x, height, depth))
            expect(f"row {index} at {height}, {depth}", actual, (0, index) if hit else None)
    expect("slot 5 lookup", road_at(cpu, addresses, loaded, point), (0, row) if row is not None else None)
    construct(cpu, addresses, loaded, point, row, patch_factor, slowdown)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="check the selected edit from ninja pac")
    parser.add_argument("--export", type=Path, help="write the example inputs in a new directory")
    patches = parser.add_mutually_exclusive_group()
    patches.add_argument("--mirror", action="store_true", help="reflect the patch across row 35")
    patches.add_argument("--clear-center", action="store_true", help="move the patch beyond center-line contact")
    parser.add_argument("--no-type4-slowdown", action="store_true", help="expect detection without the type 4 penalty")
    parser.add_argument("--patch-factor", type=int, choices=(3686, 4096), help="expected Q12 factor for driver 0")
    args = parser.parse_args()
    if args.no_type4_slowdown and not (args.mirror or args.clear_center):
        parser.error("--no-type4-slowdown needs --mirror or --clear-center")
    if args.patch_factor is not None and not (args.mirror or args.clear_center):
        parser.error("--patch-factor needs --mirror or --clear-center")
    if args.export and args.export.exists():
        parser.error(f"choose a new export directory, {args.export} already exists")
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    original = files[race_road.ARCHIVE]
    if args.mirror or args.clear_center:
        factor = args.patch_factor or 3686
        target = CLEAR if args.clear_center else MIRRORED
        actual = pac.nitrofs_files(args.rom.read_bytes()) if args.rom else None
        edited = check_patch(files, actual, target, args.export)
        for root in args.links:
            for archive, point in ((original, ORIGINAL), (edited, target)):
                verify = partial(check_course, point=point, row=35, patch_factor=factor,
                                 slowdown=not args.no_type4_slowdown)
                links = check_archive(root, archive, verify_points=True, first_course=verify)
                check("successor count", links, 42)
            contact = 0x5000 if args.no_type4_slowdown else 5 * factor
            speed = 0x5000 if args.clear_center else contact
            print(f"{root} OK: slot 5 row 35, original road, contact radius 188416, 42 links, "
                  f"center speed {contact:#x} -> {speed:#x} from 0x5000")
        return
    moved, combined = make_edits(original, args.export)
    if args.rom:
        actual = pac.nitrofs_files(args.rom.read_bytes())
        expect("only the combined edit in NitroFS", actual == {**files, race_road.ARCHIVE: combined}, True)
        combined = actual[race_road.ARCHIVE]
    for root in args.links:
        for archive, point, row in ((original, ORIGINAL, 35), (moved, MOVED, None), (combined, MOVED, 10)):
            verify = partial(check_course, point=point, row=row)
            links = check_archive(root, archive, verify_points=row is not None, first_course=verify)
            check("successor count", links, 42)
        print(f"{root} OK: slot 5 row 35, off-road rejection, row 10 after widening, 42 links")


if __name__ == "__main__":
    main()
