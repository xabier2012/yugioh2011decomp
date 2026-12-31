"""Check the course 5 object pattern from the story command through a pickup."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import STACK, Machine, expect
from check_rpg_paths import StoryReplay
from check_shift import overlays
from check_story_race_limit import ROM, prepare, records
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_SP

LAN03 = ("lan03.lzws", 0x47BB)
RETURN_PATH = b"data/black01.ws"
TABLES = ("data_ov029_0217821c", "data_ov029_021783d4", "data_ov029_021785b8")


def compare(base, link, pattern):
    files = pac.nitrofs_files((base / ROM).read_bytes())
    original = StoryReplay(base, files)
    edited = original
    if base != link:
        expect("unchanged NitroFS", pac.nitrofs_files((link / ROM).read_bytes()) == files, True)
        edited = StoryReplay(link, files)
    cases = records(files)
    expect("lan03 request", cases[LAN03], ((4, 0, 0, 60), RETURN_PATH))
    cases.update({
        "other course": ((3, 0, 0, 60), RETURN_PATH),
        "other mode": ((4, 3, 0, 60), RETURN_PATH),
        "other lineup": ((4, 0, 1, 60), RETURN_PATH),
        "shorter": ((4, 0, 0, 59), RETURN_PATH),
        "longer": ((4, 0, 0, 61), RETURN_PATH),
        "other return": ((4, 0, 0, 60), b"data/crs01.ws"),
        "no return": ((4, 0, 0, 60), b""),
    })
    for label, (words, name) in cases.items():
        expected = prepare(original, words, name)
        expect(f"{label} original pattern", struct.unpack_from("<I", expected, 0x2B0)[0], 0)
        actual = expected[:] if edited is original else prepare(edited, words, name)
        if label == LAN03:
            struct.pack_into("<I", expected, 0x2B0, pattern)
            settings = bytes(actual)
        expect(f"{label} complete settings", actual == expected, True)
    return settings


def check_objects(link, settings, pattern):
    game = Machine(link, duel=False, hooks=[])
    cpu, addr = game.cpu, game.addr
    modules = overlays((link / ROM).read_bytes())
    for module in ("ov028", "ov029"):
        cpu.mem_write(modules[module][1], (link / f"build/arm9_{module}.bin").read_bytes())

    def store(address, value):
        cpu.mem_write(address, struct.pack("<I", value))

    def word(address):
        return int.from_bytes(cpu.mem_read(address, 4), "little")

    context, driver = 0x02200000, 0x02215000
    options = addr["data_ov029_02180180"]
    slot = addr["data_ov029_0217dee4"]
    first = addr[TABLES[pattern]]
    store(addr["gRaceState"] + 12, context)
    store(addr["data_ov029_0217ded4"], 5)
    cpu.mem_write(options, settings)
    for count, seed, choices in (
        (4, 66, (2, 3, 4)), (5, 66, (2, 3, 4)),
        (4, 1, (2, 2, 3)), (5, 1, (2, 3, 3)),
    ):
        cpu.mem_write(context, bytes(0x20000))
        store(context, options)
        store(context + 0x178, driver)
        store(context + 0x4C, 1)
        store(context + 0xEBC8, driver + 0x2000)
        store(slot, 0)
        # Stop just after table selection, before setup needs loaded road geometry.
        setup = addr["func_ov029_02166278"]
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.emu_start(setup, setup + 0xD4, count=500)
        expect("setup stop", cpu.reg_read(UC_ARM_REG_PC), setup + 0xD4)
        expect("timing table", word(slot), first)

        # Phase zero avoids unrelated random calls. The two counters select
        # the second group of weight rows once their sum reaches five.
        store(context + 4, count)
        store(context + 0xEBE0, 0xFF)
        game.call("srand", seed)
        game.call("func_ov029_0216f318", context, driver, thumb=False)
        index = choices[pattern]
        expect("object index", word(context + 0xEBE0), index)
        expect("timing row", word(slot), first + (0x2C if pattern else 0))
        expect("elapsed ticks", word(context + 0xE8B0), int(pattern == 0))

        # Skip the animation and put the active object at the rider's position.
        store(context + 0xEBDC, 3)
        store(context + 0xEBF8 + 8 * index, driver + 0x3000)
        game.call("func_ov029_0216f318", context, driver, thumb=False)
        expect("collected state", word(context + 0xEBDC), 100)
        expect("collection flag", word(driver + 0x764), 0x02000000)
        value = (10, 50, 100)[index - 2]
        expect("value and count", (word(context + 12), word(context + 16)), (value, 1))
        print(f"seed {seed}, counter sum {count}: object {index}, value {value}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("--edited", type=Path)
    parser.add_argument("--pattern", type=int, choices=range(3), default=0)
    args = parser.parse_args()
    if args.pattern and not args.edited:
        parser.error("supply --edited with a nonzero pattern")
    link = args.edited or args.base
    settings = compare(args.base, link, args.pattern)
    check_objects(link, settings, args.pattern)
    print(f"{link} OK: pattern {args.pattern}, seven story requests, seven controls and four pickups")


if __name__ == "__main__":
    main()
