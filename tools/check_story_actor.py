"""Check actor placement and facing through the linked story dispatcher."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import pac
from check_display_cells import expect
from check_rpg_paths import SCRIPT_DATA, Replay, StoryReplay
from check_story_save import StorySave

BIK01 = b"data/bik01.ws\0"
MODELS = 0x02381000
STRIDE = 0x3F4
ENTRANCE = (-0x14000, 0, 0x28000)
MOVED = (-0xC000, 0, 0x28000)


class Placement(StoryReplay):
    """Run the actual script up to and through one placement, without a model."""

    def interaction(self, actors, rows):
        """Check the selector, then follow a queued interaction to the menu."""
        b, cpu = self.branches, self.cpu
        target = actors + 3 * STRIDE
        marker = MODELS + 0x300
        unit = 4096

        def store(site, value):
            cpu.mem_write(site, struct.pack("<I", value & 0xFFFFFFFF))

        def select(activate):
            self.call("func_ov031_0216ef40", 0, activate)
            return cpu.mem_read(marker + 0x5B, 1)[0]

        def queued(slot):
            expect("interaction request", (self.word(actors + 0x134), self.word(actors + 0x138)),
                   (200 + slot, 1) if slot else (0, 0))

        def place(slot, point, radius):
            actor = actors + slot * STRIDE
            model = MODELS + slot * 0x80
            store(actor + 0x98, model)
            cpu.mem_write(actor + 0x36, b"\x01\0")
            self.call("StoryActor_SetInteractionRange", slot, radius)
            vector = struct.pack("<3i", *point)
            cpu.mem_write(actor, vector)
            cpu.mem_write(model + 0x24, vector)

        store(self.state + 0x18, marker)
        store(self.state + 0x76C, -1)
        cpu.mem_write(MODELS, bytes(0x400))
        place(0, (0, 0, 41 * unit), 15 * unit)
        cpu.mem_write(actors + 12, b"\0\x80")
        point = MOVED if self.moved else ENTRANCE
        radius = (21 if self.extended else 15) * unit
        expect("entrance range", self.word(target + 0x68), radius)
        place(3, point, radius)
        reachable = self.moved or self.extended
        expect("entrance marker", select(0), int(reachable))
        queued(0)
        expect("entrance activation", select(1), int(reachable))
        queued(3 if reachable else 0)

        # The range comparison is strict and includes height. The separate
        # horizontal check at 0x0216F228 ignores it.
        for distance in (radius - 1, radius, radius + 1):
            place(3, (0, distance, 41 * unit), radius)
            expect("vertical cutoff", select(0), int(distance < radius))
            expect("horizontal cutoff", self.call("func_ov031_0216f228", 0, 3), 1)
        place(3, ENTRANCE, 20 * unit)
        expect("twenty units", select(0), 0)
        self.call("StoryActor_SetInteractionRange", 3, 21 * unit)
        expect("twenty-one units", select(0), 1)
        store(target + 0x378, 1)
        expect("waiting actor", select(0), 0)
        store(target + 0x378, 0)
        cpu.mem_write(target + 0x36, bytes(2))
        expect("disabled actor", select(0), 0)
        cpu.mem_write(target + 0x36, b"\x01\0")
        store(target + 0x98, 0)
        expect("missing model", select(0), 0)

        # A second actor straight ahead wins over a closer actor to the side.
        place(3, MOVED, 15 * unit)
        place(4, (0, 0, 27 * unit), 15 * unit)
        cpu.mem_write(actors + 12, b"\0\x80")
        select(1)
        queued(4)
        store(actors + 4 * STRIDE + 0x98, 0)
        place(3, point, radius)
        store(actors + 0x134, 0)
        store(actors + 0x138, 0)
        select(1)
        queued(3 if reachable else 0)
        if not reachable:
            expect("no script request", self.call("func_ov031_02169744"), 0)
            return

        expect("interaction entry", [row.target for row in rows if row.slot == 12], [0x49F7])
        b.ips, b.results = [], []
        self.until(self.addr["func_ov031_02169744"], b.dispatch)
        b.pending(0x3F15, 0x886, 0, 301, 358, 359, 391, 0xFFFFFFFF, 0xFFFFFFFF, 32)
        expect("consumed interaction", self.word(actors + 0x138), 0)
        print("bik01 slot 3 reached the choice menu")

    def check_entries(self, stem, script, rows):
        b = self.branches
        b.bind(script)
        actors = self.addr["data_ov031_021bd348"]
        self.cpu.mem_write(actors, bytes(38 * STRIDE))
        self.call("StoryActor_SetInteractionRange", 3, 15 * 4096)
        self.call("srand", 42, thumb=True)
        with self.maps.isolated(), b.case(stem, {}):
            if stem == "bik01":
                slot = 3
                b.expect(0x45B5, 0x308, slot, 0xFFFEC000, 0, 0x28000, start=0x459C)
                expected = MOVED if self.moved else ENTRANCE
            else:
                slot = 5
                b.expect(0x3E40, 0x340, slot, 0xFFF8C000, 0, 0xFFFE0000, 0xFFFA9000, 0, 0xE000, start=0x3E0F)
                expected = (-88 * 4096, 0, 11 * 4096)
            b.finish()
            for field in (0, 0x100):
                actual = self.cpu.mem_read(actors + slot * STRIDE + field, 12)
                expect(f"{stem} position and destination", struct.unpack("<3i", actual), expected)
            if stem == "bik01":
                # Let the VM clear command 0x308 before starting another script entry.
                self.until(b.returned, b.returned + 12)
                expect("cleared command", self.word(b.data), 0)
                self.interaction(actors, rows)
        if stem == "bik01":
            for other, site in ((4, 0x46A8), (5, 0x476E)):
                with self.maps.isolated(), b.case(f"bik01 range {other}", {}):
                    b.expect(site, 0x326, other, 20 * 4096, start=site - 9)
                    b.finish()
                    expect("other actor range", self.word(actors + other * STRIDE + 0x68), 20 * 4096)
        print(f"{stem} slot {slot}: {expected}")


def check(link, turned, moved, extended):
    with ExitStack() as hooks:
        game = StorySave(Replay(link), hooks)
        cpu = game.cpu
        base = game.addr["data_ov031_021bd348"]
        game.store(game.addr["gStoryVmBase"] + 0x24, SCRIPT_DATA)

        def call(name, *args):
            return game.call(name, *args, thumb=False)

        def command(opcode, slot, *args):
            data = struct.pack(f"<{1 + len(args)}I", slot, *(arg & 0xFFFFFFFF for arg in args))
            cpu.mem_write(SCRIPT_DATA + 4, data)
            game.store(SCRIPT_DATA + 0x104, 0xDEADBEEF)
            call("func_ov031_02165678", opcode, SCRIPT_DATA + 4)
            expect("command arguments", cpu.mem_read(SCRIPT_DATA + 4, len(data)), data)
            return game.word(SCRIPT_DATA + 0x104)

        def place_and_turn(slot, primary, secondary, path, request, angle, position=ENTRANCE):
            # Leave a third model at +0xBC to detect writes beyond this command's pair.
            actors = bytearray(20 * STRIDE)
            offset = slot * STRIDE
            models = bytearray([0xA5]) * 0x180
            struct.pack_into("<I", actors, offset + 0x98, MODELS if primary else 0)
            struct.pack_into("<II", actors, offset + 0xB8, MODELS + 0x80 if secondary else 0, MODELS + 0x100)
            cpu.mem_write(base, bytes(actors))
            cpu.mem_write(MODELS, bytes(models))
            cpu.mem_write(game.story + 4, path.ljust(32, b"\xA5"))

            # The position command updates the actor, not the saved copy.
            saved = game.story + 0x390
            before = bytes(cpu.mem_read(saved, 20 * 12))
            expect("placement result", command(0x308, slot, *position), 0xDEADBEEF)
            expect("positions before save", cpu.mem_read(saved, len(before)), before)
            target = slot == 3 and path == BIK01 and position == ENTRANCE
            if target and extended:
                struct.pack_into("<I", actors, offset + 0x68, 21 * 4096)
            pos = MOVED if target and moved else position
            vector = struct.pack("<3i", *pos)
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
        place_and_turn(3, True, True, b"data/bik01.ws.bak\0", 0x4000, 0x4000)
        for axis in range(3):
            adjacent = list(ENTRANCE)
            adjacent[axis] += 1
            place_and_turn(3, True, True, BIK01, 0x4000, expected, tuple(adjacent))
        for angle in (0, 0x3FFF, 0x4001, 0xC00F, 0xFFFF):
            place_and_turn(3, angle not in (0x3FFF, 0xFFFF), True, BIK01, angle, angle)
        # Direct updates during initialization and movement bypass the script override.
        call("StoryActor_SetAngle", 3, 0x4000)
        expect("direct facing", call("StoryActor_GetAngle", 3), 0x4000)
        call("StoryActor_SetPosition", 3, *ENTRANCE)
        expect("direct position", cpu.mem_read(base + 3 * STRIDE, 12), struct.pack("<3i", *ENTRANCE))

        # Commands 0x326..0x328 take the slot from the low byte.
        marker = MODELS + 0x300
        game.store(game.addr["data_ov031_021bcb24"] + 0x18, marker)
        cpu.mem_write(base, bytes(20 * STRIDE))
        target = base + 3 * STRIDE
        game.store(target + 0x98, MODELS)
        cpu.mem_write(MODELS + 0x24, struct.pack("<3i", *ENTRANCE))
        cpu.mem_write(marker, bytes(0x80))
        expect("range command", command(0x326, 0x103, 0x14000), 0xDEADBEEF)
        expect("changed range", game.word(target + 0x68), 0x14000)
        expect("XYZ command", command(0x328, 0x103, -4096, 8192, 12288), 0xDEADBEEF)
        call("StoryActor_ShowMarker", 3, 1)
        expect("marker XYZ", struct.unpack("<3i", cpu.mem_read(marker + 0x24, 12)), (-86016, 8192, 176128))
        expect("visible", cpu.mem_read(marker + 0x5B, 1), b"\x01")
        expect("height command", command(0x327, 0x103, -2048), 0xDEADBEEF)
        call("StoryActor_ShowMarker", 3, 1)
        expect("only marker Y", struct.unpack("<3i", cpu.mem_read(marker + 0x24, 12)), (-86016, -2048, 176128))
        call("StoryActor_ShowMarker", 3, 0)
        expect("hidden", cpu.mem_read(marker + 0x5B, 1), b"\0")
        expect("model unchanged", cpu.mem_read(MODELS + 0x24, 12), struct.pack("<3i", *ENTRANCE))

        # Direct 0x340 calls from crs04, tur01 and und02 have at least one
        # fixed axis. The fractional case separates truncating a difference
        # from subtracting truncated endpoints, including with reversed bounds.
        unit = 0x1000
        for slot, start, end in (
            (5, (-116, 0, -32), (-87, 0, 14)),
            (9, (-110, 0, 20), (-50, 0, 20)),
            (9, (-18, 0, -75), (-18, 0, -35)),
            (3, (-20, 0, 40), (-19, 1, 41)),
            (3, (-3.75, 4.5, 0.75), (2, 1, 7)),
        ):
            coords = [int(x * unit) for x in (*start, *end)]
            for seed in (1, 42, 12345):
                game.call("srand", seed)
                state = seed
                draws = []
                for _ in range(4):
                    state = (state * 0x41C64E6D + 12345) & 0xFFFFFFFF
                    draws.append((state >> 16) & 0x7FFF)
                point = []
                for origin, bound, draw in zip(start, end, draws[:3], strict=True):
                    span = abs(int(bound - origin))
                    point.append((int(origin) + (draw % span if span else 0)) * unit)
                cpu.mem_write(base, bytes(20 * STRIDE))
                expect("random placement result", command(0x340, slot, *coords), 0xDEADBEEF)
                expect("next roll", game.call("rand"), draws[3])
                for field in (0, 0x100):
                    actual = cpu.mem_read(base + slot * STRIDE + field, 12)
                    expect("random position and destination", struct.unpack("<3i", actual), tuple(point))

        print(f"{link} OK: 16 fixed and 15 random placements, bik01 X {-12 if moved else -20}, "
              f"angle {expected:#06x}, direct updates unchanged")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--turn-actor-3", action="store_true", help="expect the bik01 half turn")
    parser.add_argument("--move-actor-3", action="store_true", help="expect the bik01 entrance edit")
    parser.add_argument("--extend-actor-3", action="store_true", help="expect a range of 21 at the entrance")
    args = parser.parse_args()
    for link in args.links:
        check(link, args.turn_actor_3, args.move_actor_3, args.extend_actor_3)
        files = pac.nitrofs_files((link / "yugioh2011_eur.nds").read_bytes())
        for stem in ("bik01", "crs04"):
            scene = Placement(link, files)
            scene.extended = args.extend_actor_3
            scene.moved = args.move_actor_3
            scene.story_requests(stem, False)


if __name__ == "__main__":
    main()
