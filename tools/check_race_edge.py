"""Check a paired edit to a road edge and a race object in the linked ARM code."""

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
EDGE = 19210240
WIDER = EDGE + 8192


def construct(cpu, addresses, loaded, point, row):
    """Stop at the first type 4 object's center subtraction or just before OS_Terminate."""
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


def check_course(cpu, addresses, loaded, point, row):
    """Check both edges, height, unaffected rows and the placement made by the loader."""
    for index in (3, 10, 20):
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
    construct(cpu, addresses, loaded, point, row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--rom", type=Path, help="check the combined edit from ninja pac")
    parser.add_argument("--export", type=Path, help="write the example CSV and JSON in a new directory")
    args = parser.parse_args()
    if args.export and args.export.exists():
        parser.error(f"choose a new export directory, {args.export} already exists")
    files = pac.nitrofs_files((args.links[0] / "yugioh2011_eur.nds").read_bytes())
    original = files[race_road.ARCHIVE]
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
