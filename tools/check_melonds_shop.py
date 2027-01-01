"""Start Narumi's or Salida Noula's duel from an isolated English shop save in Windows melonDS 1.1."""

import argparse
import ctypes as ct
import shutil
import struct
import tempfile
import time
import zlib
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

import pac
import rpg_ws
from check_deck_index import expected_deck
from check_deck_redirect import (
    DECK,
    NARUMI,
    PLAYER,
    ROSSI,
    SALIDA,
    change_value,
    redirect,
)
from check_display_cells import expect
from check_draw_counts import check_charity_rom
from check_fusion_choice import fusion_files
from check_fusion_reply import TYPHOON, reply_files
from check_melonds_exchange import (
    CHOICES,
    KEYS,
    NOTICE,
    RADAR,
    STEPS,
    STORY,
    YES,
    press,
)
from check_melonds_title import FIRMWARE, HEIGHT, WIDTH, run_window
from check_memory_prizes import (
    ARCHIVE,
    BLUE_EYES,
    ORIGINAL,
    init_memory_cards,
    present_files,
    prize_files,
)
from check_oath_duel import oath_files, spell_files
from check_rpg_paths import Replay
from check_shop_return import return_files
from check_story_save import LOCK, StorySave
from PIL import ImageGrab

CAPTION = (6, 136, 188, 183)
EMPTY_CENTER = 0x2631F9E3
CARD_BACK = 0x1EDD8BFB
EXTRA = (211, 215, 234, 248)
# Verify both the card back and its counter, or the empty zone.
EXTRA_CRC = {9: 0x39722EE4, 3: 0x0B5EDCA8, 0: 0x53302D8D, 15: 0x0237233B}


# Salida's fourth list row and the corresponding full match caption.
PRIZE_CAPTIONS = {0x375350A1: 0xC050EBA4, 0xDC4E71E7: 0x3FFAB41A}


HINT_CAPTIONS = {4: 0x359B28C7, 5: 0xC0335002}
HINT_SIZES = {4: 1, 5: 3}


def hint_kind(count):
    return {1: 4, 3: 5}[count]


def resumed_board(files, *, hint_count=None, double_tile=False):
    """Prepare a saved board using the current ROM's final three candidates."""
    scripts = dict(pac.parse_pac(files[ARCHIVE]))
    script = rpg_ws.parse(scripts["duel01.lzws"])
    _, offset, selector = rpg_ws.shop_duels(script)[SALIDA.event]
    prizes = rpg_ws.PRIZES.unpack_from(script.data, offset + 0x30)
    if hint_count:
        # Same used surrender, DP and three pairs for either Spy tile.
        kinds = (8, hint_kind(hint_count), 13, 14, 14, 15, 15, 16, 16)
        return struct.pack("<22H", selector, *prizes[3:], *kinds, 4, *([1] * 8))
    # First two tiles match. The Surrender Card ends play without forfeiting the reward.
    kinds = (14, 14, 8, 15, 15, 16, 16, 7 if double_tile else 3, 13)
    return struct.pack("<22H", selector, *prizes[3:], *kinds, *([1] * 9))


def tap_tile(user, hwnd, index):
    """Touch a tile in the three-by-three grid, in row-major order."""
    row, column = divmod(index, 3)
    tap_screen(user, hwnd, 146 + 40 * column, 57 + 51 * row)


@contextmanager
def hold_screen(user, hwnd, x, y):
    """Hold a point relative to the bottom screen."""
    rect = (ct.c_long * 4)()
    if not user.GetClientRect(hwnd, ct.byref(rect)):
        raise ct.WinError(ct.get_last_error())
    point = x | ((rect[3] - HEIGHT + y) << 16)

    def send(message, buttons):
        if not user.PostMessageW(hwnd, message, buttons, point):
            raise ct.WinError(ct.get_last_error())

    send(0x200, 0)
    send(0x201, 1)
    try:
        yield
    finally:
        send(0x202, 0)


def tap_screen(user, hwnd, x, y):
    with hold_screen(user, hwnd, x, y):
        time.sleep(0.12)


def saved_pairs(kinds):
    """Derive the three matches from the game's random second deal."""
    pairs = tuple(tuple(i for i, tile in enumerate(kinds) if tile == kind) for kind in (14, 15, 16))
    expect("three distinct pairs", tuple(map(len, pairs)), (2, 2, 2))
    return pairs


def tile_centers(crc):
    return tuple(crc((x - 10, y - 12, x + 10, y + 12))
                 for y in (246, 297, 348) for x in (146, 186, 226))


def prize_art_visible(crc, offset):
    # Interior of CID 5389 in slot zero, away from the flashing border.
    def art(dx):
        return crc((135 + dx, 234, 151 + dx, 250)) == 0x7C52E656

    return art(offset) and not art(4 - offset) and tile_centers(crc)[1] == CARD_BACK


def present_visible(crc, factor, badge_x=56):
    # The indicator rotates and pulses. Wait for its unscaled frame.
    caption, badge = {
        2: (0x6CAE9E84, 0x0AAE9562),
        3: (0x49B12F15, 0x361E67DD),
        4: (0x603722E7, 0x8DFDC0FD),
    }[factor]
    return (crc(CAPTION) == caption and tile_centers(crc)[7] == 0x549018F1
            and crc((badge_x - 16, 328, badge_x + 16, 344)) == badge)


def check_deal_order(samples, order):
    """Compare the two corners while the deal is still in progress."""
    leads = [first for first, last in samples if first != last]
    expect("at least two partial board samples", len(leads) >= 2, True)
    expect("top left before bottom right", leads, [order == "forward"] * len(leads))
    print(f"Memory test: {order} deal, {len(leads)} partial boards", flush=True)


def hint_candidates(kinds):
    # Slot zero is the spent surrender. DP is eligible, just like either copy of a prize.
    return tuple(i for i in range(1, 9) if kinds[i] not in HINT_SIZES)


def visible_hints(centers, kinds):
    count = next(HINT_SIZES[k] for k in kinds if k in HINT_SIZES)
    changed = tuple(i for i in hint_candidates(kinds) if centers[i] != CARD_BACK)
    if len(changed) == count and all(centers[i] != EMPTY_CENTER for i in changed):
        return changed
    return ()


def check_hint_samples(samples, mode, count=3):
    """Distinguish a sampled blink from steady faces. ARM checks every tick."""
    expect("at least three hint samples", len(samples) >= 3, True)
    expect("only hinted faces or blanks", all(len(row) == count and CARD_BACK not in row for row in samples), True)
    faces = [row for row in samples if EMPTY_CENTER not in row]
    expect("visible hint faces", bool(faces), True)
    expect("stable hint faces", all(row == faces[0] for row in faces), True)
    blanks = samples.count((EMPTY_CENTER,) * count)
    expect("synchronous hint tiles", len(faces) + blanks, len(samples))
    expect("hint blink", blanks > 0, mode == "blink")
    print(f"Memory test: {len(faces)} face samples, {blanks} blank samples", flush=True)


def at_save_point(screen):
    # The final step can differ by a few pixels between runs.
    return any(screen.getpixel((x, y)) == (251, 65, 227) for x in range(206, 214) for y in range(74, 81))


# BYYP CARD_IntID indices for Salida's six prizes and the Blue-Eyes edit.
PRIZE_INDICES = {7570: 2717, 8187: 3272, 8188: 3273, ORIGINAL: 1042, BLUE_EYES: 245, 7202: 2403, 6963: 2221}


@dataclass(frozen=True)
class SavedSheet:
    kinds: tuple[int, ...]
    prizes: tuple[int, ...]
    stamp: int
    collection: bytes


def verify_next_sheet(cart, board, pairs, *, hint_count=None, previous=None):
    """Check the new random deal and the previous sheet's rewards after a field save."""
    def read(offset, size):
        return cart.cpu.mem_read(cart.profile + offset, size)

    clears = 101 if previous else 100
    expect("clear count and rival", struct.unpack("<2H", read(0x28B0, 4)), (clears, 11))
    expect("100-board flag", read(0xE0, 1)[0] & 4, 4)
    stamp = int.from_bytes(read(0x2ACC + 3 * 344, 3), "little")
    expect("100-board event", stamp >> 14 != 1023, True)
    if previous:
        # Moving an earlier event to the end can decrease the milestone's order.
        expect("unchanged milestone day", stamp & 0x3FFF, previous.stamp & 0x3FFF)
        expect("milestone was not appended again", stamp >> 14 <= previous.stamp >> 14, True)
    prizes = struct.unpack_from("<3H", board, 2)
    dealt = struct.unpack("<3H", read(0x28B4, 6))
    expect("three different prizes", len(set(dealt)), 3)
    expect("rival prize pool", set(dealt) <= {7570, 8187, 8188, *prizes}, True)
    kinds = struct.unpack("<9H", read(0x28BA, 18))
    expect("fresh deal", sorted(kinds), [hint_kind(hint_count) if hint_count else 3, 8, 13, 14, 14, 15, 15, 16, 16])
    expect("surrender in upper left", kinds[0], 8)
    expect("only surrender revealed", struct.unpack("<9H", read(0x28CC, 18)), (4, *([1] * 8)))
    collection = bytes(read(0x906, 0x116F - 0x906))
    earned = prizes[:pairs] + (previous.prizes if previous else ())
    for cid, index in PRIZE_INDICES.items():
        copies = (collection[index // 2] >> (4 * (index % 2))) & 15
        expect(f"copies of {cid}", copies, earned.count(cid))
    if previous:
        # The pending deal now belongs to the third sheet. Pay the second sheet only.
        expected = bytearray(previous.collection)
        for cid in previous.prizes:
            index = PRIZE_INDICES[cid]
            expected[index // 2] += 1 << (4 * (index % 2))
            expect(f"acquired {cid}", read(0x116F + index, 1)[0] & 1, 1)
        expect("only the three earned copies changed", collection == expected, True)
        print(f"Memory test: clear {clears}, saved prizes {previous.prizes}, next deal {dealt}, "
              f"milestone order {previous.stamp >> 14} -> {stamp >> 14}", flush=True)
    return SavedSheet(kinds, dealt, stamp, collection)


def resume_next_sheet(machine, cart, link, board):
    """Run the board initializer on the cartridge just loaded, using Salida's one-star setup."""
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

    cpu, addr = machine.cpu, machine.addr
    cpu.mem_write(addr["func_ov042_0215ca40"], (link / "build/arm9_ov042.bin").read_bytes())
    files = pac.nitrofs_files((link / "yugioh2011_eur.nds").read_bytes())
    cards = {k.lower(): v for k, v in pac.parse_pac(files["Data_arc_pac/bin2.pac"])}
    work = 0x02350000
    init_memory_cards(machine, work, cards)
    cpu.mem_write(work, bytes(0x1000))
    cpu.mem_write(addr["gGameState"] + 0x14C4, struct.pack("<7I", 11, 7570, 8187, 8188,
                                                          *struct.unpack_from("<3H", board, 2)))
    snapshot = bytes(cpu.mem_read(cart.profile + 0x28B2, 44))

    def stub(uc, pc, size, name):
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    for name in ("MemoryTile_LoadFace", "func_ov042_02161204", "Card_GetFrame",
                 "MemoryTile_LoadCard", "func_ov042_02160e48"):
        pc = addr[name]
        cpu.hook_add(UC_HOOK_CODE, stub, name, begin=pc, end=pc)
    expect("resume", machine.call("MemoryGame_StartBoard", work, thumb=False), 1)
    expect("consumed selector only", cpu.mem_read(cart.profile + 0x28B2, 44), b"\xff\xff" + snapshot[2:])
    for i, kind in enumerate(struct.unpack_from("<9H", snapshot, 8)):
        tile = struct.unpack("<3I", cpu.mem_read(work + 0x470 + 0xA4 * i, 12))
        expect(f"resumed tile {i}", tile, (kind, int(i != 0), 0))


def verify_collection(link, data, board, multiplier=1, *, next_sheet=None, resume_next=None, previous=None, hint_count=3,
                      double_factor=None):
    """Read the emulator's committed cartridge with the linked save and heap routines."""
    from check_melonds_replays import cartridge

    with ExitStack() as hooks:
        machine, cart = cartridge(link, hooks)
        expect("cartridge size", len(data), len(cart.backup))
        cart.backup[:] = data
        expect("field load", machine.call("Save_Load", limit=5000000), 1)
        expect("valid profile", cart.word(cart.addr["gSaveLoadState"]), 1)
        expect("shop location", cart.cpu.mem_read(cart.story + 4, 14), b"data/car01.ws\0")
        if next_sheet:
            sheet = verify_next_sheet(cart, board, next_sheet, previous=previous,
                                      hint_count=hint_count if resume_next == "hint" else None)
            if resume_next:
                deck = struct.unpack("<3I5H", cart.cpu.mem_read(cart.profile + 0x108, 22))
                expect("saved opening deck", deck, (5, 0, 0, *range(4023, 4028)))
            resume_next_sheet(machine, cart, link, board)
            return sheet
        snapshot = cart.cpu.mem_read(cart.profile + 0x28B2, len(board))
        expect("resumed prizes and tiles", snapshot[:26], board[:26])
        if double_factor:
            expect("Present 2x Card in slot 7", struct.unpack_from("<H", board, 8 + 7 * 2)[0], 7)
        expect("matched pair and surrender", struct.unpack_from("<9H", snapshot, 26),
               (0x104, 0x104, 4, 1, 1, 1, 1, 4 if double_factor else 1, 1))
        cid, = struct.unpack_from("<H", board, 2)
        copies = min(9, multiplier * (double_factor or 1))
        expected = bytearray(0x116F - 0x906)
        index = PRIZE_INDICES[cid]
        expected[index // 2] = copies << (4 * (index % 2))
        actual = cart.cpu.mem_read(cart.profile + 0x906, len(expected))
        for card, index in PRIZE_INDICES.items():
            expect(f"copies of {card} and neighbor", actual[index // 2], expected[index // 2])
            flags = cart.cpu.mem_read(cart.profile + 0x116F + index, 1)[0]
            expect(f"flags for {card}", flags & 9, 9 if cid == card else 0)
        return copies


def start(link, deck, *, salida=False, show_prizes=False, board=None, save_next=False, campaign_event=None,
          pack_total=None, balance=0, structure_deck=None, pack_counters=None):
    """Stage a shop visit or a pending duel in a temporary cartridge."""
    with ExitStack() as hooks:
        cart = StorySave(Replay(link), hooks)
        cart.store(cart.addr["gSaveLockId"], LOCK)
        cart.store(cart.profile + 0x2438, 1 << 8)
        cart.call("Save_ResetDirectory")
        cart.call("Save_InitAppearance")
        cart.call("func_0202df98")
        cart.cpu.mem_write(cart.profile + 0x0C, b"\x01Test\0")
        if pack_total is not None:
            cart.cpu.mem_write(cart.profile + 0x2A4, struct.pack("<H", pack_total))
            for pack in (32, 33, 34):
                cart.cpu.mem_write(cart.profile + 0x2264 + 4 * (pack - 1), b"\x01")
            cart.cpu.mem_write(cart.profile + 0x2ACC + 3 * 132, b"\x00\xc0\xff")
            for pack, counters in (pack_counters or {}).items():
                if not 1 <= pack <= 60:
                    raise ValueError(f"invalid booster ID {pack}")
                cart.cpu.mem_write(cart.profile + 0x2265 + 4 * (pack - 1), bytes([counters]))
        if show_prizes:
            # Mark all six slots of selector 11 as discovered in this private save.
            cart.cpu.mem_write(cart.profile + 0x28DE + 8, b"\xfc")
        if board is not None:
            cart.cpu.mem_write(cart.profile + 0x28B2, board)
        if save_next:
            cart.cpu.mem_write(cart.profile + 0x28B0, struct.pack("<H", 99))
            cart.cpu.mem_write(cart.profile + 0x2ACC + 3 * 344, b"\x00\xc0\xff")
            expect("initial milestone flag", cart.cpu.mem_read(cart.profile + 0xE0, 1)[0] & 4, 0)
        marker, = struct.unpack_from("<H", deck, 12)
        named = struct.pack("<B21sHB3x", 1, b"My Deck", marker, 0) + deck
        cart.cpu.mem_write(cart.profile + 0xEC, named)
        if campaign_event is None:
            cart.cpu.mem_write(cart.story + 4, b"data/car01.ws\0")
            flags = ((0x27E0, 1), (0x2797, int(not salida)), (3, SALIDA.event if salida else 0), (0x2728, int(salida)))
        else:
            cart.cpu.mem_write(cart.story + 4, b"data/duel01.ws\0")
            flags = ((3, campaign_event),)
        for key, value in flags:
            if value:
                cart.call("Save_SetVariable", key, value)
        if balance:
            cart.store(cart.profile + 0x28, balance)
        if structure_deck is not None:
            cart.cpu.mem_write(cart.profile + 0x3324, bytes([structure_deck]))
        before = cart.backup.copy()
        expect("commit", cart.call("Save_CommitStory"), 0)
        cart.check_commit(0, balance, before)
        expect("signature", cart.call("Save_WriteSignature"), 0)
        cart.load_copy(1, balance, False, language=1)
        expect("saved deck", cart.cpu.mem_read(cart.profile + 0xEC, len(named)) == named, True)
        for key, value in flags:
            expect("story flags", cart.call("Save_GetVariable", key), value)
        return bytes(cart.backup)


SPELLS = {0x68E06A09: "fossil", 0x5865F895: "jurassic"}
SALIDA_SPELLS = {0x031F4C37: "reinforcement", 0x25079988: "fusion"}


FOSSIL_TARGETS = {
    0xCCA1D65B: "ptera",
    0xFB07FD4A: "gallim",
    0x2D6187A7: "stauriko",
    0xC9541D3C: "aeolo",
}


RAVINE_TARGETS = {0x4C47456A: "darkspear", 0x277477B7: "dux"}


JOKER = "Arcana Knight Joker"
DRAGON_KNIGHT = "Dark Blade the Dragon Knight"
SALIDA_TITLES = {0x4BBDB6CB: JOKER, 0x96E8F8FC: DRAGON_KNIGHT, 0x031F4C37: "Reinforcement of the Army"}
FUSION_TURNS = {3: 0x0681B602, 5: 0x090B8266}


def fusion_standby(crc, turn, dragon):
    """Distinguish a delayed summon from the identical title during the turn 1 reveal."""
    if crc((179, 160, 188, 171)) != FUSION_TURNS[turn] or crc((82, 173, 172, 184)) != 0xE171F019:
        return False
    title = SALIDA_TITLES.get(crc((0, 0, 180, 18)))
    if title not in (JOKER, DRAGON_KNIGHT):
        return False
    expect("Standby fusion", title, DRAGON_KNIGHT if dragon else JOKER)
    return True


def fusion_on_field(crc, turn, dragon):
    """Let the AI choose the zone. Check the face and ATK together in Main Phase 1."""
    face = 0xE18F953D if dragon else 0xA776A334
    if (crc((179, 160, 188, 171)) != FUSION_TURNS[turn] or crc((82, 173, 172, 184)) != 0x625382AC
            or not any(crc((x, 246, x + 29, 273)) == face for x in range(49, 182, 33))):
        return False
    expect("two cards after placement", crc((224, 236, 234, 244)), 0x6F504D36)
    spell = 0x78095B63 if turn == 3 else 0x7DECBE08
    expect("Future Fusion still active", crc((117, 217, 138, 242)), spell)
    return True


OATH_CHECKS = ("oath-miss", "oath-hit")
DESIGNATOR_CHECKS = ("designator-miss", "designator-hit", "designator-keep", "designator-blocked")


def designator_step(phase, crc, hit, keep=False, blocked=False):
    """Distinguish the two hands and the banished pile after the spell leaves the field."""
    if phase == "Designator opening":
        if (crc((25, 215, 44, 246)) == 0xFEC341C5 and crc((82, 173, 172, 184)) == 0x625382AC
                and crc((68, 362, 187, 383)) == 0x03BEE418):
            return "Designator alternative" if blocked else "Designator declaration"
    elif phase == "Designator alternative":
        title = crc((0, 0, 180, 18))
        if title == 0x53F19309:
            raise SystemExit("D.D. Designator was activated below its hand threshold")
        # Narumi summons Jurrac Velo instead. Check all five possible monster zones.
        if (title == 0xD18DB34F and crc((23, 252, 44, 277)) == 0x18662384
                and any(crc((x, 262, x + 10, 272)) == 0x4B5DCABA for x in range(50, 183, 33))):
            return "Designator done"
    elif phase == "Designator declaration":
        # A miss can name different cards. Check the message border and the exact fixed guess on a hit.
        if (crc((0, 0, 180, 18)) == 0x53F19309 and crc((18, 282, 20, 309)) == 0x94D5C3F4
                and (crc((24, 288, 201, 302)) == 0xB1758493) == hit):
            return "Designator destination"
    elif phase == "Designator destination" and crc((23, 252, 44, 277)) == 0x1F5BD4F4:
        # Spell in Narumi's Graveyard. Compare both hand counters and the player's banished zone.
        state = crc((0, 319, 17, 326)), crc((238, 260, 254, 271)), crc((236, 299, 256, 325))
        if hit:
            expected = 0x74022DAF, 0x8A247164, 0x90BB7612
        elif keep:
            expected = 0x21A4EB1E, 0x8A247164, 0xD70D1049
        else:
            expected = 0x21A4EB1E, 0xD62B5BC0, 0xD70D1049
        if state == expected:
            return "Designator done"
    return phase


def oath_step(phase, crc, hit):
    """Wait for settled frames. The unedited chooser can call different wrong names."""
    title = crc((0, 0, 180, 18))
    lp = crc((224, 152, 256, 164))
    zone = crc((116, 219, 136, 241))
    if phase == "Oath opening":
        if (crc((25, 215, 44, 246)) == 0xFEC341C5 and crc((82, 173, 172, 184)) == 0x625382AC
                and crc((68, 362, 187, 383)) == 0x03BEE418 and lp == 0x779229D3):
            return "Oath placement"
    elif phase == "Oath placement":
        if title == 0xB85D1CB3 and zone == 0x2CF1AF64 and lp == 0x779229D3:
            return "Oath cost"
    elif phase == "Oath cost":
        if title == 0xB85D1CB3 and lp == 0x0429B056 and (not hit or crc((24, 288, 201, 302)) == 0x3F421158):
            return "Oath reveal"
    elif phase == "Oath reveal":
        if title == 0x5865F895:  # Jurassic World
            return "Oath destination"
    elif (phase == "Oath destination" and title == 0x79EFE1D0 and lp == 0x0429B056 and zone == 0x2CF1AF64
          and crc((33, 232, 43, 241)) == 0x0448C6A7 and crc((68, 362, 187, 383)) == 0x03BEE418):
        # Exclude the cursor on the leftmost card.
        # Six cards and an empty graveyard, or five and Jurassic World in the graveyard.
        state = crc((90, 192, 209, 210)), crc((32, 267, 43, 278)), crc((22, 255, 42, 266))
        if state == ((0x62858EF4, 0x3821DE8D, 0x218E22E0) if hit else (0x3DFE3736, 0x29FE16B3, 0xE5AB5B90)):
            return "Oath done"
    return phase


def hand_cursor(screen):
    # The cyan cursor pulses in red only. Check the center of each top edge.
    selected = [x for x in range(56, 201, 24) if screen.getpixel((x, 356))[1:] == (251, 243)]
    return selected[0] if len(selected) == 1 else None


def check_repeat_samples(first, second, elapsed, repeat):
    # This separates two widely spaced settings, not an exact frame count.
    if repeat == 30:
        expect("first two hand moves", (first, second), (152, 176))
    expect("slow hand repeat", elapsed >= 0.2, repeat == 30)


def hold_hand_arrow(user, hwnd, x, repeat):
    first = None
    with hold_screen(user, hwnd, x, 184):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            time.sleep(0.015)
            image = ImageGrab.grab(window=hwnd)
            cursor = hand_cursor(image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB"))
            if cursor is None:
                continue
            if first is None and cursor != 128:
                first, start = cursor, time.monotonic()
            elif first is not None and cursor != first:
                elapsed = time.monotonic() - start
                check_repeat_samples(first, cursor, elapsed, repeat)
                print(f"Held arrow: {first} to {cursor} after {elapsed:.3f} s")
                return
    raise SystemExit("no second hand move while holding the arrow")


def check_charity_text(crc):
    expect("Graceful Charity name", crc((0, 0, 256, 22)), 0x8B7FA82E)
    expect("two-card English description", crc((96, 24, 256, 110)), 0xFF6586BC)


# The field cursor pulses at a different position after the second discard.
# Sample the four cards to its left, its interior and the card to its right.
CHARITY_HAND = {
    (2, 1): (((46, 364, 210, 382), 0xD748189C),),
    (3, 2): (((46, 364, 210, 382), 0x7D9BAC7A),),
    (3, 1): (
        ((46, 364, 143, 382), 0xC9111439),
        ((150, 363, 178, 379), 0xC4357A0E),
        ((185, 364, 210, 382), 0xE1692BB5),
    ),
}
CHARITY_DECK = {2: 0x6972EC36, 3: 0xBB651E7A}
CHARITY_GRAVEYARD = {1: 0xAC930260, 2: 0x4D10BB48}


# Artwork at native resolution. These crops stay inside the card borders.
CHARITY = 0xF3EF8F24
HELPING_ROBO = 0x5DAC5871
PTERA = 0x6E596541
STAURIKO = 0x9B89941B


def charity_regions(x, cards):
    for card in cards:
        yield (x - 6, 367, x + 6, 380), card
        x += 24


def charity_cards(crc, x, cards):
    return all(crc(rect) == card for rect, card in charity_regions(x, cards))


def check_mixed_discard(crc, remaining):
    # With eight cards Ptera is offscreen. After Robo leaves, the cursor
    # covers part of Stauriko, but its level and the entire row still fit.
    if remaining:
        expect("Ptera selected", FOSSIL_TARGETS.get(crc((0, 0, 180, 18))), "ptera")
        expect("Ptera replaces Robo", charity_cards(crc, 56, [PTERA]), True)
        expect("five spells", charity_cards(crc, 104, [CHARITY] * 5), True)
    else:
        expect("Robo and Stauriko", charity_cards(crc, 56, [HELPING_ROBO, STAURIKO]), True)
    expect("Stauriko at the second visible slot", crc((74, 359, 89, 365)), 0x27FB09F4)


# The field raises the selected card and spreads its neighbors.
RAISED_STAURIKO = 0x2214A61F
RAISED_CHARITY = 0x27126228
MIXED_HAND = {
    "robo-ptera": (*charity_regions(68, [RAISED_STAURIKO]), *charity_regions(96, [CHARITY] * 5)),
    "robo-stauriko": (*charity_regions(64, [PTERA]), *charity_regions(92, [RAISED_CHARITY]),
                      *charity_regions(120, [CHARITY] * 4)),
    "robo": (*charity_regions(52, [PTERA]), *charity_regions(80, [RAISED_STAURIKO]),
             *charity_regions(108, [CHARITY] * 5)),
}


def charity_hand(draw, keep, mixed):
    return MIXED_HAND[mixed] if mixed else CHARITY_HAND[draw, keep]


def check_charity_remaining(crc):
    check_hand_arrows(crc, 3, visible=False)
    expect("one discard remaining", crc((126, 301, 155, 317)), 0x21CC8CF4)
    expect("first discard in Graveyard", crc((224, 313, 235, 323)), 0x7DAC7C8F)
    expect("31 in Deck", crc((219, 338, 238, 356)), CHARITY_DECK[3])


def charity_settled(crc, draw, keep, mixed=None):
    # The spell can reach the Graveyard before or after the hand animation finishes.
    return (crc((82, 173, 172, 184)) == 0x625382AC
            and crc((224, 313, 235, 323)) == CHARITY_GRAVEYARD[draw - keep]
            and all(crc(rect) == value for rect, value in charity_hand(draw, keep, mixed)))


def check_charity_result(crc, draw=2, keep=1, mixed=None):
    for rect, expected in charity_hand(draw, keep, mixed):
        expect("hand after discard", crc(rect), expected)
    expect("spell and discards in Graveyard", crc((224, 313, 235, 323)), CHARITY_GRAVEYARD[draw - keep])
    expect("cards left in Deck", crc((219, 338, 238, 356)), CHARITY_DECK[draw])
    check_hand_arrows(crc, 3, visible=False)


def check_charity_draw(crc, draw, keep=1):
    # The spell leaves a five-card hand. Only the original draw reaches eight.
    check_hand_arrows(crc, 3, visible=draw == 3)
    expect("cards left in Deck", crc((219, 338, 238, 356)), CHARITY_DECK[draw])
    expect("discard count", crc((126, 301, 155, 317)), 0x9055E75D if draw - keep == 2 else 0x21CC8CF4)


def check_sanctity_menu(crc, minimum):
    """Check the second copy after setting the first one to satisfy the field cost."""
    expect("Card of Sanctity", crc((0, 0, 180, 18)), 0xA4A81A7E)
    expect("five in hand", crc((46, 364, 210, 382)), 0xBBAAF8A4)
    expect("34 in Deck", crc((225, 348, 234, 355)), 0x714493FA)
    expect("second action label", crc((132, 302, 198, 316)), 0x3044A616 if minimum == 34 else 0xF3F2666B)
    expect("second action icons", crc((166, 322, 186, 339)), 0x77104A6C if minimum == 34 else 0xEBEA77DD)


def check_free_sanctity(crc):
    expect("none banished", crc((244, 314, 254, 323)), 0x07B7BEB0)
    expect("spell in Graveyard", crc((224, 313, 235, 323)), 0xC0E2E432)
    expect("34 in Deck", crc((225, 348, 234, 355)), 0x714493FA)
    expect("five in hand", crc((46, 364, 210, 382)), 0x21A6B525)


def check_sanctity_result(crc, target):
    expect("five banished", crc((244, 314, 254, 323)), 0x816BDA5A)
    expect("spell in Graveyard", crc((224, 313, 235, 323)), 0xC0E2E432)
    expect("cards left in Deck", crc((225, 348, 234, 355)), 0xF67F2D6E if target == 1 else 0xA623A048)
    # The two-card hand straddles the center. Avoid the pulsing field cursor.
    for x in ((122,) if target == 1 else (110, 134)):
        expect("Sanctity in hand", crc((x, 363, x + 12, 379)), 0xBB4FFE53)


def check_charity_menu(crc, minimum):
    expect("Graceful Charity", crc((0, 0, 180, 18)), 0x3CD9A50B)
    expect("six in hand", crc((46, 364, 210, 382)), 0xD7157294)
    expect("34 in Deck", crc((225, 348, 234, 355)), 0x714493FA)
    # The border pulses. Compare the label and the inside of the action icons.
    expect("action label", crc((144, 302, 210, 316)), 0xD1A39F35 if minimum == 34 else 0xD12DBC0D)
    expect("action icons", crc((178, 322, 198, 339)), 0x0A7DBE1C if minimum == 34 else 0xEBEA77DD)


def check_jurassic_hand(crc, visibility):
    """Wait for Jurrac Iguanon after Jurassic World, then compare both hands."""
    if crc((0, 0, 180, 18)) != 0xCC6D84F7:
        return False
    expect("four cards in Narumi's hand", crc((68, 193, 188, 208)),
           0x59009380 if visibility == "revealed" else 0x81CB2C3D)
    expect("unchanged player hand", crc((68, 362, 187, 383)), 0xC5932C4E)
    expect("34 in Narumi's deck", crc((25, 215, 44, 246)), 0xFEC341C5)
    return True


def check_robo_draw(crc, position):
    expect("return prompt", crc((23, 274, 182, 290)), 0xB04F50E9)
    expect("33 in Deck", crc((219, 338, 238, 356)), 0x0CA5DC22)
    expect("first four spells", crc((46, 364, 164, 382)), 0x22F9F290)
    expect("next card", crc((166, 369, 184, 382)), 0xBD9760F4 if position == "top" else 0xCA86F1C4)


def check_hand_arrows(crc, column, *, visible=True):
    left = column * 8
    right = 240 - left
    expect("left hand arrow", crc((left, 368, left + 16, 384)), 0xDD39664B if visible else 0x82A312E7)
    expect("right hand arrow", crc((right, 368, right + 16, 384)), 0x61C7A7ED if visible else 0x82A312E7)
    expect("opposing hand", crc((68, 193, 188, 208)), 0xF9138231)


def starter_hand(crc, cid):
    # Wait for the fifth card to settle before comparing the first one.
    mirror = cid == 0x20CE  # Jurrac Stauriko in Narumi's loaned deck
    remaining = 0xDDD1530E if mirror else 0x898D6678
    if (crc((0, 0, 180, 18)) != 0x79EFE1D0 or crc((25, 215, 44, 246)) != 0x3F098603
            or crc((211, 327, 234, 356)) != 0xB513F646 or crc((92, 362, 187, 383)) != remaining):
        return False
    expect("Narumi extra deck", crc(EXTRA), EXTRA_CRC[9])
    if mirror:
        expect("player extra deck", crc((35, 350, 44, 359)), 0xB5920098)
    first = {0x2279: 0x1683E972, 0x22BD: 0xD52C79B1, 0x20CE: 0xDBBC2F45}
    expect("starter first card", crc((68, 362, 91, 383)), first[cid])
    return True


def play(root, count, value, first_spell=None, fossil_target=None, ravine_target=None, *, salida=False,
         after_win=None, memory_stars=1, prize_row=None, collect=False, clear_pairs=None, save_next=False,
         fusion_top=None, prefer_dragon=False, reply=None, set_only=False, return_target=False, resume=None,
         hint_display=None, banish_target=False, summon_turn=None, deal_order=None, take_double=False, present_factor=2,
         badge_x=56, art_offset=None,
         marker_column=None, hand_repeat=None, marker_min=None, charity_draw=None, charity_text=False,
         charity_keep=1, robo_return=None, charity_min=None, sanctity_hand=None, sanctity_empty=False,
         starter_card=None, campaign=None, jurassic_hand=None, charity_mixed=None, sanctity_min=None, sanctity_free=False,
         attack=None):
    sanctity_empty = sanctity_empty or sanctity_free
    sanctity = sanctity_free or sanctity_hand is not None or sanctity_min is not None
    duel_row = 1 if salida else 2
    invitation = 0xC101821A if salida else 0xAC0C5A72
    spells = SALIDA_SPELLS if salida else SPELLS
    hand = 0x8467F71F if salida else 0xC5932C4E
    phase, row = "Continue", 0
    stable_top = None
    collapsed_since = None
    replay_retry = None
    selected_spell = None
    pair = 0
    samples = []
    spy = next((kind for kind in resume or () if kind in HINT_SIZES), None)
    hinted = ()
    slots = saved_pairs(resume) if resume else ((0, 1), (3, 4), (5, 6))
    notices = {step[2] for step in STEPS[1:4]}
    last_phase = None

    def inspect(user, hwnd, image):
        nonlocal phase, row, last_phase, selected_spell, pair, replay_retry, stable_top, hinted, collapsed_since
        if collect and phase != last_phase:
            print(f"Memory test: {phase}", flush=True)
            last_phase = phase
        screen = image.crop((0, image.height - HEIGHT * 2, WIDTH, image.height)).convert("RGB")

        def crc(rect):
            return zlib.crc32(screen.crop(rect).tobytes())

        def advance(delay, key="A"):
            time.sleep(delay)
            press(user, hwnd, key, 0.13)

        if deal_order and phase in ("memory stars", "dealt board"):
            centers = tile_centers(crc)
            samples.append((centers[0] == CARD_BACK, centers[-1] == CARD_BACK))

        if phase == "Continue":
            if crc(STEPS[0][1]) == STEPS[0][2]:
                advance(1.5)
                phase = "Story"
        elif phase == "Story":
            if crc(NOTICE) in notices:
                advance(0.7)
            elif crc(STORY) == STEPS[4][2] and crc((55, 197, 196, 211)) == 0x515D3645:
                advance(1.5)
                phase = "shop counter" if salida else "shop return"
                if campaign is not None:
                    phase = "campaign"
                if resume and not hint_display:
                    phase = "walk to counter"
        elif phase == "campaign":
            return campaign(crc, advance)
        elif phase == "walk to counter":
            if at_save_point(screen):
                time.sleep(1.6)
                press(user, hwnd, "Left", 25 / 60)
                time.sleep(0.35)
                press(user, hwnd, "Up", 112 / 60)
                advance(0.6)
                phase = "shop menu"
        elif phase == "shop return":
            if crc(CAPTION) == 0x36E03D51:
                advance(0.6)
                phase = "shop counter"
        elif phase == "shop counter":
            if crc(CAPTION) == 0xB921E3DE:
                advance(0.8)
                phase = "shop menu"
        elif phase == "shop menu":
            if crc(CHOICES) == 0xD63A9E37 and screen.getpixel((60, 250 + 32 * row)) == (0, 113, 154):
                if row < duel_row:
                    advance(0.8, "Down")
                    row += 1
                elif crc((114, 248 + 32 * row, 146, 256 + 32 * row)) == 0xA932DC3E:
                    advance(0.6)
                    phase = "invitation"
        elif phase == "invitation":
            if crc(CAPTION) == invitation:
                if salida:
                    expect("invitation speaker", crc((6, 114, 89, 130)), 0x095C38B9)
                advance(0.6)
                # A fixed starting side bypasses the turn order contest.
                phase = "fixed deal" if first_spell else "turn order"
                if first_spell in OATH_CHECKS:
                    phase = "Oath opening"
                if first_spell in DESIGNATOR_CHECKS:
                    phase = "Designator opening"
                if ravine_target:
                    phase = "Ravine deal"
                if marker_column is not None or charity_draw or robo_return or charity_min or sanctity or attack:
                    phase = "player draw"
                if starter_card is not None:
                    phase = "starter hand"
        elif phase == "starter hand":
            if starter_hand(crc, starter_card):
                return True
        elif phase == "player draw":
            if crc((82, 173, 172, 184)) == 0xDCA782E8 and crc((0, 0, 180, 18)) == 0xFE851551:
                # The phase banner may appear before the Deck accepts a tap.
                time.sleep(2.5 if charity_keep == 2 or robo_return or charity_min or sanctity else 2)
                tap_screen(user, hwnd, 223, 148)
                phase = "Sanctity in hand" if sanctity else "Graceful Charity in hand"
                if attack:
                    phase = "attack setup"
        elif phase == "attack setup":
            return attack(crc, lambda x, y: tap_screen(user, hwnd, x, y))
        elif phase == "Sanctity in hand":
            if crc((82, 173, 172, 184)) == 0x625382AC and crc((0, 0, 180, 18)) == 0xA4A81A7E:
                time.sleep(1.6)
                tap_screen(user, hwnd, 185, 178)
                phase = "first Sanctity menu"
        elif phase == "first Sanctity menu":
            label = crc((144, 302, 210, 316))
            if label in (0xD12DBC0D, 0xD1A39F35):
                expect("first Sanctity action", label, 0xD1A39F35 if sanctity_empty else 0xD12DBC0D)
                expect("34 before cost", crc((225, 348, 234, 355)), 0x714493FA)
                time.sleep(0.7)
                tap_screen(user, hwnd, 176 if sanctity_empty else 188, 139)
                if sanctity_free:
                    phase = "free Sanctity"
                else:
                    phase = "Sanctity refill" if sanctity_empty else "five copies in hand"
        elif phase == "free Sanctity":
            if crc((224, 313, 235, 323)) == 0xC0E2E432 and crc((0, 0, 180, 18)) == 0xFE851551:
                check_free_sanctity(crc)
                return True
        elif phase == "five copies in hand":
            if crc((46, 364, 210, 382)) == 0x21A6B525:
                time.sleep(1.0)
                tap_screen(user, hwnd, 176, 178)
                phase = "second Sanctity menu" if sanctity_min else "activate Sanctity"
        elif phase == "second Sanctity menu":
            if crc((132, 302, 198, 316)) in (0x3044A616, 0xF3F2666B):
                check_sanctity_menu(crc, sanctity_min)
                return True
        elif phase == "activate Sanctity":
            if crc((132, 302, 198, 316)) == 0x3044A616:
                time.sleep(0.7)
                tap_screen(user, hwnd, 164, 139)
                phase = "Sanctity refill"
        elif phase == "Sanctity refill":
            if crc((224, 313, 235, 323)) == 0xC0E2E432 and crc((244, 314, 254, 323)) == 0x816BDA5A:
                time.sleep(1.5)
                phase = "Sanctity result"
        elif phase == "Sanctity result":
            check_sanctity_result(crc, sanctity_hand)
            return True
        elif phase == "Graceful Charity in hand":
            if crc((82, 173, 172, 184)) == 0x625382AC and crc((0, 0, 180, 18)) == 0x3CD9A50B:
                if charity_mixed and not charity_cards(crc, 68, [PTERA, HELPING_ROBO, STAURIKO] + [CHARITY] * 3):
                    return
                time.sleep(1.6)
                tap_screen(user, hwnd, 185, 178)
                phase = "Charity menu" if charity_min else "activate Graceful Charity"
        elif phase == "Charity menu":
            time.sleep(1.0)
            phase = "Charity actions"
        elif phase == "Charity actions":
            check_charity_menu(crc, charity_min)
            return True
        elif phase == "activate Graceful Charity":
            if crc((165, 319, 187, 342)) == 0xC80EE197:
                if marker_min is not None:
                    check_hand_arrows(crc, marker_column, visible=marker_min == 6)
                    print(f"Six cards before activation: arrows {'visible' if marker_min == 6 else 'hidden'}")
                time.sleep(0.7)
                tap_screen(user, hwnd, 176, 139)
                phase = "Charity discard" if charity_draw else "eight cards"
                if robo_return:
                    phase = "Robo return prompt"
        elif phase == "Robo return prompt":
            if crc((23, 274, 182, 290)) == 0xB04F50E9 and crc((46, 364, 210, 382)) == 0x73A2CB59:
                expect("33 in Deck", crc((219, 338, 238, 356)), 0x0CA5DC22)
                time.sleep(0.7)
                tap_screen(user, hwnd, 116, 178)
                phase = "Robo selected"
        elif phase == "Robo selected":
            if crc((0, 0, 180, 18)) == 0x10FC1C2D:
                advance(0.8)  # Dismiss the prompt, then confirm the selected monster.
                advance(3.0)
                phase = "Robo returned"
        elif phase == "Robo returned":
            if crc((46, 364, 210, 382)) == 0x4FD36D50 and crc((224, 313, 235, 323)) == 0x4ADBC6D8:
                expect("34 in Deck", crc((219, 338, 238, 356)), 0xD3E6ECB8)
                advance(1.0)
                phase = "second spell"
        elif phase == "second spell":
            if crc((105, 319, 126, 342)) == 0x901A99A0:
                advance(0.7)
                phase = "Robo next draw"
        elif phase == "Robo next draw":
            if crc((23, 274, 182, 290)) == 0xB04F50E9:
                time.sleep(0.7)
                phase = "Robo result"
        elif phase == "Robo result":
            check_robo_draw(crc, robo_return)
            return True
        elif phase == "Charity discard":
            if crc((23, 274, 182, 290)) == 0x8B60932D and hand_cursor(screen) is not None:
                check_charity_draw(crc, charity_draw, charity_keep)
                if charity_text:
                    check_charity_text(crc)
                elif charity_draw == 2:
                    return True
                if charity_mixed:
                    check_mixed_discard(crc, remaining=False)
                time.sleep(0.65)
                tap_screen(user, hwnd, 56 if charity_mixed else 128, 178)
                phase = "Charity second discard" if charity_draw - charity_keep == 2 else "Charity resolved"
        elif phase == "Charity second discard":
            if (crc((23, 274, 182, 290)) == 0x8B60932D
                    and hand_cursor(screen) == (56 if charity_mixed else 128)
                    and crc((126, 301, 155, 317)) == 0x21CC8CF4):
                check_charity_remaining(crc)
                if charity_mixed:
                    check_mixed_discard(crc, remaining=True)
                x = {None: 152, "robo-ptera": 56, "robo-stauriko": 80}[charity_mixed]
                tap_screen(user, hwnd, x, 178)
                phase = "Charity resolved"
        elif phase == "Charity resolved":
            if charity_settled(crc, charity_draw, charity_keep, charity_mixed):
                check_charity_result(crc, charity_draw, charity_keep, charity_mixed)
                return True
        elif phase in ("eight cards", "scroll hand"):
            if crc((23, 274, 182, 290)) != 0x8B60932D:
                return
            selected = hand_cursor(screen)
            if phase == "eight cards" and selected == 128:
                check_hand_arrows(crc, marker_column)
                time.sleep(0.6)
                # Four pixels inside the outer edge, beyond the old hit box at column two.
                x = 252 - 8 * marker_column
                if hand_repeat:
                    hold_hand_arrow(user, hwnd, x, hand_repeat)
                    time.sleep(0.25)
                else:
                    tap_screen(user, hwnd, x, 184)
                phase = "scroll hand"
            elif phase == "scroll hand" and selected not in (None, 128):
                if hand_repeat == 30:
                    expect("cursor after release", selected, 176)
                check_hand_arrows(crc, marker_column)
                return True
        elif phase.startswith("Designator "):
            phase = designator_step(phase, crc, first_spell == "designator-hit", first_spell == "designator-keep",
                                    first_spell == "designator-blocked")
            if phase == "Designator done":
                return True
        elif phase.startswith("Oath "):
            phase = oath_step(phase, crc, first_spell == "oath-hit")
            if phase == "Oath done":
                return True
        elif phase == "Ravine deal":
            if (crc((0, 0, 180, 18)) == 0x79EFE1D0 and crc((25, 215, 44, 246)) == 0x3F098603
                    and crc((68, 362, 187, 383)) == 0x6B717B03):
                expect("opponent extra deck", crc(EXTRA), EXTRA_CRC[count])
                phase = "Ravine activation"
        elif phase == "Ravine activation":
            if (crc((0, 0, 180, 18)) == 0xB04CC689 and crc((25, 215, 44, 246)) == 0xFEC341C5
                    and crc((82, 173, 172, 184)) == 0x625382AC):
                phase = "Ravine send" if ravine_target == "graveyard" else "Ravine reveal"
        elif phase == "Ravine send":
            # "Send 1 designated card to the Graveyard from your Deck."
            if crc((23, 275, 232, 315)) == 0xA026F4F9:
                phase = "Ravine graveyard"
        elif phase == "Ravine graveyard":
            if crc((33, 232, 43, 241)) == 0x0448C6A7 and crc((32, 267, 43, 278)) == 0x62ACA77D:
                expect("player hand", crc((68, 362, 187, 383)), 0x6B717B03)
                return True
        elif phase == "Ravine reveal":
            # A Darkspear also goes to the graveyard. Wait for 33 left in the deck.
            title = RAVINE_TARGETS.get(crc((0, 0, 180, 18)))
            if title and crc((33, 232, 43, 241)) == 0x0448C6A7:
                expect("Dragon Ravine reveal", title, ravine_target)
                expect("player hand", crc((68, 362, 187, 383)), 0x6B717B03)
                return True
        elif phase == "fixed deal":
            # Both piles at 35, five visible cards from seed 201 (Salida) or 44967 (Narumi).
            opponent = 0xFF793AE1 if salida else 0x79EFE1D0
            if (crc((0, 0, 180, 18)) == opponent and crc((25, 215, 44, 246)) == 0x3F098603
                    and crc((211, 327, 234, 356)) == 0xB513F646 and crc((68, 362, 187, 383)) == hand):
                expect("opponent extra deck", crc(EXTRA), EXTRA_CRC[count])
                phase = "first main phase"
        elif phase == "first main phase":
            # Draw to 34, Main Phase 1, Verdant Sanctuary or Worm Bait selected.
            selected = 0xD2780957 if salida else 0x7B7BEABF
            if (crc((25, 215, 44, 246)) == 0xFEC341C5 and crc((82, 173, 172, 184)) == 0x625382AC
                    and crc((0, 0, 180, 18)) == selected):
                phase = "spell announcement"
        elif phase == "Salida activation":
            # Future Fusion immediately reveals the fusion monster instead of repeating its own title.
            revealed = JOKER if first_spell == "fusion" else "Reinforcement of the Army"
            if prefer_dragon:
                revealed = DRAGON_KNIGHT
            title = SALIDA_TITLES.get(crc((0, 0, 180, 18)))
            if title:
                expect("card after Salida's announcement", title, revealed)
                expect("unchanged player hand", crc((68, 362, 187, 383)), hand)
                if not (fusion_top or prefer_dragon):
                    return True
                phase = "fusion materials"
        elif phase == "fusion materials":
            # The counters can settle before the final material lands.
            deck, grave = (0x4BCC780D, 0x4600D92A) if prefer_dragon else (0x5A937222, 0x4557FE7D)
            tops = {0x45B3F03D: "queen", 0xD5A76647: "king", 0xE2344481: "pitch-dark"}
            top = tops.get(crc((22, 255, 42, 266)))
            if not top or crc((33, 232, 43, 241)) != deck or crc((38, 271, 41, 276)) != grave:
                stable_top = None
            elif stable_top is None or stable_top[0] != top:
                stable_top = (top, time.monotonic())
            elif time.monotonic() - stable_top[1] >= 0.5:
                expect("top of Salida's graveyard", top, "pitch-dark" if prefer_dragon else fusion_top)
                expect("unchanged player hand", crc((68, 362, 187, 383)), hand)
                if not (reply or summon_turn):
                    return True
                phase = "second turn draw"
        elif phase in ("second turn draw", "turn 4 draw"):
            if (crc((0, 0, 180, 18)) == 0xFE851551 and crc((82, 173, 172, 184)) == 0xDCA782E8
                    and (phase == "second turn draw" or crc((179, 160, 188, 171)) == 0xFFEBBF32)):
                # The Draw Phase banner can appear before the deck accepts a tap.
                time.sleep(2.4 if summon_turn else 1.7)
                tap_screen(user, hwnd, 223, 148)
                phase = "turn 2 main phase" if phase == "second turn draw" else "turn 4 main phase"
        elif phase in ("turn 2 main phase", "turn 4 main phase"):
            if crc((0, 0, 180, 18)) == 0xB033419F and crc((82, 173, 172, 184)) == 0x625382AC:
                time.sleep(1.4)
                if not summon_turn:
                    tap_screen(user, hwnd, 185, 178)
                    phase = "drawn spell"
                elif phase == "turn 2 main phase":
                    expect("Future Fusion in the middle zone", crc((117, 217, 138, 242)), 0x7DECBE08)
                    expect("three cards before passing", crc((224, 236, 234, 244)), 0x28ECADD0)
                    tap_screen(user, hwnd, 238, 96)
                    phase = "turn 3 main phase" if summon_turn == 5 else "fusion placement"
                else:
                    expect("Future Fusion with one counter", crc((117, 217, 138, 242)), 0x78095B63)
                    tap_screen(user, hwnd, 238, 96)
                    phase = "discard seventh card"
        elif phase == "turn 3 main phase":
            if crc((179, 160, 188, 171)) == 0x0681B602 and crc((82, 173, 172, 184)) == 0x625382AC:
                expect("three cards after the first Standby Phase", crc((224, 236, 234, 244)), 0x28ECADD0)
                phase = "turn 4 draw"
        elif phase == "discard seventh card":
            if crc((23, 274, 182, 290)) == 0x8B60932D:
                time.sleep(0.9)
                tap_screen(user, hwnd, 201, 179)
                phase = "fusion placement"
        elif phase == "fusion placement":
            if fusion_standby(crc, summon_turn, prefer_dragon):
                phase = "fusion on the field"
        elif phase == "fusion on the field":
            if fusion_on_field(crc, summon_turn, prefer_dragon):
                return True
        elif phase == "drawn spell":
            title = 0xD9C1731A if reply == TYPHOON else 0xE25328D0
            check_icon = set_only or return_target or banish_target
            icon = crc((165, 319, 187, 342))
            if check_icon and crc((0, 0, 180, 18)) == title and icon == 0xC596AAE4:
                # The first touch can select the card without opening its action menu.
                if collapsed_since is None:
                    collapsed_since = time.monotonic()
                elif time.monotonic() - collapsed_since > 1:
                    tap_screen(user, hwnd, 185, 178)
                    collapsed_since = None
                return
            collapsed_since = None
            if crc((0, 0, 180, 18)) == title and (not check_icon or icon == 0xB0704F54):
                expect("three cards in Salida's hand", crc((68, 193, 188, 208)), 0x21FBD678)
                expect("Future Fusion in the middle zone", crc((117, 217, 138, 242)), 0x7DECBE08)
                time.sleep(1.2 if check_icon else 0.9)
                tap_screen(user, hwnd, 176, 139)
                phase = "select opposing spell" if reply == TYPHOON else "return to hand"
        elif phase == "select opposing spell":
            if crc((23, 274, 182, 290)) == 0x53B46923:
                tap_screen(user, hwnd, 126, 113)
                time.sleep(0.65)
                tap_screen(user, hwnd, 128, 37)
                if banish_target:
                    phase = "banish selected spell"
                elif return_target:
                    phase = "return selected spell"
                else:
                    phase = "rejected face-up spell" if set_only else "fifth card in graveyard"
        elif phase == "banish selected spell":
            if crc((214, 305, 232, 318)) == 0xBE75D8E3 and crc((68, 193, 188, 208)) == 0x21FBD678:
                time.sleep(0.7)
                tap_screen(user, hwnd, 9, 73)
                phase = "Future Fusion banished"
        elif phase == "Future Fusion banished":
            if crc((0, 0, 180, 18)) == 0x25079988 and crc((117, 217, 138, 242)) == 0xE08D54A9:
                expect("banished Future Fusion thumbnail", crc((0, 256, 12, 271)), 0x51DD93B2)
                expect("set card still present", crc((81, 218, 108, 243)), 0xAB99787C)
                expect("opposing graveyard", crc((38, 271, 41, 276)), 0xF37D2B30)
                expect("three cards in hand", crc((68, 193, 188, 208)), 0x21FBD678)
                return True
        elif phase == "return selected spell":
            if crc((214, 305, 232, 318)) == 0xBE75D8E3 and crc((68, 193, 188, 208)) == 0x81CB2C3D:
                # Move the cursor off the empty zone before comparing both cards.
                time.sleep(0.7)
                tap_screen(user, hwnd, 32, 70)
                phase = "check remaining set card"
        elif phase == "check remaining set card":
            if crc((117, 217, 138, 242)) == 0xE08D54A9:
                expect("set card still present", crc((81, 218, 108, 243)), 0xAB99787C)
                expect("opposing graveyard", crc((38, 271, 41, 276)), 0xF37D2B30)
                expect("four cards in hand", crc((68, 193, 188, 208)), 0x81CB2C3D)
                return True
        elif phase == "rejected face-up spell":
            if crc((0, 0, 180, 18)) == 0x25079988:
                time.sleep(1)
                tap_screen(user, hwnd, 95, 37)
                phase = "fifth card in graveyard"
        elif phase == "fifth card in graveyard":
            if crc((38, 271, 41, 276)) == 0xCB545F8D and crc((214, 305, 232, 318)) == 0xBE75D8E3:
                time.sleep(0.7)
                tap_screen(user, hwnd, 32, 70)
                phase = "Sakuretsu Armor in graveyard" if set_only else "Future Fusion in graveyard"
        elif phase == "Sakuretsu Armor in graveyard":
            if crc((0, 0, 180, 18)) == 0x6EE36B28 and crc((22, 255, 42, 266)) == 0xAE23B392:
                expect("empty set zone", crc((81, 218, 108, 243)), 0x6DC8AAF2)
                expect("Future Fusion still active", crc((117, 217, 138, 242)), 0x7DECBE08)
                return True
        elif phase == "Future Fusion in graveyard":
            if crc((0, 0, 180, 18)) == 0x25079988 and crc((22, 255, 42, 266)) == 0x38654A3E:
                return True
        elif phase == "return to hand":
            # Both back-row cards leave play. The graveyard stays at four cards.
            if crc((214, 305, 232, 318)) == 0x227203E8 and crc((68, 193, 188, 208)) == 0xF9138231:
                expect("empty set zone", crc((81, 218, 108, 243)), 0x6DC8AAF2)
                expect("empty middle zone", crc((117, 217, 138, 242)), 0xE08D54A9)
                expect("opposing graveyard", crc((38, 271, 41, 276)), 0xF37D2B30)
                return True
        elif phase in ("spell announcement", "first spell"):
            # The card title can flash before the announcement. Reject a wrong
            # title immediately, then require it after the first announcement.
            title = spells.get(crc((0, 0, 180, 18)))
            if title:
                expect("first spell", title, first_spell)
                selected_spell = title
                if phase == "first spell":
                    expect("unchanged player hand", crc((68, 362, 187, 383)), hand)
                    if jurassic_hand:
                        phase = "Jurassic hand"
                        return
                    if not fossil_target:
                        return True
                    phase = "revealed monster"
                    return
            announcement = 0x56D5D6D6 if salida else 0x593ABF92
            if crc((63, 120, 199, 147)) == announcement:
                if salida:
                    expect("selected spell before announcement", selected_spell, first_spell)
                    phase = "Salida activation"
                else:
                    phase = "first spell"
        elif phase == "Jurassic hand":
            if check_jurassic_hand(crc, jurassic_hand):
                return True
        elif phase == "revealed monster":
            title = crc((0, 0, 180, 18))
            if title in FOSSIL_TARGETS:
                expect("Fossil Dig reveal", FOSSIL_TARGETS[title], fossil_target)
                phase = "six cards after search"
            elif title == 0x79EFE1D0 or SPELLS.get(title) == "jurassic":
                raise SystemExit("missed the Fossil Dig reveal")
        elif phase == "six cards after search":
            # Narumi's portrait returns and the sixth card turns face down.
            if (crc((0, 0, 180, 18)) == 0x79EFE1D0 and crc((56, 192, 200, 208)) == 0x2876F502
                    and crc((33, 232, 43, 241)) == 0x0448C6A7):
                expect("player hand after search", crc((68, 362, 187, 383)), 0xC5932C4E)
                return True
        elif phase == "turn order":
            # Let the turn order contest time out without sending any inputs.
            if salida and crc((86, 43, 199, 71)) == 0xE0E56A21:
                # Salida Noula and Picture Musketeers. Read the digits separately.
                digits = tuple(crc((x, 77, x + 6, 84)) for x in (87, 94, 101, 108))
                expect("Salida trophy value 1240", digits, (0x31766F72, 0xD5523776, 0xCAE294D4, 0x3218D092))
                phase = "win" if after_win else "duel field"
            elif not salida and crc((86, 43, 173, 71)) == 0xC1FA9A0A:
                # Read four seven-pixel digits beside the trophy, independently
                # of the name and deck label used to identify this screen.
                digits = {0x0E3755A3: "1", 0xACC19CDF: "3", 0x3218D092: "0"}
                shown = "".join(digits.get(crc((x, 77, x + 6, 84)), "?") for x in (87, 94, 101, 108))
                expect("Narumi trophy value", shown, str(value))
                phase = "duel field"
        elif phase == "win":
            if crc((40, 260, 216, 314)) == 0x92233A25:  # YOU WIN
                phase = "result"
        elif phase == "result":
            if crc((94, 193, 166, 205)) == 0xBAB27389:
                advance(0.5)
            elif crc((10, 261, 218, 276)) == 0x7A9C8866 and crc((155, 287, 199, 314)) == 0xC4336E89:
                advance(0.5)  # No replay.
                replay_retry = time.monotonic() + 2.0
                phase = "reward"
        elif phase == "reward":
            if crc((10, 135, 124, 151)) == 0xC436D6B9:
                expect("memory game", after_win, "memory")
                expect("memory opponent", crc((133, 1, 232, 16)), 0x4865A63A)
                phase = "memory stars"
            elif (replay_retry is not None and time.monotonic() >= replay_retry
                  and crc((10, 261, 218, 276)) == 0x7A9C8866 and crc((155, 287, 199, 314)) == 0xC4336E89):
                # A press during the transition can leave the No prompt open.
                advance(0.5)
                replay_retry = None
            elif crc((6, 114, 89, 130)) == 0x095C38B9 and crc(CAPTION) in (0x27E64354, 0xE7A30F81):
                expect("direct return", after_win, "shop" if crc(CAPTION) == 0x27E64354 else "reply")
                advance(0.6)
                phase = "back at counter"
        elif phase == "memory stars":
            # The caption appears before the level sprites. Wait for the first lit star.
            if crc((22, 206, 33, 218)) == 0xFC0C105C:
                # Five identical star slots, spaced 16 pixels apart on the touch screen.
                stars = [crc((x, 206, x + 11, 218)) for x in range(22, 96, 16)]
                expect("memory stars", stars, [0xFC0C105C] * memory_stars + [0x8FEFD83C] * (5 - memory_stars))
                if prize_row is not None:
                    rows = [crc((133, y, 233, y + 10)) for y in range(34, 116, 16)]
                    # The fourth name scrolls. Wait for its leading characters to return.
                    if rows[3] != prize_row:
                        return
                    expect("six prize names", rows, [0x1FEB6DF9, 0x7B457BD0, 0x0C414815,
                                                     prize_row, 0x854ADC48, 0x893EAD79])
                if not collect:
                    return True
                phase = "resumed sheet" if resume else "dealt board"
        elif phase == "resumed sheet":
            centers = tile_centers(crc)
            if centers == (EMPTY_CENTER, *([CARD_BACK] * 8)) and crc((10, 357, 101, 374)) == 0xA76955BA:
                time.sleep(1.45)
                if spy:
                    tap_tile(user, hwnd, resume.index(spy))
                    phase = "hint faces"
                else:
                    tap_tile(user, hwnd, slots[pair][0])
                    phase = "present card"
        elif phase == "hint faces":
            centers = tile_centers(crc)
            changed = visible_hints(centers, resume)
            if changed and crc(CAPTION) == HINT_CAPTIONS[spy]:
                hinted = changed
                samples.append(tuple(centers[i] for i in hinted))
                kinds = tuple(resume[i] for i in changed)
                print(f"Memory test: Spy tile {spy}, slots {changed}, kinds {kinds}", flush=True)
                phase = "hidden again"
        elif phase == "hidden again":
            centers = tile_centers(crc)
            active = tuple(i for i in hint_candidates(resume) if centers[i] != CARD_BACK)
            if not active:
                expect("three pairs after hints", crc((10, 357, 101, 374)), 0xA76955BA)
                if hint_display:
                    check_hint_samples(samples, hint_display, HINT_SIZES[spy])
                    return True
                time.sleep(2.0)
                tap_tile(user, hwnd, slots[pair][0])
                phase = "present card"
            else:
                expect("only the chosen slots change", active, hinted)
                if hint_display:
                    samples.append(tuple(centers[i] for i in hinted))
        elif phase == "dealt board":
            if crc((126, 220, 246, 378)) == 0x02CCF402 and crc((10, 357, 101, 374)) == 0xA76955BA:
                if deal_order:
                    check_deal_order(samples, deal_order)
                time.sleep(1.45)
                tap_tile(user, hwnd, slots[pair][0])
                phase = "present card"
        elif phase == "present card":
            if crc(CAPTION) == 0xDD2FE3A5 and (art_offset is None or prize_art_visible(crc, art_offset)):
                time.sleep(1.0)
                tap_tile(user, hwnd, slots[pair][1])
                phase = "matched prize"
        elif phase == "matched prize":
            captions = None if resume else (PRIZE_CAPTIONS[prize_row], 0x3B64BE2C, 0xA3E30035)
            remaining = (0x44E8A134, 0x051554B5, 0xE8E1F31A)
            if crc((10, 357, 101, 374)) == remaining[pair] and (resume or crc(CAPTION) == captions[pair]):
                pair += 1
                if clear_pairs == pair:
                    phase = "sheet clear"
                elif clear_pairs:
                    time.sleep(1.0)
                    tap_tile(user, hwnd, slots[pair][0])
                    phase = "present card"
                else:
                    time.sleep(1.0)
                    tap_tile(user, hwnd, 7 if take_double else 2)
                    phase = "double reward" if take_double else "surrender card"
        elif phase == "double reward":
            if present_visible(crc, present_factor, badge_x):
                expect("two pairs after the reward tile", crc((10, 357, 101, 374)), 0x44E8A134)
                time.sleep(1.0)
                tap_tile(user, hwnd, 2)
                phase = "surrender card"
        elif phase == "sheet clear":
            if crc(CAPTION) == 0x26E1913E:
                if resume and not save_next:
                    return True
                phase = "new sheet"
        elif phase == "new sheet":
            # The counter resets before the nine card backs have all arrived.
            if crc((126, 220, 246, 378)) == 0x02CCF402 and crc((10, 357, 101, 374)) == 0xA76955BA:
                if not save_next:
                    return True
                time.sleep(1.45)
                tap_tile(user, hwnd, 0)
                phase = "surrender card"
        elif phase == "surrender card":
            if crc(CAPTION) == 0xBCE1A6B3:
                phase = "Salida after prize" if save_next else "prize delivery"
        elif phase == "prize delivery":
            if crc(CAPTION) == 0xC2DE6FFD:
                phase = "Salida after prize"
        elif phase == "Salida after prize":
            if crc((6, 114, 89, 130)) == 0x095C38B9 and crc(CAPTION) == 0x27E64354:
                advance(0.6)
                phase = "field after prize"
        elif phase == "field after prize":
            if crc(RADAR) == 0x214D3769:
                # The capped run starts facing the counter. Step away before turning.
                time.sleep(1.6)
                for key, frames in (("Down", 18), ("Right", 25), ("Down", 94)):
                    press(user, hwnd, key, frames / 60)
                    time.sleep(0.3)
                advance(0.4)
                phase = "confirm field save"
        elif phase == "confirm field save":
            if crc(YES) == 0x9DE305A1 and crc((43, 198, 193, 210)) == 0xCDD14662:
                advance(0.8)
                phase = "saved prize"
        elif phase == "saved prize":
            if crc(STEPS[-1][1]) == STEPS[-1][2]:
                time.sleep(0.6)
                return True
        elif phase == "back at counter":
            if crc(CAPTION) == 0xB921E3DE:
                advance(0.8)
                phase = "next interaction"
        elif phase == "next interaction":
            if crc(CHOICES) == 0xD63A9E37 and screen.getpixel((60, 250)) == (0, 113, 154):
                advance(0.6, "Down")
                phase = "next duel"
        elif phase == "next duel":
            if screen.getpixel((60, 282)) == (0, 113, 154) and crc((114, 280, 146, 288)) == 0xA932DC3E:
                return True
        elif phase == "duel field":
            # Turn 1 after both opening hands. Also allow the opponent's first draw.
            piles = crc((25, 215, 44, 246)), crc((211, 327, 234, 356))
            if crc((176, 159, 192, 173)) == 0x18E6AF73 and piles in (
                (0x3F098603, 0xB513F646), (0xFEC341C5, 0xB513F646),
            ):
                expect("opponent extra deck", crc(EXTRA), EXTRA_CRC[count])
                return True

    timeout = 270 if collect or attack else 220 if after_win or reply or summon_turn else 155
    if not run_window(root, timeout, inspect):
        if campaign is not None:
            raise SystemExit(f"timeout waiting for {phase} in the campaign check")
        raise SystemExit(f"timeout waiting for {phase} with {count} extra cards")


@contextmanager
def duel_session(emulator, rom, save, *, limit_fps=True):
    with tempfile.TemporaryDirectory(prefix="byyp-shop-") as tmp:
        root = Path(tmp)
        shutil.copyfile(emulator, root / "melonDS.exe")
        shutil.copyfile(rom, root / "test.nds")
        keyboard = "".join(f"{button} = {key}\n" for button, (key, _) in KEYS.items())
        (root / "melonDS.toml").write_text(
            f"LimitFPS = {str(limit_fps).lower()}\n[Instance0]\n[Instance0.Keyboard]\n{keyboard}"
            f"[Instance0.Firmware]\nLanguage = {FIRMWARE.index('EN')}\n", encoding="ascii",
        )
        (root / "test.sav").write_bytes(save)
        yield root


def check(emulator, link, rom, save, count, value, first_spell=None, fossil_target=None, ravine_target=None, *,
          salida=False, after_win=None, memory_stars=1, prize_row=None, board=None, multiplier=1, clear_pairs=None, save_next=False,
          fusion_top=None, prefer_dragon=False, reply=None, set_only=False, return_target=False, resume_next=None,
          hint_display=None, banish_target=False, summon_turn=None, deal_order=None, save_resumed=False, hint_count=3,
          double_factor=None, present_factor=2, badge_x=56, art_offset=None,
          marker_column=None, hand_repeat=None, marker_min=None, charity_draw=None, charity_text=False,
          charity_keep=1, robo_return=None, charity_min=None, sanctity_hand=None, sanctity_empty=False,
          starter_card=None, jurassic_hand=None, charity_mixed=None, sanctity_min=None, sanctity_free=False):
    with duel_session(emulator, rom, save, limit_fps=not after_win or board is not None) as root:
        play(root, count, value, first_spell, fossil_target, ravine_target, salida=salida,
             after_win=after_win, memory_stars=memory_stars, prize_row=prize_row, collect=board is not None,
             clear_pairs=clear_pairs, save_next=save_next, fusion_top=fusion_top, prefer_dragon=prefer_dragon,
             reply=reply, set_only=set_only, return_target=return_target, summon_turn=summon_turn, deal_order=deal_order,
             resume=struct.unpack_from("<9H", board, 8) if hint_display else None, hint_display=hint_display,
             banish_target=banish_target, take_double=double_factor is not None, present_factor=present_factor,
             badge_x=badge_x, art_offset=art_offset,
             marker_column=marker_column, hand_repeat=hand_repeat, marker_min=marker_min, charity_draw=charity_draw,
             charity_text=charity_text, charity_keep=charity_keep, robo_return=robo_return, charity_min=charity_min,
             sanctity_hand=sanctity_hand, sanctity_empty=sanctity_empty, starter_card=starter_card,
             jurassic_hand=jurassic_hand, charity_mixed=charity_mixed, sanctity_min=sanctity_min,
             sanctity_free=sanctity_free)
        if starter_card is not None:
            print(f"{link} melonDS OK: Narumi, 35 cards in both decks, first card 0x{starter_card:04X} and four remaining cards")
            return
        if sanctity_free:
            print(f"{link} melonDS OK: Card of Sanctity, none banished, five in hand, 34 in Deck, one in Graveyard")
            return
        if sanctity_min:
            actions = "Activate and Set" if sanctity_min == 34 else "Set only"
            print(f"{link} melonDS OK: second Card of Sanctity with 34 in Deck, {actions}")
            return
        if sanctity_hand:
            print("Activated from an empty field" if sanctity_empty else "Set a copy before activation")
            print(f"{link} melonDS OK: Card of Sanctity, five banished, {sanctity_hand} in hand, "
                  f"{34 - sanctity_hand} in Deck")
            return
        if charity_min:
            actions = "Activate and Set" if charity_min == 34 else "Set only"
            print(f"{link} melonDS OK: Graceful Charity with 34 in Deck, {actions}")
            return
        if robo_return:
            print(f"{link} melonDS OK: Helping Robo test, return to {robo_return} and draw again")
            return
        if charity_draw:
            if charity_mixed:
                print(f"{link} melonDS OK: Charity discarded {charity_mixed}, 31 in Deck, "
                      f"{5 + charity_keep} in hand, {4 - charity_keep} in Graveyard")
            elif charity_text:
                print(f"{rom} melonDS OK: English Charity text, 6 in hand, 32 in Deck, 2 in Graveyard")
            elif charity_keep == 2:
                print(f"{link} melonDS OK: Charity draws 3, discards 1, 7 in hand, 31 in Deck, 2 in Graveyard")
            elif charity_draw == 3:
                print(f"{link} melonDS OK: Charity draws 3, discards 2, 6 in hand, 31 in Deck, 3 in Graveyard")
            else:
                print(f"{link} melonDS OK: Graceful Charity draws 2, one discard requested")
            return
        if marker_column is not None:
            print(f"{link} melonDS OK: Graceful Charity, hand arrows at inset {marker_column}, cursor moved")
            return
        if hint_display:
            print(f"{link} melonDS OK: Salida Noula, {hint_display} display, {hint_count} hinted tile(s) hidden again")
            return
        if save_next:
            sheet = verify_collection(link, (root / "test.sav").read_bytes(), board,
                                      next_sheet=clear_pairs, resume_next=resume_next, hint_count=hint_count)
            if resume_next:
                # A second emulator process reads the same unmodified cartridge.
                print(f"Memory test: saved kinds {sheet.kinds}, prizes {sheet.prizes}", flush=True)
                play(root, count, value, salida=True, after_win="memory", collect=True,
                     clear_pairs=3, resume=sheet.kinds, save_next=save_resumed)
                if save_resumed:
                    verify_collection(link, (root / "test.sav").read_bytes(), board,
                                      next_sheet=3, resume_next=resume_next, previous=sheet,
                                      hint_count=hint_count)
        elif board is not None and not clear_pairs:
            copies = verify_collection(link, (root / "test.sav").read_bytes(), board, multiplier,
                                       double_factor=double_factor)
    if after_win:
        detail = f", stars {memory_stars}" if after_win == "memory" else ""
        if prize_row is not None:
            detail += ", six known prizes"
        if clear_pairs:
            detail += f", cleared after {clear_pairs} pairs, next sheet dealt"
            if save_next:
                detail += ", saved surrender and clear 100"
                if resume_next:
                    detail += ", second win and saved sheet cleared"
                    if save_resumed:
                        detail += ", second payout reloaded at clear 101"
        elif board is not None:
            detail += f", saved CID {struct.unpack_from('<H', board, 2)[0]} x{copies}"
        print(f"{link} melonDS OK: Salida Noula, opening win, no replay, route {after_win}{detail}", flush=True)
        return
    if ravine_target:
        result = "send to graveyard, pile 2" if ravine_target == "graveyard" else f"revealed {ravine_target}"
        print(f"{link} melonDS OK: Dragon Ravine, {result}, deck 33", flush=True)
        return
    if first_spell:
        result = f", revealed {fossil_target}, deck 33 and six cards" if fossil_target else ""
        if jurassic_hand:
            result = f", four {jurassic_hand} cards after summoning Jurrac Iguanon"
        elif first_spell in DESIGNATOR_CHECKS:
            result = {
                "designator-hit": ", player loses Swarm of Locusts",
                "designator-miss": ", Narumi loses a card",
                "designator-keep": ", both hands retain five cards",
                "designator-blocked": ", Jurrac Velo summoned with empty Graveyard",
            }[first_spell]
        elif first_spell in OATH_CHECKS:
            destination = "hand" if first_spell == "oath-hit" else "graveyard"
            result = f", LP 7500, deck 33, Jurassic World to {destination}"
        elif summon_turn:
            monster = DRAGON_KNIGHT if prefer_dragon else JOKER
            passed = "skipped Typhoon" if reply else "passed"
            result = f", {passed}, {monster} on turn {summon_turn}, two cards left in Extra Deck"
        elif prefer_dragon:
            result = ", Dark Blade the Dragon Knight, deck 32, graveyard 2, top Pitch-Dark Dragon"
        elif banish_target:
            result = ", turn 2 Typhoon banished Future Fusion and left the set card in play"
        elif return_target:
            result = ", turn 2 Typhoon returned Future Fusion and left the set card in play"
        elif set_only:
            result = ", turn 2 Typhoon destroyed Sakuretsu Armor, Future Fusion stayed on the field"
        elif reply:
            result = ", turn 2 " + ("Typhoon destroyed Future Fusion" if reply == TYPHOON
                                    else "Giant Trunade cleared the spell zones")
        elif fusion_top:
            result = f", deck 31, graveyard 3, top {fusion_top}"
        name = "Salida Noula" if salida else "Narumi"
        print(f"{link} melonDS OK: {name} from car01, fixed hand, first spell {first_spell}{result}", flush=True)
        return
    name = "Salida Noula" if salida else "Narumi"
    print(f"{link} melonDS OK: {name} from car01, turn 1 after both hands, {count} opposing extra cards, "
          f"trophy value {value}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path)
    parser.add_argument("link", type=Path)
    parser.add_argument("--robo-return", choices=("top", "bottom"),
                        help="check the player-first Helping Robo test with seed 42 and a spell trigger")
    parser.add_argument("--sanctity-free", action="store_true",
                        help="activate Card of Sanctity from the hand without banishing any cards")
    parser.add_argument("--sanctity-min", type=int, choices=(34, 35),
                        help="check the second Card of Sanctity menu with 34 left and a required field card")
    parser.add_argument("--sanctity-empty", action="store_true",
                        help="activate Card of Sanctity directly from the opening hand with an empty field")
    parser.add_argument("--sanctity-hand", type=int, choices=(1, 2),
                        help="check the Card of Sanctity refill with the player going first")
    parser.add_argument("--charity-mixed", choices=MIXED_HAND,
                        help="check the named discards with player first and seed 42 (robo alone requires keep 2)")
    parser.add_argument("--charity-min", type=int, choices=(34, 35),
                        help="check the Graceful Charity action menu with 34 cards left and this minimum")
    parser.add_argument("--charity-draw", type=int, choices=(2, 3),
                        help="check the discard prompt and play through the three-card draw against Narumi")
    parser.add_argument("--charity-keep", type=int, choices=(2,), help="keep two of the three draws and play through one discard")
    parser.add_argument("--charity-rom", type=Path, help="also check the English two-card description in this PAC ROM")
    parser.add_argument("--marker-min", type=int, choices=(6, 8),
                        help="also check arrow visibility at six cards with --marker-column")
    parser.add_argument("--hand-repeat", type=int, choices=(2, 30),
                        help="hold the arrow and distinguish quick and slow repeats with --marker-column")
    parser.add_argument("--marker-column", type=int, choices=(2, 3),
                        help="check the hand arrows with the player going first against Narumi")
    parser.add_argument("--after-win", choices=("memory", "shop", "reply"), help="win against Salida with a five-card test deck")
    parser.add_argument("--multiplier", type=int, choices=range(1, 10), help="expected base reward with --collect")
    parser.add_argument("--deal-order", choices=("forward", "reverse"), help="check the first corner during --collect")
    badge = parser.add_mutually_exclusive_group()
    badge.add_argument("--triple-rom", type=Path, help="PAC ROM with the x3 badge and English and Spanish captions")
    badge.add_argument("--quadruple-rom", type=Path, help="PAC ROM with the x4 badge and English and Spanish captions")
    special = parser.add_mutually_exclusive_group()
    special.add_argument("--double-factor", type=int, choices=range(1, 10),
                         help="take the Present 2x Card after matching a pair with --collect")
    parser.add_argument("--art-offset", type=int, choices=(0, 4), help="check the first prize's horizontal offset")
    parser.add_argument("--badge-x", type=int, choices=(56, 64), help="expected center of the collected reward badge")
    special.add_argument("--skip-double", action="store_true", help="leave the same Present 2x Card untouched with --collect")
    play_board = parser.add_mutually_exclusive_group()
    play_board.add_argument("--hint-display", choices=("blink", "steady"), help="sample a prepared hint after one win")
    play_board.add_argument("--collect", action="store_true", help="also play a pair and verify the saved prize")
    play_board.add_argument("--clear-pairs", type=int, choices=(2, 3), help="match N pairs and verify a new sheet")
    parser.add_argument("--save-next", action="store_true", help="start at 99 clears and save after top-left surrender")
    parser.add_argument("--save-resumed", action="store_true", help="save and reload the second payout with --resume-next")
    parser.add_argument("--hint-count", type=int, choices=(1, 3), help="Spy tile size for --hint-display or --resume-next hint (default 3)")
    parser.add_argument("--resume-next", choices=("pairs", "hint"), help="win again and play the saved sheet")
    parser.add_argument("--prizes", action="store_true", help="check the six known prizes, Blue-Eyes with --rom")
    parser.add_argument("--memory-stars", type=int, choices=range(1, 6), help="expected stars with --after-win memory")
    parser.add_argument("--salida", action="store_true", help="choose Salida Noula at the counter (row 23)")
    parser.add_argument("--rom", type=Path, help="redirect the selected row to Rossi or, with --ravine-target, WCS055_Levatein")
    parser.add_argument("--status-rom", type=Path, help="also check a separate row 22 value_02 change to 1333")
    parser.add_argument("--jurassic-hand", choices=("hidden", "revealed"),
                        help="follow --first-spell jurassic through Narumi's summon and check her four cards")
    parser.add_argument("--first-spell", choices=(*SPELLS.values(), *SALIDA_SPELLS.values(), *OATH_CHECKS, *DESIGNATOR_CHECKS),
                        help="check side 1 with seed 74 for Oath, 44967 for other Narumi spells or 201 with --salida")
    parser.add_argument("--fossil-target", choices=FOSSIL_TARGETS.values(), help="check the reveal and return to six cards")
    parser.add_argument("--ravine-target", choices=(*RAVINE_TARGETS.values(), "graveyard"), help="check the seed 43 redirect in --rom")
    parser.add_argument("--fusion-top", choices=("queen", "king"), help="check the graveyard after Future Fusion")
    deck = parser.add_mutually_exclusive_group()
    deck.add_argument("--designator-rom", type=Path, help="PAC build with D.D. Designator in Narumi's deck")
    deck.add_argument("--oath-rom", type=Path, help="PAC build with Archfiend's Oath in Narumi's deck")
    deck.add_argument("--fusion-rom", type=Path, help="PAC build with the two-target Salida deck")
    deck.add_argument("--reply-rom", type=Path, help="PAC build with the player's turn 2 spell")
    parser.add_argument("--prefer-dragon", action="store_true", help="expect Dark Blade the Dragon Knight")
    typhoon = parser.add_mutually_exclusive_group()
    typhoon.add_argument("--summon-turn", type=int, choices=(3, 5), help="pass and check the fusion monster on the field")
    typhoon.add_argument("--set-only", action="store_true", help="expect Typhoon to destroy the set card")
    typhoon.add_argument("--banish-target", action="store_true", help="expect Typhoon to banish the selected spell")
    typhoon.add_argument("--return-target", action="store_true", help="expect Typhoon to return its target to hand")
    args = parser.parse_args()
    if args.jurassic_hand and args.first_spell != "jurassic":
        parser.error("--jurassic-hand requires --first-spell jurassic")
    if args.charity_mixed:
        if any(v for k, v in vars(args).items() if k not in ("emulator", "link", "charity_mixed")):
            parser.error("--charity-mixed requires a standalone player-first test link")
        # Save_PackDeck sorts by card index before the shuffle. Seed 42
        # deals slots 39, 38 and 40 first: Ptera, Helping Robo and Stauriko.
        deck = struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 37), 0x15DC, 0x202E, 0x20CE)
        check(args.emulator, args.link, args.link / "yugioh2011_eur.nds", start(args.link, deck),
              9, 1330, charity_draw=3, charity_keep=2 if args.charity_mixed == "robo" else 1,
              charity_mixed=args.charity_mixed)
        return
    if args.robo_return:
        if any(v for k, v in vars(args).items() if k not in ("emulator", "link", "robo_return")):
            parser.error("--robo-return requires a standalone player-first test link")
        # A single distinct card makes the next draw visible in the hand.
        deck = struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 39), 0x15DC)
        check(args.emulator, args.link, args.link / "yugioh2011_eur.nds", start(args.link, deck),
              9, 1330, robo_return=args.robo_return)
        return
    if args.marker_min and args.marker_column is None:
        parser.error("--marker-min requires --marker-column")
    if args.hand_repeat and args.marker_column is None:
        parser.error("--hand-repeat requires --marker-column")
    if args.charity_keep and args.charity_draw != 3:
        parser.error("--charity-keep requires --charity-draw 3")
    if args.charity_rom and args.charity_draw != 2:
        parser.error("--charity-rom requires --charity-draw 2")
    if args.sanctity_empty and not args.sanctity_hand:
        parser.error("--sanctity-empty requires --sanctity-hand")
    if args.sanctity_hand or args.sanctity_min or args.sanctity_free:
        if args.sanctity_free:
            options = {"sanctity_free": True}
        elif args.sanctity_min:
            options = {"sanctity_min": args.sanctity_min}
        else:
            options = {"sanctity_hand": args.sanctity_hand, "sanctity_empty": args.sanctity_empty}
        if any(v for k, v in vars(args).items() if k not in ("emulator", "link") and k not in options):
            parser.error("choose one standalone Card of Sanctity check with the player going first")
        deck = struct.pack("<3I40H100x", 40, 0, 0, *([0x1567] * 40))
        check(args.emulator, args.link, args.link / "yugioh2011_eur.nds", start(args.link, deck),
              9, 1330, **options)
        return
    if args.charity_min:
        if any(v for k, v in vars(args).items() if k not in ("emulator", "link", "charity_min")):
            parser.error("--charity-min requires a standalone player-first test link")
        deck = struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 40))
        check(args.emulator, args.link, args.link / "yugioh2011_eur.nds", start(args.link, deck),
              9, 1330, charity_min=args.charity_min)
        return
    if args.marker_column is not None or args.charity_draw:
        allowed = {"emulator", "link"}
        if args.charity_draw:
            allowed.update(("charity_draw", "charity_rom", "charity_keep"))
        else:
            allowed.update(("marker_column", "hand_repeat", "marker_min"))
        if any(v for k, v in vars(args).items() if k not in allowed):
            parser.error("use --charity-draw or --marker-column with a standalone player-first link")
        # A non-regulation deck makes the hand independent of the shuffle.
        deck = struct.pack("<3I40H100x", 40, 0, 0, *([0x12CC] * 40))
        rom = args.link / "yugioh2011_eur.nds"
        if args.charity_rom:
            check_charity_rom(rom.read_bytes(), args.charity_rom.read_bytes())
            rom = args.charity_rom
        save = start(args.link, deck)
        check(args.emulator, args.link, rom, save, 9, 1330,
              marker_column=args.marker_column, hand_repeat=args.hand_repeat, marker_min=args.marker_min,
              charity_draw=args.charity_draw, charity_text=bool(args.charity_rom), charity_keep=args.charity_keep or 1)
        return
    if bool(args.designator_rom) != (args.first_spell in DESIGNATOR_CHECKS):
        parser.error("use --designator-rom with --first-spell " + ", ".join(DESIGNATOR_CHECKS))
    if bool(args.oath_rom) != (args.first_spell in OATH_CHECKS):
        parser.error("use --oath-rom with --first-spell oath-miss or oath-hit")
    typhoon_test = args.set_only or args.return_target or args.banish_target
    if typhoon_test and not args.reply_rom:
        parser.error("Typhoon edits require --reply-rom")
    if args.summon_turn and not (args.fusion_rom or args.reply_rom):
        parser.error("--summon-turn requires --fusion-rom or --reply-rom")
    if args.fusion_rom and args.summon_turn == 3 and not args.prefer_dragon:
        parser.error("turn 3 requires --prefer-dragon")
    if (args.fusion_rom or args.reply_rom) and (args.first_spell != "fusion" or args.fusion_top or args.rom):
        parser.error("deck edits require --salida --first-spell fusion without --fusion-top or --rom")
    if args.prefer_dragon and not args.fusion_rom:
        parser.error("--prefer-dragon requires --fusion-rom")
    if args.fusion_top and args.first_spell != "fusion":
        parser.error("--fusion-top requires --salida --first-spell fusion")
    if args.memory_stars is not None and args.after_win != "memory":
        parser.error("--memory-stars requires --after-win memory")
    if args.art_offset is not None and (not args.collect or args.rom or args.memory_stars not in (None, 1)):
        parser.error("--art-offset requires --collect on the original one-star prize pool")
    if args.badge_x is not None and args.double_factor is None:
        parser.error("--badge-x requires --double-factor")
    present_rom = args.quadruple_rom or args.triple_rom
    present_factor = 4 if args.quadruple_rom else 3 if args.triple_rom else 2
    if present_rom and (args.rom or not (args.double_factor == present_factor or args.skip_double)
                        or args.multiplier not in (None, 1) or args.memory_stars not in (None, 1)):
        parser.error(f"the x{present_factor} ROM requires --double-factor {present_factor} or --skip-double "
                     "on the original one-star prize pool")
    if (args.double_factor or args.skip_double) and not args.collect:
        parser.error("--double-factor and --skip-double require --collect")
    if args.deal_order and not args.collect:
        parser.error("--deal-order requires --collect")
    if args.multiplier is not None and not args.collect:
        parser.error("--multiplier requires --collect")
    if args.hint_count and not (args.hint_display or args.resume_next == "hint"):
        parser.error("--hint-count requires --hint-display or --resume-next hint")
    if args.save_resumed and not args.resume_next:
        parser.error("--save-resumed requires --resume-next")
    if args.resume_next and (not args.save_next or args.clear_pairs != 3):
        parser.error("--resume-next requires --clear-pairs 3 --save-next")
    if args.save_next and (not args.clear_pairs or args.memory_stars not in (None, 1)):
        parser.error("--save-next requires --clear-pairs and a one-star board")
    if args.hint_display and (args.after_win != "memory" or args.memory_stars not in (None, 1)):
        parser.error("--hint-display requires --after-win memory and a one-star board")
    if args.collect or args.clear_pairs or args.hint_display:
        args.prizes = True
    if args.prizes and args.after_win != "memory":
        parser.error("--prizes, --collect and --clear-pairs require --after-win memory")
    if args.after_win:
        if not args.prizes and bool(args.rom) != (args.after_win != "memory"):
            parser.error("shop and reply need --rom, memory accepts --rom only with --prizes")
        args.salida = True
    if args.first_spell and (args.after_win or args.salida != (args.first_spell in SALIDA_SPELLS.values())):
        parser.error("use --salida for reinforcement or fusion only, without --after-win")
    if args.salida and (args.status_rom or args.fossil_target or args.ravine_target):
        parser.error("--salida does not support Narumi's trophy or target checks")
    if args.ravine_target and (not args.rom or args.first_spell or args.status_rom):
        parser.error("--ravine-target requires --rom alone")
    if args.fossil_target and args.first_spell != "fossil":
        parser.error("--fossil-target requires --first-spell fossil")
    if args.first_spell and (args.rom or args.status_rom):
        parser.error("--first-spell requires the original opponent and deck")
    base = args.link / "yugioh2011_eur.nds"
    link_rom = base.read_bytes()
    files = pac.nitrofs_files(link_rom)
    if args.after_win:
        board = prize_row = None
        if args.prizes:
            if present_rom:
                actual = present_files(files, present_rom, link_rom, present_factor)
            else:
                actual = prize_files(files, args.rom, link_rom)
            if args.hint_display:
                board = resumed_board(actual, hint_count=args.hint_count or 3)
            elif args.collect or args.clear_pairs:
                board = resumed_board(actual, double_tile=bool(args.double_factor or args.skip_double))
            prize_row = 0xDC4E71E7 if args.rom else 0x375350A1
        else:
            return_files(files, args.after_win, args.rom)
        del link_rom
        # A controlled opening hand, independent of the shuffle and first player.
        deck = struct.pack("<3I5H170x", 5, 0, 0, *range(4023, 4028))
        save = start(args.link, deck, salida=True, show_prizes=args.prizes, board=board, save_next=args.save_next)
        check(args.emulator, args.link, present_rom or args.rom or base, save, 3, 1240, salida=True,
              after_win=args.after_win, memory_stars=args.memory_stars or 1, prize_row=prize_row, board=board,
              multiplier=args.multiplier or 1, clear_pairs=args.clear_pairs, save_next=args.save_next,
              resume_next=args.resume_next, hint_display=args.hint_display, deal_order=args.deal_order,
              save_resumed=args.save_resumed, hint_count=args.hint_count or 3,
              double_factor=args.double_factor, present_factor=present_factor, badge_x=args.badge_x or 56,
              art_offset=args.art_offset)
        return
    reply = None
    if args.reply_rom:
        files, reply = reply_files(files, link_rom, args.reply_rom)
        if (typhoon_test or args.summon_turn) and reply != TYPHOON:
            parser.error("Typhoon edits require the Typhoon draw")
        base = args.reply_rom
    if args.fusion_rom:
        files, _ = fusion_files(files, link_rom, args.fusion_rom)
        base = args.fusion_rom
    if args.designator_rom:
        files = spell_files(link_rom, args.designator_rom, 0x16D3)
        base = args.designator_rom
    if args.oath_rom:
        files = oath_files(link_rom, args.oath_rom)
        base = args.oath_rom
    del link_rom
    if args.rom:
        stem = "WCS055_Levatein" if args.ravine_target else ROSSI
        redirect(files, stem, pac.nitrofs_files(args.rom.read_bytes()), target=SALIDA if args.salida else NARUMI)
    if args.status_rom:
        change_value(files, pac.nitrofs_files(args.status_rom.read_bytes()))
    decks = {k.lower(): v for k, v in pac.parse_pac(files[DECK])}
    save = start(args.link, bytes(expected_deck(decks[PLAYER])), salida=args.salida)
    if args.salida:
        check(args.emulator, args.link, base, save, 3, 1240, args.first_spell, salida=True,
              fusion_top="queen" if reply or (args.fusion_rom and not args.prefer_dragon) else args.fusion_top,
              prefer_dragon=args.prefer_dragon, reply=reply, set_only=args.set_only,
              return_target=args.return_target, banish_target=args.banish_target, summon_turn=args.summon_turn)
        if args.rom:
            check(args.emulator, args.link, args.rom, save, 0, 1240, salida=True)
        return
    if args.ravine_target:
        check(args.emulator, args.link, args.rom, save, 15, 1330, ravine_target=args.ravine_target)
        return
    check(args.emulator, args.link, base, save, 9, 1330, args.first_spell, args.fossil_target,
          jurassic_hand=args.jurassic_hand)
    if args.rom:
        check(args.emulator, args.link, args.rom, save, 0, 1330)
    if args.status_rom:
        check(args.emulator, args.link, args.status_rom, save, 9, 1333)


if __name__ == "__main__":
    main()
