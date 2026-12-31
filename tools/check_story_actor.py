"""Check actor placement and facing through the linked story dispatcher."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_rpg_paths import SCRIPT_DATA, Replay
from check_story_save import StorySave

BIK01 = b"data/bik01.ws\0"
MODELS = 0x02381000
STRIDE = 0x3F4


def check(link, turned):
    with ExitStack() as hooks:
        game = StorySave(Replay(link), hooks)
        cpu = game.cpu
        base = game.addr["data_ov031_021bd348"]
        game.store(game.addr["gStoryVmBase"] + 0x24, SCRIPT_DATA)

        def call(name, *args):
            return game.call(name, *args, thumb=False)

        def command(opcode, slot, x=0, y=0, z=0):
            cpu.mem_write(SCRIPT_DATA + 4, struct.pack("<4I", slot, x & 0xFFFFFFFF, y, z))
            game.store(SCRIPT_DATA + 0x104, 0xDEADBEEF)
            call("func_ov031_02165678", opcode, SCRIPT_DATA + 4)
            return game.word(SCRIPT_DATA + 0x104)

        def place_and_turn(slot, primary, secondary, path, request, angle):
            # Leave a third model at +0xBC to detect writes beyond this command's pair.
            actors = bytearray(20 * STRIDE)
            offset = slot * STRIDE
            models = bytearray([0xA5]) * 0x180
            struct.pack_into("<I", actors, offset + 0x98, MODELS if primary else 0)
            struct.pack_into("<II", actors, offset + 0xB8, MODELS + 0x80 if secondary else 0, MODELS + 0x100)
            cpu.mem_write(base, bytes(actors))
            cpu.mem_write(MODELS, bytes(models))
            cpu.mem_write(game.story + 4, path.ljust(32, b"\xA5"))

            # Position from bik01 at 0x45B5. Also test a nonzero Y on the other slot.
            pos = (-0x14000, 0 if slot == 3 else 0x1000, 0x28000)
            vector = struct.pack("<3i", *pos)
            command(0x308, slot, *pos)
            for field in (0, 0x100):
                actors[offset + field:offset + field + 12] = vector
            for axis, value in enumerate(pos):
                expect("position component", command(0x309 + axis, slot), value & 0xFFFFFFFF)
            dest = MODELS + 0x200
            expect("position pointer", call("StoryActor_GetPosition", slot, dest), base + offset)
            expect("position copy", cpu.mem_read(dest, 12), vector)
            expect("placed actor", cpu.mem_read(base, len(actors)) == actors, True)
            cpu.mem_write(base + offset + 0x100, bytes(12))
            call("StoryActor_ResetDestination", slot)

            command(0x30C, slot, 0, request)
            for field in (0xC, 0x7C):
                struct.pack_into("<H", actors, offset + field, angle)
            expect("actor records", cpu.mem_read(base, len(actors)) == actors, True)
            if primary:
                expect("quarter turn sample", angle & 0x3FF0, 0)
                sine, cosine = ((0, 4096), (4096, 0), (0, -4096), (-4096, 0))[angle >> 14]
                for model in ((0, 0x80) if secondary else (0,)):
                    models[model + 0x24:model + 0x30] = vector
                    struct.pack_into("<9i", models, model + 0x30, cosine, 0, -sine, 0, 4096, 0, sine, 0, cosine)
            expect("model transforms", cpu.mem_read(MODELS, len(models)) == models, True)

            # The angle getter and save helper must read +0xC even if the copy differs.
            cpu.mem_write(base + offset + 0x7C, b"\x12\x34")
            expect("angle", call("StoryActor_GetAngle", slot), angle)
            expect("degrees", command(0x30D, slot), angle * 360 // 65536)
            call("Story_SaveActorPositions", 1)
            expect("saved angle", cpu.mem_read(game.story + 0x480 + 2 * slot, 2), struct.pack("<H", angle))
            expect("saved position", cpu.mem_read(game.story + 0x390 + 12 * slot, 12), vector)

        expected = 0x8000 if turned else 0x4000
        for primary, secondary in ((True, True), (True, False), (False, True), (False, False)):
            place_and_turn(3, primary, secondary, BIK01, 0x4000, expected)
        place_and_turn(3, True, True, BIK01, 0xABCD4000, expected)
        place_and_turn(3, True, True, b"data/bik02.ws\0", 0x4000, 0x4000)
        place_and_turn(4, True, True, BIK01, 0x4000, 0x4000)
        for angle in (0, 0x3FFF, 0x4001, 0xC00F, 0xFFFF):
            place_and_turn(3, angle not in (0x3FFF, 0xFFFF), True, BIK01, angle, angle)
        # Direct updates during initialization and movement bypass the script override.
        call("StoryActor_SetAngle", 3, 0x4000)
        expect("direct facing", call("StoryActor_GetAngle", 3), 0x4000)
        print(f"{link} OK: 12 actor cases, bik01 angle {expected:#06x}, direct update unchanged")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--turn-actor-3", action="store_true", help="expect the bik01 half turn")
    args = parser.parse_args()
    for link in args.links:
        check(link, args.turn_actor_3)


if __name__ == "__main__":
    main()
