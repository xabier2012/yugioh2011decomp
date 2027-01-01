"""Check deletion, recorded deck details and duel playback in English Records on Windows melonDS 1.1."""

import argparse
import ctypes as ct
import shutil
import struct
import tempfile
import time
import zlib
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

import ntbg
import pac
from check_display_cells import Machine, expect
from check_last_turn_battle import (
    NO_DEFENDER,
    BattleCase,
    battle_cases,
    battle_slots,
    record_battle,
)
from check_melonds_exchange import STEPS as CONTINUE
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, rgb5, run_window
from check_replay_choice import READBACK, TAG, seed_replays
from check_replay_decks import Recorder, read_slots, save_record
from check_story_save import (
    DIR_SIZE,
    DIRECTORIES,
    LOCK,
    PROFILE_SIZE,
    PROFILES,
    STORIES,
    STORY_SIZE,
    StorySave,
)

# Windows virtual keys and scan codes. Use only inputs from the private instance.
KEYS = {
    "A": (88, 0x2D), "B": (90, 0x2C), "Y": (81, 0x10),
    "Down": (83, 0x1F), "Right": (68, 0x20), "Up": (87, 0x11),
}
TITLE = (55, 197, 196, 211)
HELP = (10, 137, 231, 165)
DETAIL = (10, 137, 175, 179)
ROWS = (15, 263, 110, 346)
QUESTION = (15, 263, 110, 278)
OPEN = (
    *CONTINUE[:4],  # Continue, pack, structure deck and duel disk.
    ("5D's Story", TITLE, 0x515D3645, "Down"),
    ("Duelist Menu", TITLE, 0x738047C9, "Right"),
    ("Records", TITLE, 0x9C4131C7, "A"),
    ("Duel Statistics", HELP, 0xF3034ACE, "Up"),
    ("View Replays", HELP, 0x9AD98FE5, "A"),
)
DELETE = (
    ("Guest1", DETAIL, 0xD4B6C42B, "Y"),
    ("cancel deletion", QUESTION, 0x1325190C, "B"),
    ("Guest1", DETAIL, 0xD4B6C42B, "Y"),
    ("confirm deletion", QUESTION, 0x1325190C, "A"),
    ("Guest2", DETAIL, 0xF3AB01B5, "B"),
)
# Detail pane and list pixels, including the seven or eight blocks in row one.
EIGHT_BLOCK_ROW = 0xB38022A6
RECORDED = {2: ("Guest6", 0xC47C9EBC, 0xC7E6D251), 4: ("Team1", 0xCB5ADB7B, EIGHT_BLOCK_ROW)}


# Native RGB crops from an English two-player replay. Require the turn digits
# in order, both clock messages and the result before accepting the list again.
TURN = (176, 159, 192, 173)
NOTICE = (21, 267, 232, 321)
FIVE_TURNS = (
    ("five-turn replay", DETAIL, 0xB0640B81, "A"),
    ("turn 1", TURN, 0x18E6AF73, None),
    ("turn 2", TURN, 0x4AAD5953, None),
    ("Extra Turns", NOTICE, 0x9FDEBF14, None),
    ("turn 3", TURN, 0x1CD58F4A, None),
    ("turn 4", TURN, 0x53164BC5, None),
    ("turn 5", TURN, 0xCD0BACFE, None),
    ("Sudden-death playoff", NOTICE, 0x10949F53, None),
    ("zero LP", (225, 152, 256, 164), 0xFC7B74CC, None),
    ("YOU WIN", (68, 264, 188, 309), 0x99B7E934, None),
    ("replay list after the duel", DETAIL, 0xB0640B81, "B"),
)


# The two LP labels still show 8000 even though the defender starts at a lower
# value. Check those pixels separately from the LP words in the engine test.
LAST_TURN = (
    ("two-turn replay", DETAIL, 0xA69AFABA, "A"),
    ("turn 1", TURN, 0x18E6AF73, None),
    ("Last Turn title", (96, 3, 162, 20), 0xBD7AB6A5, None),
    ("turn 2", TURN, 0x4AAD5953, None),
    ("trap activation", (48, 116, 188, 144), 0x22A82A1F, None),
    ("left LP label", (8, 152, 40, 164), 0x62DAE1BD, None),
    ("right LP label", (225, 152, 256, 164), 0xE678E39F, None),
)
BACK_TO_LIST = ("replay list after the duel", DETAIL, 0xA69AFABA, "B")
ATTACKER_ATK = (155, 82, 254, 92)
DEFENDER_ATK = (4, 97, 103, 109)
ATK_CRC = {1900: 0x860CA1E6, 200: 0x3EC741D7, 1800: 0x853BFF57}
# The local player is the defender.
RESULTS = {
    1: ("YOU WIN", 0x99B7E934),
    2: ("YOU LOSE", 0x756A96C1),
    3: ("Draw", 0xA5A32C9C),
}


# The left edge of each hand clears as the remaining cards recenter.
# Require both strips from one frame before, during and after the discards.
TOP_HAND = (56, 192, 200, 208)
BOTTOM_HAND = (78, 366, 178, 384)
HAND_CHECKS = {
    "six and four cards": (TOP_HAND, 0x2876F502, BOTTOM_HAND, 0x4A6D54F4),
    "active side first": ((56, 192, 67, 197), 0x8C0BDE79, BOTTOM_HAND, 0x4A6D54F4),
    "trap owner first": (TOP_HAND, 0x2876F502, (80, 370, 90, 384), 0x219A4469),
    "both hands cleared": (TOP_HAND, 0xFF43B8E9, BOTTOM_HAND, 0xCD6FDDF5),
}


@dataclass(frozen=True)
class BattleReplay:
    case: BattleCase
    reverse: bool = False

    @property
    def order(self):
        return "trap owner first" if self.reverse else "active side first"

    @property
    def blocks(self):
        return 8 if self.case.winner == 1 else 7

    def steps(self):
        hands = ("six and four cards", self.order, "both hands cleared")
        checks = tuple((name, *HAND_CHECKS[name][:2], None) for name in hands)
        label, crc = RESULTS[self.case.winner]
        battle = () if self.case.no_defender else (
            (f"{self.case.attack} vs 1800", ATTACKER_ATK, ATK_CRC[self.case.attack], None),
        )
        return (
            *LAST_TURN, *checks, *battle,
            (label, (68, 264, 188, 309), crc, None),
            BACK_TO_LIST,
        )

    def result(self, lp):
        label = RESULTS[self.case.winner][0]
        matchup = "no defender" if self.case.no_defender else f"{self.case.attack} vs 1800"
        return (f"turns 1-2, Last Turn, {self.order}, {lp} LP in log, row {self.case.row}, "
                f"{matchup}, {label} and replay list")


# The first title appears while setting the trap. Require it again after
# the sixth card and the activation line, before the opponent's hand shrinks.
DROP_OFF = (
    LAST_TURN[0],
    LAST_TURN[1],
    ("Drop Off set", (97, 3, 155, 20), 0x29EEE33F, None),
    LAST_TURN[3],
    ("six cards", (56, 189, 200, 211), 0x8D691773, None),
    LAST_TURN[4],
    ("Drop Off activated", (97, 3, 155, 20), 0x29EEE33F, None),
    ("five cards", (55, 189, 201, 211), 0x676D2A43, None),
    ("trap in graveyard", (211, 293, 236, 328), 0x0A63E1DF, None),
    ("YOU WIN", (68, 264, 188, 309), 0x99B7E934, None),
    BACK_TO_LIST,
)


@dataclass(frozen=True)
class ServantReplay:
    friendly_only: bool
    return_entry: bytes | None = None
    stat_icon_y: int | None = None

    @property
    def stays(self):
        return self.friendly_only or self.return_entry is not None

    @property
    def destination(self):
        from check_servant import return_action

        return return_action(self.return_entry) if self.return_entry is not None else None

    def steps(self):
        return (
            LAST_TURN[0], LAST_TURN[1], LAST_TURN[3],
            ("Servant title", (68, 3, 187, 20), 0x6CF701FF, None),
            FIVE_TURNS[-2],
            ("Servant final field", (116, 255, 131, 271), 0x582EEFED if self.stays else 0x59970354, None),
            BACK_TO_LIST,
        )

    def graveyard(self):
        return 0xD444E1F3 if self.stays else 0xB37F8002

    def zones(self):
        zones = [
            ((22, 255, 44, 274), self.graveyard()),
            ((117, 305, 136, 322), 0x071813F5 if self.return_entry is not None else 0xC8031137),
        ]
        if self.return_entry is not None:
            hand = self.destination == "hand"
            zones.extend([
                ((221, 345, 234, 356), 0x5BCC2D8D if hand else 0xDA925932),  # 34 or 35 in deck
                ((55, 365, 201, 383), 0x33777DBF if hand else 0x3CA53460),  # six or five in hand
            ])
        return zones


@dataclass(frozen=True)
class PyramidReplay:
    boosts: int
    extra_turns: int | None = None
    defense: bool = False

    @property
    def extended(self):
        return self.extra_turns is not None

    def steps(self):
        panel = ()
        if self.defense:
            # The panel briefly shows the boosted DEF above Garnet's printed 1900/0.
            stats = 0xFEC08A0F if self.boosts == 1 else 0xF3A87F59
            panel = (("Garnet DEF", (8, 124, 96, 152), stats, None),)
            damage, remaining = 0x4DF3DE70, 0xC8DCAA30
        else:
            damage, remaining = (0x5BCB3457, 0x84EFD79B) if self.boosts == 1 else (0xA61B4391, 0x127DEA12)
        start, end = LAST_TURN[0], BACK_TO_LIST
        checks = ()
        if self.extended:
            start = ("four-turn replay", DETAIL, 0xD9C55002, "A")
            end = ("replay list after the duel", DETAIL, 0xD9C55002, "B")
            checks = (
                ("Garnet on turn 3", TURN, FIVE_TURNS[4][2], None),
                ("Garnet on turn 4", TURN, FIVE_TURNS[5][2], None),
            )
        return (
            start, LAST_TURN[1], LAST_TURN[3],
            ("Pyramid Energy title", (68, 3, 187, 20), 0xCE73DC76, None),
            *panel,
            ("Garnet direct damage", (152, 64, 233, 90), damage, None),
            ("remaining LP", (8, 152, 40, 164), remaining, None),
            *checks, FIVE_TURNS[-2], end,
        )

    def field(self, label):
        # Match Draw Phase and the center monster in the same frame as the turn number.
        boosted = label == "Garnet on turn 3" and self.extra_turns == 1
        return (
            ((82, 173, 172, 184), 0xDCA782E8),
            ((126, 246, 142, 253), 0xC9D30A69 if boosted else 0xEFA236AF),
        )


@dataclass(frozen=True)
class EquipReplay:
    allow_axe: bool
    rival: bool = False

    def steps(self):
        title = ("Servant title", (68, 3, 187, 20), 0x6CF701FF, None)
        turns = (title, LAST_TURN[3]) if self.rival else (LAST_TURN[3], title)
        if self.rival:
            monster = (115, 298, 142, 332), 0xCFA2E8FC if self.allow_axe else 0x3A49DFD4
        else:
            monster = (113, 244, 146, 278), 0xA1B6049D if self.allow_axe else 0x30AAA3DD
        return (
            LAST_TURN[0], LAST_TURN[1], *turns,
            ("Axe of Despair", (68, 3, 187, 20), 0xCD1537A0, None),
            FIVE_TURNS[-2],
            ("equip result", *monster, None),
            BACK_TO_LIST,
        )

    def zones(self):
        if self.rival:
            # The spell and the monster go to different graveyards.
            return (
                ((115, 210, 141, 245), 0x66F2A311 if self.allow_axe else 0x0C775D53),
                ((22, 255, 44, 274), 0xD444E1F3 if self.allow_axe else 0x3F09F8BC),
                ((213, 301, 234, 322), 0x0FAFD4C2 if self.allow_axe else 0x03C83541),
            )
        return (
            ((117, 218, 139, 239), 0x248146F8 if self.allow_axe else 0x730EDEBE),
            ((22, 255, 44, 274), 0xD444E1F3 if self.allow_axe else 0x3F09F8BC),
        )


@dataclass(frozen=True)
class DnaReplay:
    machine_zombie: bool = False
    transplant: bool = False
    water_wind: bool = False
    record_root: Path | None = None

    def steps(self):
        return (
            LAST_TURN[0], LAST_TURN[1], LAST_TURN[3], LAST_TURN[4],
            ("DNA Transplant activated", (88, 3, 177, 20), 0x0C6B136B, None) if self.transplant else
            ("DNA Surgery activated", (88, 3, 177, 20), 0xCFAF49DD, None),
            ("Darius after activation", (88, 3, 177, 20), 0xD24353EC, None),
            FIVE_TURNS[-2], BACK_TO_LIST,
        )


@dataclass(frozen=True)
class CoinReplay:
    reply: int
    reverse: bool

    @property
    def banish(self):
        # The fifth turn toss lands on heads in both builds.
        return (self.reply == 1) != self.reverse

    def steps(self):
        choice = ("HEADS", 0x1FFFF98F) if self.reply else ("TAILS", 0x811D9BF2)
        return (
            FIVE_TURNS[0], FIVE_TURNS[1], FIVE_TURNS[2], *FIVE_TURNS[4:7],
            ("discard in opposing graveyard", (21, 248, 45, 279), 0x00FDA93B, None),
            LAST_TURN[4],
            ("Fiend Comedian activated", (80, 3, 179, 20), 0x9C88CF7A, None),
            (choice[0], (0, 362, 31, 383), choice[1], None),
            ("resolved piles", (212, 298, 235, 325), 0x7C310057 if self.banish else 0x92DD9130, None),
            ("YOU LOSE", (68, 264, 188, 309), 0x756A96C1, None), FIVE_TURNS[-1],
        )

    def pile_checks(self):
        # Check both sides in the same frame as the spent trap.
        if self.banish:
            return (((0, 253, 19, 277), 0xAE51BB38), ((221, 345, 234, 356), 0x425D3BC2))
        return (((21, 248, 45, 279), 0x00FDA93B), ((221, 345, 234, 356), 0xC263D2B8))

    def result(self):
        call = "heads" if self.reply else "tails"
        effect = "banished, deck 32" if self.banish else "retained, deck 31"
        return f"turns 1-5, Fiend Comedian, {call}, {effect}, YOU LOSE and replay list"


def stat_icon_pixels(rom, y):
    """Read the opaque pixels of the two icons and the palette loaded last."""
    files = pac.nitrofs_files(rom.read_bytes())
    sprites = dict(pac.parse_pac(files["Data_arc_pac/duel2d.pac"]))
    sheet = ntbg.decode(sprites["info_icons_3.lz5bg"])
    start, size = ntbg.blocks(sheet)[b"OBJD"]
    tiles = sheet[start + size - 3 * 128:start + size]
    colors = ntbg.decode(sprites["info_icons_31.lz5bg"])
    palette = struct.unpack_from("<16H", colors, ntbg.blocks(colors)[b"PALT"][0] + 4)
    expected = {}
    for index, left in enumerate((0, 48)):
        # Only the top left tile in each 16x16 cell contains ink.
        cell = tiles[index * 128:(index + 1) * 128]
        expect("unused icon tiles", cell[32:], bytes(96))
        for pixel in range(64):
            color = cell[pixel // 2] >> (4 * (pixel % 2)) & 15
            if color:
                expected[left + pixel % 8, y + pixel // 8] = palette[color]
    expect("opaque ATK and DEF pixels", len(expected), 94)
    return expected


def stat_icons_visible(screen, expected):
    # Servant has 100 ATK and 100 DEF. The numbers must stay put.
    for rect, crc in (((8, 136, 48, 152), 0x0923D0C6), ((56, 136, 96, 152), 0x299E167B)):
        if zlib.crc32(screen.crop(rect).tobytes()) != crc:
            return False
    pixels = screen.load()
    return all(rgb5(pixels[pos]) == value for pos, value in expected.items())


def play(root, count, playback=None):
    icons = None
    if isinstance(playback, ServantReplay) and playback.stat_icon_y is not None:
        icons = stat_icon_pixels(root / "test.nds", playback.stat_icon_y)
    if isinstance(playback, CoinReplay) or (isinstance(playback, PyramidReplay) and playback.extended):
        actions = playback.steps()
        row = EIGHT_BLOCK_ROW
    elif isinstance(playback, (DnaReplay, ServantReplay, EquipReplay, PyramidReplay)):
        actions = playback.steps()
        row = RECORDED[count][2]
    elif isinstance(playback, BattleReplay):
        actions = playback.steps()
        row = EIGHT_BLOCK_ROW if playback.blocks == 8 else RECORDED[count][2]
    elif playback:
        actions = {"drop": DROP_OFF, "turns": FIVE_TURNS}[playback]
        row = RECORDED[count][2]
    elif count:
        name, details, row = RECORDED[count]
        actions = ((name, DETAIL, details, "B"),)
    else:
        actions = DELETE
    steps = (*OPEN, *actions, ("return to Records", HELP, 0x9AD98FE5, None))
    step = 0
    last = 0
    retry_start = False

    def inspect(user, hwnd, image):
        nonlocal step, last, retry_start
        screen = image.crop((0, image.height - 2 * HEIGHT, WIDTH, image.height)).convert("RGB")

        def visible(index):
            label, box, expected, button = steps[index]
            if zlib.crc32(screen.crop(box).tobytes()) != expected:
                return False
            if label == "Servant title" and icons is not None:
                return stat_icons_visible(screen, icons)
            if box == ATTACKER_ATK:
                return zlib.crc32(screen.crop(DEFENDER_ATK).tobytes()) == 0x013101FA
            if label in HAND_CHECKS:
                bottom, crc = HAND_CHECKS[label][2:]
                return zlib.crc32(screen.crop(bottom).tobytes()) == crc
            if label in ("equip result", "Servant final field"):
                # Check all zones in one frame after the result banner has cleared.
                return all(zlib.crc32(screen.crop(box).tobytes()) == crc for box, crc in playback.zones())
            if label in ("Garnet on turn 3", "Garnet on turn 4"):
                return all(zlib.crc32(screen.crop(area).tobytes()) == crc for area, crc in playback.field(label))
            if label == "resolved piles":
                return all(zlib.crc32(screen.crop(area).tobytes()) == crc for area, crc in playback.pile_checks())
            if button == "Down":
                # The story title is visible behind the last unlock notice.
                # Wait for the selected icon before leaving the notice step.
                _, icon, selected, _ = CONTINUE[4]
                return zlib.crc32(screen.crop(icon).tobytes()) == selected
            return True

        current = step
        retrying = False
        if not visible(current):
            if playback and len(OPEN) < step < len(steps) - 1:
                # The menu can swallow A during its opening fade. Once the detail
                # pane disappears, never resend it, even if the list returns.
                if step != len(OPEN) + 1 or not retry_start:
                    return
                if not visible(len(OPEN)):
                    retry_start = False
                    return
                retrying = True
            # During a fade a menu can be visible before it accepts input.
            # Only repeat on the previous screen, never during deletion.
            if not step or time.monotonic() - last < 3 or steps[step - 1][1] == QUESTION:
                return
            current -= 1
            if not visible(current):
                return
        label, box, _, button = steps[current]
        if box == DETAIL:
            # The top screen stays visible behind the question. Wait for the
            # uncovered bottom rows, including the sixth slot after deletion.
            if count:
                area, rows = (15, 211, 217, 346), row
            else:
                area, rows = ROWS, 0xAB10737C if label == "Guest1" else 0xE2B6FEF2
            if zlib.crc32(screen.crop(area).tobytes()) != rows:
                return
        if button is None:
            if current == len(steps) - 1:
                return True
            step += 1
            return
        key, scan = KEYS[button]
        if playback and current == len(OPEN):
            retry_start = not retrying
        if retrying:
            print("Replay list still visible before turn 1, retrying A once", flush=True)
        else:
            time.sleep(2 if current == 0 or button == "Down" else 0.9)
        if not user.PostMessageW(hwnd, 0x100, key, (scan << 16) | 1):
            raise ct.WinError(ct.get_last_error())
        time.sleep(0.09 if button in ("Down", "Right", "Up") else 0.17)
        if not user.PostMessageW(hwnd, 0x101, key, (scan << 16) | 0xC0000001):
            raise ct.WinError(ct.get_last_error())
        step = current + 1
        last = time.monotonic()

    # Catch the short card preview before the direct attack animation.
    options = {"poll_ms": 50} if isinstance(playback, PyramidReplay) and playback.defense else {}
    if not run_window(root, 210 if playback else 120, inspect, **options):
        raise SystemExit(f"timed out waiting for {steps[step][0]}")


def cartridge(link, hooks):
    machine = Machine(link, duel=False, hooks=[])
    cart = StorySave(machine, hooks, linked_heap=True)
    cart.store(cart.addr["gSaveLockId"], LOCK)
    cart.store(cart.profile + 0x2438, 1 << 8)
    heap = machine.call("NNS_FndCreateExpHeapEx", 0x02374000, 0x10000, 0)
    expect("save heap", heap, 0x02374000)
    cart.store(cart.addr["gOverlayState"] + 0x2C, heap)
    return machine, cart


def initial_save(link, count, playback=None, *, lp=1000, rom=None):
    if count:
        cards, files, archives, slots = read_slots(rom or link / "yugioh2011_eur.nds")
        if isinstance(playback, BattleReplay):
            record, turn = record_battle(link, cards, battle_slots(cards, archives, slots), playback.case,
                                         lp=lp, reverse=playback.reverse)
            size = 893 if playback.blocks == 8 else 892 if playback.case.row == 6 else 891
            if playback.case.no_defender:
                size = 862
            expect("battle record length", len(record), size)
        elif isinstance(playback, PyramidReplay):
            from check_pyramid_replay import record_pyramid

            record, turn = record_pyramid(link, cards, archives, slots, playback.boosts,
                                          choice=int(playback.defense), extra_turns=playback.extra_turns)
            expect("Pyramid Energy recording length", len(record), 919 if playback.extended else 873)
            expect("last recorded turn", turn, 3 if playback.extended else 1)
        elif isinstance(playback, EquipReplay):
            from check_servant_equip import record_equip

            record, turn = record_equip(link, cards, archives, slots, playback.allow_axe, rival=playback.rival)
            expect("equip record length", len(record), 843)
        elif isinstance(playback, ServantReplay):
            from check_servant import record_servant

            record, turn = record_servant(link, cards, archives, slots, playback.friendly_only,
                                          return_entry=playback.return_entry)
            expect("Servant record length", len(record), 839 if playback.return_entry is not None else 835)
        elif isinstance(playback, DnaReplay):
            from check_dna_surgery import (
                MACHINE,
                TRANSPLANT,
                WATER,
                WIND,
                ZOMBIE,
                record_dna,
            )

            if playback.transplant:
                effective = WIND if playback.water_wind else WATER
                record, turn = record_dna(link, cards, archives, slots, WATER, effective, cid=TRANSPLANT,
                                          record_root=playback.record_root)
            else:
                effective = ZOMBIE if playback.machine_zombie else MACHINE
                record, turn = record_dna(link, cards, archives, slots, MACHINE, effective)
            expect("DNA trap recording length", len(record), 844)
        elif playback == "drop" or isinstance(playback, CoinReplay):
            import check_traps

            if isinstance(playback, CoinReplay):
                pair = battle_slots(cards, archives, slots, check_traps.FIEND)
                record, turn = check_traps.record_fiend(link, cards, pair, playback.reply, playback.reverse)
                expect("eight-block coin recording", len(record), 915)
            else:
                cid = check_traps.DROP_OFF
                record, turn = check_traps.play(link, cards, battle_slots(cards, archives, slots, cid), cid)
        elif playback:
            from check_replay_turns import capture

            record, turn = capture(link, cards, slots[:2], 0)
        else:
            record, turn = Recorder(link, cards).record(slots[:count]), 99
        return save_record(link, cards, files, archives, record, choice="save", turn=turn)
    with ExitStack() as hooks:
        machine, cart = cartridge(link, hooks)
        machine.call("Save_ResetDirectory")
        expect("initial story", machine.call("Save_CommitStory", limit=5000000), 0)
        records = seed_replays(machine, [3832] * 6)
        expect("write signature", machine.call("Save_WriteSignature"), 0)
        cart.check_io("initial save")
        return bytes(cart.backup), records


def check_replays(emulator, link, count=0, *, playback=None, lp=1000, rom=None):
    reference = link / "yugioh2011_eur.nds"
    rom = rom or reference
    saved, records = initial_save(link, count, playback, lp=lp, rom=rom)
    if (rom != reference and isinstance(playback, BattleReplay)
            and playback.case.row == 0 and playback.case.attack == 1800):
        control = BattleReplay(battle_cases(1900)[0], playback.reverse)
        original, _ = initial_save(link, count, control, lp=lp)
        expect("same signed save for Garnet's win and draw", saved == original, True)
    with tempfile.TemporaryDirectory(prefix="byyp-replays-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        shutil.copyfile(rom, root / "test.nds")
        keyboard = "".join(f"{button} = {key}\n" for button, (key, _) in KEYS.items())
        (root / "melonDS.toml").write_text(
            f"LimitFPS = true\n[Instance0]\n[Instance0.Keyboard]\n{keyboard}"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        path = root / "test.sav"
        path.write_bytes(saved)
        play(root, count, playback)
        output = path.read_bytes()
    expect("save length", len(output), len(saved))
    with ExitStack() as hooks:
        machine, cart = cartridge(link, hooks)
        cart.backup[:] = output
        expect("normal load", machine.call("Save_Load", limit=5000000), 1)
        expect("valid profile", cart.word(cart.addr["gSaveLoadState"]), 1)
        # The menu saves the unlocks first. Deletion publishes one more directory.
        expect("generation", cart.word(cart.addr["gSaveDirectoryGeneration"]) & 0xFFFF, 3 if count else 9)
        expect("selected copies", cart.transfers[:4], [
            ("read", DIRECTORIES[0], DIR_SIZE), ("read", DIRECTORIES[1], DIR_SIZE),
            ("read", PROFILES[0], PROFILE_SIZE), ("read", STORIES[1], STORY_SIZE),
        ])
        if count:
            size = len(records[0][0])
            blocks = (size + 4 + 127) // 128
            extended = isinstance(playback, PyramidReplay) and playback.extended
            expected = 8 if count == 4 or isinstance(playback, CoinReplay) or extended else 7
            if isinstance(playback, BattleReplay):
                expected = playback.blocks
                # Save_ReadEntryData always reads the checksum separately, even
                # when it shares the last payload block at 891 or 892 bytes.
                expect("last payload read", cart.transfers[10], ("read", 0x1000, size - 6 * 128))
                expect("checksum read", cart.transfers[11], ("read", 0x1080 if expected == 8 else 0x1000, 128))
            expect("replay blocks", blocks, expected)
            reads, free = 15 + (size + 127) // 128, 190 - blocks
        else:
            reads, free = 169, 40
        retained = records if count else records[1:]
        expect("load reads", len(cart.transfers), reads)
        expect("replay count", machine.call("Save_CountType5"), len(retained))
        expect("free blocks", machine.call("Save_CountAvailableBlocks"), free)
        for i, (record, tag) in enumerate(retained):
            expect("payload size", machine.call("Save_GetList5EntrySize", i), len(record))
            machine.cpu.mem_write(TAG, b"\xFF")
            machine.cpu.mem_write(READBACK, b"\xA5" * (len(record) + 1))
            expect("read record", machine.call("Save_ReadList5", i, READBACK, TAG, limit=5000000), 1)
            expect("tag", machine.cpu.mem_read(TAG, 1), bytes([tag]))
            data = machine.cpu.mem_read(READBACK, len(record) + 1)
            expect(f"record {i} and guard", data == record + b"\xA5", True)
        expect("reads only", all(kind == "read" for kind, _, _ in cart.transfers), True)
        expect("unchanged after load", cart.backup == output, True)
        cart.check_io("read emulator save")
    result = f"{count} decks, {RECORDED[count][0]}, turn 100" if count else "Y B, Y A, Guest2 through Guest6"
    if isinstance(playback, BattleReplay):
        result = playback.result(lp)
    elif isinstance(playback, DnaReplay):
        trap = "DNA Transplant" if playback.transplant else "DNA Surgery"
        result = f"turns 1-2, {trap}, Darius, YOU WIN and replay list"
    elif isinstance(playback, PyramidReplay):
        damage = 1900 if playback.defense else 1900 + 200 * playback.boosts
        result = f"Pyramid Energy, {damage} damage, {8000 - damage} LP"
        if playback.defense:
            result += f", Garnet DEF {500 * playback.boosts}"
        if playback.extended:
            result += f", turn 3 ATK {2100 if playback.extra_turns else 1900}, turn 4 ATK 1900"
        result += ", YOU WIN and replay list"
    elif isinstance(playback, EquipReplay):
        field = "Axe of Despair equipped" if playback.allow_axe else "both cards in graveyard"
        target = "opposing Servant" if playback.rival else "Servant"
        result = f"turns 1-2, {target}, {field}, YOU WIN and replay list"
    elif isinstance(playback, ServantReplay):
        zone = "center slot" if playback.stays else "graveyard"
        move = f" to {playback.destination}" if playback.return_entry is not None else ""
        result = f"turns 1-2, Laquari{move}, Servant in {zone}, YOU WIN and replay list"
        if playback.stat_icon_y is not None:
            result += f", ATK/DEF icons at y={playback.stat_icon_y}, both stats 100"
    elif playback == "drop":
        result = "turns 1-2, Drop Off, six to five cards, YOU WIN and replay list"
    elif isinstance(playback, CoinReplay):
        result = playback.result()
    elif playback:
        result = "turns 1-5, Extra Turns, Sudden-death playoff, YOU WIN and replay list"
    print(f"{link} melonDS OK: Continue, Records, {result}, {free} free blocks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("links", type=Path, nargs="+")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--turns", dest="playback", action="store_const", const="turns",
                       help="play a five-turn duel and verify the return")
    group.add_argument("--last-turn", dest="playback", action="store_const", const="battle",
                       help="play a two-turn duel with a set trap and a battle")
    group.add_argument("--last-turn-no-defender", dest="playback", action="store_const", const="no-defender",
                       help="play Ryko against the edited Last Turn target filter")
    group.add_argument("--drop-off", dest="playback", action="store_const", const="drop",
                       help="play a two-turn duel through the draw, discard and surrender")
    group.add_argument("--pyramid-energy", type=int, choices=(1, 2), metavar="BOOSTS",
                       help="replay Garnet's direct attack with one or two Pyramid Energy boosts")
    group.add_argument("--pyramid-defense", type=int, choices=(1, 2), metavar="BOOSTS",
                       help="check Garnet's DEF before the direct attack with one or two DEF boosts")
    group.add_argument("--pyramid-duration", type=int, choices=(0, 1), metavar="EXTRA_TURNS",
                       help="check Garnet's ATK on turns 3 and 4 after a single Pyramid Energy boost")
    group.add_argument("--servant-equip", action="store_true", help="target Servant with Axe of Despair")
    group.add_argument("--rival-equip", action="store_true", help="equip the other player's Servant")
    parser.add_argument("--allow-rival-axe", action="store_true", help="expect the edited rule with --rival-equip")
    parser.add_argument("--allow-axe", action="store_true", help="expect the edited rule with --servant-equip")
    group.add_argument("--servant", action="store_true", help="summon Laquari followed by Reptilianne Servant")
    parser.add_argument("--stat-icon-y", type=int, choices=range(136, 145), metavar="Y",
                        help="check the ATK and DEF icons at Y=136..144 with --servant")
    parser.add_argument("--return-entry", type=Path, help="replay an inserted Laquari return with --servant")
    parser.add_argument("--friendly-only", action="store_true", help="expect the edited rule with --servant")
    group.add_argument("--dna-transplant", action="store_true", help="play the WATER declaration and surrender")
    transplant_edits = parser.add_mutually_exclusive_group()
    transplant_edits.add_argument("--exclude-water", type=Path, metavar="BASE",
                                  help="play a WATER declaration from BASE after disabling its cursor")
    transplant_edits.add_argument("--water-wind", action="store_true", help="check the edited attribute in the ARM recording")
    group.add_argument("--dna-surgery", action="store_true", help="play the Machine declaration and surrender")
    parser.add_argument("--machine-zombie", action="store_true", help="check the edited race in the ARM recording")
    group.add_argument("--fiend-comedian", action="store_true", help="play both calls after a hand-limit discard")
    parser.add_argument("--reverse-coin", action="store_true", help="expect the edited rule with --fiend-comedian")
    group.add_argument("--decks", action="store_true", help="show two recorded layouts instead of deleting a row")
    parser.add_argument("--reverse-discards", action="store_true", help="expect the trap owner first with --last-turn")
    parser.add_argument("--last-turn-lp", type=int, help="defender LP in the prepared Last Turn recording")
    parser.add_argument("--last-turn-row", type=int, choices=(0, 3, 6), help="attacker row for --last-turn (default 0)")
    parser.add_argument("--rom", type=Path, help="use one PAC build for recording and playback with --last-turn")
    parser.add_argument("--garnet-atk", type=int, choices=(1800, 1900), help="expected row 0 ATK (default 1900)")
    args = parser.parse_args()
    if args.pyramid_energy:
        args.playback = PyramidReplay(args.pyramid_energy)
    if args.pyramid_defense:
        args.playback = PyramidReplay(args.pyramid_defense, defense=True)
    if args.pyramid_duration is not None:
        args.playback = PyramidReplay(1, args.pyramid_duration)
    if args.last_turn_lp is not None and (args.playback != "battle" or not 1 <= args.last_turn_lp <= 32767):
        parser.error("--last-turn-lp requires --last-turn and a value from 1 to 32767")
    if args.playback == "battle":
        if args.rom and len(args.links) != 1:
            parser.error("--rom requires one matching code link")
        if args.garnet_atk and args.last_turn_row:
            parser.error("--garnet-atk requires row 0")
        cases = {case.row: case for case in battle_cases(args.garnet_atk or 1900)}
        args.playback = BattleReplay(cases[args.last_turn_row or 0], args.reverse_discards)
    elif args.reverse_discards or args.rom or args.last_turn_row is not None or args.garnet_atk:
        parser.error("--reverse-discards, --rom, --last-turn-row and --garnet-atk require --last-turn")
    if args.playback == "no-defender":
        args.playback = BattleReplay(NO_DEFENDER)
    if args.reverse_coin and not args.fiend_comedian:
        parser.error("--reverse-coin requires --fiend-comedian")
    if args.machine_zombie and not args.dna_surgery:
        parser.error("--machine-zombie requires --dna-surgery")
    if (args.water_wind or args.exclude_water) and not args.dna_transplant:
        parser.error("--water-wind and --exclude-water require --dna-transplant")
    if args.allow_axe and not args.servant_equip:
        parser.error("--allow-axe requires --servant-equip")
    if args.allow_rival_axe and not args.rival_equip:
        parser.error("--allow-rival-axe requires --rival-equip")
    if args.rival_equip:
        args.playback = EquipReplay(args.allow_rival_axe, rival=True)
    if args.servant_equip:
        args.playback = EquipReplay(args.allow_axe)
    if args.stat_icon_y is not None and not args.servant:
        parser.error("--stat-icon-y requires --servant")
    if args.friendly_only and not args.servant:
        parser.error("--friendly-only requires --servant")
    if args.return_entry and (not args.servant or args.friendly_only):
        parser.error("--return-entry requires --servant with the original field rule")
    if args.servant:
        entry = args.return_entry.read_bytes() if args.return_entry else None
        args.playback = ServantReplay(args.friendly_only, entry, args.stat_icon_y)
    if args.dna_transplant:
        args.playback = DnaReplay(transplant=True, water_wind=args.water_wind, record_root=args.exclude_water)
    if args.dna_surgery:
        args.playback = DnaReplay(args.machine_zombie)
    for link in args.links:
        if args.fiend_comedian:
            for reply in (0, 1):
                check_replays(args.emulator, link, 2, playback=CoinReplay(reply, args.reverse_coin))
            continue
        counts = (2, 4) if args.decks else (2 if args.playback else 0,)
        for count in counts:
            check_replays(args.emulator, link, count, playback=args.playback, lp=args.last_turn_lp or 1000, rom=args.rom)


if __name__ == "__main__":
    main()
