"""Check a downloaded opponent's first move, then save a supplied result and reload it."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

import pac
from check_deck_index import expected_deck
from check_deck_redirect import (
    DECK_SIZE,
    DECK_START,
    PLAYER,
    SETUP_SIZE,
    StoryOpening,
    record_setup,
)
from check_display_cells import ARGS, expect
from check_download_results import (
    COUNTS,
    DATA,
    TAG,
    cartridge,
    confirm_download,
    filter_downloads,
    record,
    reload_records,
    resolve,
    seed,
)
from check_duel_ai import ANSWER, DRAW, FOSSIL_DIG, Decision
from check_last_turn import answer_prompt, instance
from check_shift import destination, overlays
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

FIRST = 12


def load_decks(save, archives):
    """Use the ROM's deck, card tables and September 2010 list for Deck_CheckLimits."""
    decks = dict(pac.parse_pac(archives["Data_arc_pac/deck.pac"]))
    cards = dict(pac.parse_pac(archives["Data_arc_pac/bin2.pac"]))
    limits = dict(pac.parse_pac(archives["Data_arc_pac/bin.pac"]))["limit201009.bin"]
    files, ids, props = 0x02300000, 0x02310000, 0x02340000
    save.store(save.addr["sCardDb"] + 0x10, files)
    save.store(files + 0x38, props)
    save.store(files + 0x3C, ids)
    save.cpu.mem_write(ids, cards["card_intid.bin"])
    save.cpu.mem_write(props, cards["card_prop.bin"])
    # The default list has cache key (0, 0) and code 0x100 after loading.
    cache = bytearray(0x284)
    cache[:len(limits)] = limits
    struct.pack_into("<H", cache, 4, 0x100)
    save.cpu.mem_write(save.addr["sLimitCache"], bytes(cache))
    deck = expected_deck(decks["rpg024_8_narumi.ydc"])
    expect("Narumi counts and first CID", struct.unpack_from("<IIIH", deck), (40, 0, 9, 8396))
    controls = tuple(bytes(expected_deck(decks[name])) for name in (PLAYER, "rpg026_8_sarida.ydc", "wcs053_sinparadox.ydc"))
    return bytes(deck), controls, cards


def check_pages(save, view):
    # Intercept only the redraw. The original code decides when to scroll.
    calls = []

    def redraw(cpu, pc, size, user):
        calls.append(cpu.reg_read(UC_ARM_REG_R0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    pc = save.addr["func_ov007_0215bb24"]
    hook = save.cpu.hook_add(UC_HOOK_CODE, redraw, begin=pc, end=pc)
    try:
        for page, first in ((2, 2), (3, 3), (8, 3), (9, 4), (14, 9)):
            calls.clear()
            save.cpu.mem_write(view + 0xEFA0, struct.pack("<HH", 3, page))
            changed = save.call("DuelistList_ScrollToPage", view, thumb=False)
            expect("scrolled", changed, int(first != 3))
            expect("first page", save.word(view + 0xEFA0) & 0xFFFF, first)
            expect("page redraw", calls, [view] if changed else [])
    finally:
        save.cpu.hook_del(hook)


def download(slot, deck):
    data = bytearray(record(slot, slot + 1, 123 + slot, (8, 9, 10), identifier=189 if slot else 0))
    data[DATA + 0x11:DATA + 0x26] = b"Rival".ljust(21, b"\0")
    data[DATA + 0x65:DATA + 0x7A] = b"Sample".ljust(21, b"\0")
    data[DATA + 0x10] = data[DATA + 0x64] = 1
    struct.pack_into("<H", data, DATA + 0x7A, 8099)
    data[DATA + 0x80:TAG] = deck
    return bytes(data)


def check_selection(save, view, deck, *, swap=False, slot=1, action=0x2001, identifier=189, keep=False, count=1,
                    controls=None):
    """Check all four deck buffers and the selection passed to the confirmation code."""
    control = save.addr["data_ov007_02160a68"]
    setup = save.addr["gDuelSetup"]
    decks = setup + 0x48C
    cpu = save.cpu
    if controls is None:
        save.store(setup + 0x7B0, action)
        save.store(control + 0x14, int(keep))
        cpu.mem_write(view + 0x54, struct.pack("<H", count))
        cpu.mem_write(view + 0x5C, bytes([identifier]))
        cpu.mem_write(view + 0x11C + 0x80, deck)
    cpu.mem_write(view + 0xEE9E, b"\x01\0")
    cpu.mem_write(view + 0xEFB8, bytes(2))
    save.store(view + 0xEFC0, 0)
    source = cpu.mem_read(view + 0x11C, TAG - DATA)
    if controls is None:
        before = b"".join(bytes([0xA0 + i]) * DECK_SIZE for i in range(4))
    else:
        # The real player deck must come from the profile after confirmation.
        _, left, right = controls
        before = left + right + left + right
    cpu.mem_write(decks, before)
    save.call("DuelistList_ApplySelection", view, slot, thumb=False)
    expect("selection", cpu.mem_read(control + 0xC, 6), struct.pack("<HHH", 1, 0, count))
    expect("duelist identity", cpu.mem_read(setup + 0x2E4 + slot * 12, 12), source[:12])
    expect("list copy", cpu.mem_read(view + 0x11C, len(source)) == source, True)
    expected = bytearray(before)
    start = slot * DECK_SIZE
    if keep:
        expect("null-deck label", cpu.mem_read(setup + 0x222, 57), source[0x65:0x9E])
    else:
        expected[start:start + DECK_SIZE] = deck
        if swap:
            struct.pack_into("<H", expected, start + FIRST, 4096)
    actual = cpu.mem_read(decks, len(expected))
    expect("first CID", struct.unpack_from("<H", actual, start + FIRST), struct.unpack_from("<H", expected, start + FIRST))
    expect("all four decks", actual == expected, True)


class DownloadDecision(Decision):
    """Observe the early six-rule table as well as the usual main rules."""

    def observe_choice(self, cpu, pc, size, name):
        if name == "DuelAI_RunRule":
            card, _, rule = (cpu.reg_read(reg) for reg in ARGS[:3])
            offset = rule - self.addr["data_ov005_023918e8"]
            if 0 <= offset < 6 * 8:
                expect("early rule alignment", offset % 8, 0)
                self.trace.append(("early", self.word(card) & 0xFFFF, offset // 8))
                return
        super().observe_choice(cpu, pc, size, name)

    def check_priority_calls(self, priority):
        # The callers move when the priority function grows. The targets stay put.
        addr = self.addr
        span = addr["func_ov005_022da7ec"] - addr["DuelAI_IsPriorityCard"]
        expect("priority unit span", span, 0x64 if priority else 0x44)
        for caller, offset, target in (
            ("func_ov005_022e1de1_unk", 0x6A, "func_ov005_022cc958"),
            ("func_ov005_022e1de1_unk", 0x7A, "func_ov005_022cc958"),
            ("func_ov005_02314029_unk", 0x2E, "func_ov005_022c5b18"),
            ("func_ov005_02314029_unk", 0x4C, "func_ov005_022c5b5c"),
            ("func_ov005_02314029_unk", 0x86, "func_ov005_022c5aa4"),
            ("func_ov005_02341768", 0xA8, "func_ov005_022c5aa4"),
        ):
            site = addr[caller] + offset
            pair = self.word(site)
            expect(f"AI BL at {site:#x}", pair & 0xF800F800, 0xF800F000)
            expect(f"AI destination at {site:#x}", destination("thumb_call", site, pair), addr[target])

    def check_search(self, priority):
        """Pass the local response window and let the AI pick the monster."""
        opponent = self.players + 0xB3C
        info = self.addr["gDuelTargetList"]
        read = self.cpu.mem_read
        player = bytes(read(self.players + 0x124, 20))
        hand = bytes(read(opponent + 0x124, 20))
        deck = list(struct.unpack("<34I", read(opponent + 0x304, 34 * 4)))
        expect("local response", self.advance(105), [(105, (54, 3, 1, 0))])
        answer_prompt(self, False)
        expect("resolve spell", self.advance(117), [(113, (52, 1, 7, 1))])
        expect("open search", self.word(self.query + 0x2C), 21)
        expect("target header", struct.unpack("<4H", read(info, 8)), (1, 6, 0, 18))
        # Compare packed instances, including every duplicate, before the choice.
        targets = struct.unpack("<18I", read(info + 12, 72))
        expect("same eighteen targets", targets, (
            0x0C80602F, 0x100060CE, 0x0F8060CD, 0x0A005FA1, 0x09805FA1, 0x12806175,
            0x11806174, 0x0C00602E, 0x0A805FA2, 0x0D806030, 0x12006175, 0x10806173,
            0x11006173, 0x13006176, 0x0F0060CD, 0x0D00602F, 0x09005FA0, 0x0B005FA2,
        ))
        row = 1 if priority else 7
        selected = targets[row]
        expect("one copy of this instance", deck.count(selected), 1)
        source = (deck.index(selected) << 6) | 27
        deck.remove(selected)
        choices = []

        def observe(cpu, pc, size, name):
            choices.append((name, cpu.reg_read(ARGS[0])))

        for name in ("DuelAI_ChooseTarget", "Duel_SetTargetIndex"):
            pc = self.addr[name]
            self.cpu.hook_add(UC_HOOK_CODE, observe, name, begin=pc, end=pc)
        expect("automatic choice", self.advance(118), [])
        expect("AI selection", choices, [("DuelAI_ChooseTarget", 1), ("Duel_SetTargetIndex", row)])
        expect("closed search", (self.word(self.query + 0x2C), self.word(self.query + 0x34)), (0, 1))
        expect("selected row", self.word(info + 4) & 0xFFFF, row)
        expect("recorded row", read(self.cursor + 35, 2), bytes((0x89, row)))
        expect("move to hand and shuffle", self.advance(126), [
            (120, (26, instance(selected), source, 343)), (123, (19, 1, 5, 0)),
            (125, (21, 1, 0, 0)), (126, (22, 1, 13, 0)),
        ])
        expect("hand and deck sizes", (self.word(opponent + 12), self.word(opponent + 16)), (6, 33))
        expect("sixth card", read(opponent + 0x124, 24), hand + struct.pack("<I", selected))
        expect("reshuffled deck", sorted(struct.unpack("<33I", read(opponent + 0x304, 132))), sorted(deck))
        expect("local hand size", self.word(self.players + 12), 5)
        expect("unchanged local hand", read(self.players + 0x124, 20), player)
        print(f"Fossil Dig: row {row}, instance {instance(selected)}, CID {selected & 0x3FFF} to hand")

    def check_scope(self, priority):
        """Probe adjacent requests only after the automatic decision on this CPU."""
        setup = self.addr["gDuelSetup"]
        expect("active request", (self.word(setup + 0x7B0), self.word(setup + 0x7E0)), (0x2001, 190))
        for action, request, enabled in (
            (0x2001, 190, priority), (0x2001, 189, False), (0x2001, 0, False), (0x2002, 190, False),
        ):
            self.store(setup + 0x7B0, action)
            self.store(setup + 0x7E0, request)
            values = [self.call("DuelAI_IsPriorityCard", cid, 0) for cid in (0x202E, 0x20CE, 0x20CD)]
            expect(f"priority for {action:#x}, request {request}", values, [1, int(enabled), 0])
        self.store(setup + 0x7B0, 0x2001)
        self.store(setup + 0x7E0, 190)

    def check_turn(self, player, opponent, swap, minimum, priority):
        """Follow the automatic draw and first hand action without supplying input."""
        self.check_priority_calls(priority)
        events = self.advance(64)
        expect("automatic draw", self.trace, [(ANSWER, DRAW)])
        draw = 5127 if swap else 6817
        hand = opponent + (draw,)
        base = self.players + 0xB3C
        expect("remaining opponent deck", self.word(base + 16), 34)
        rule = self.addr["gDuelAIMainRules"] + 34 * 8
        expect("Fossil Dig rule", self.word(rule), minimum << 18 | 0x3C000 | FOSSIL_DIG)
        activate = swap and minimum <= 18
        if activate:
            tick, slot, command, field = 85, 2, 3, 0xC0
        else:
            tick, slot, command, field = (137 if swap else 134), 1, 4, 0x5C
        events += self.advance(tick - 1)
        expect("player after draw", read_hand(self, 0), player)
        expect("opponent after draw", read_hand(self, 1), hand)
        selected = self.word(base + 0x124 + slot * 4)
        events += self.advance(tick)
        # TryCandidate can fail before evaluation. Check the rules actually run.
        calls = [entry for entry in self.trace if entry[0] in ("early", "callback", "targets")]
        expected = [("early", 9139, 3)]
        if swap:
            expected.insert(0, ("early", 5127, 0))
            # The AI retries a rejected spell before falling back to Jurrac Protops.
            attempt = [("callback", FOSSIL_DIG, 34), ("targets", 18, max(1, minimum))]
            expected.extend(attempt if activate else attempt * 2)
        expect("evaluated rules", calls, expected)
        choice = (1, 11, slot, command)
        answers = [entry for entry in self.trace if entry[0] in (ANSWER, "func_ov003_02269614")]
        expect("first AI order", answers, [(ANSWER, DRAW), ("func_ov003_02269614", choice), (ANSWER, choice)])
        stream = bytes.fromhex("88018688000800") * 3 + struct.pack("<HH", 0x81 + 256 * command, 0x17 + 64 * slot)
        expect("recorded length", self.word(self.game + 0x1C78) - self.cursor, len(stream))
        expect("recorded order", bytes(self.cpu.mem_read(self.cursor, len(stream))), stream)

        events += self.advance(tick + (18 if activate else 13))
        notices = [(n, event) for n, event in events if event[0] in (4, 34, 51, 56, 72)]
        if activate:
            expect("Fossil Dig activation", notices, [
                (91, (72, 1, FOSSIL_DIG, 1)), (99, (34, 16399, FOSSIL_DIG, 59)), (103, (51, 1, 7, 1)),
            ])
        else:
            expect("monster placement", notices, [
                (tick + 10, (72, 1, 8096, 1)), (tick + 13, (56, 16389, 35, 0)),
            ])
        expect("same card on field", self.word(base + field), selected)
        expect("remaining hand", read_hand(self, 1), hand[:slot] + hand[slot + 1:])
        expect("player after action", read_hand(self, 0), player)
        print(f"Seed 82, minimum {minimum}: opponent drew {draw}, played {hand[slot]} "
              f"from slot {slot} with command {command}")
        if activate:
            self.check_search(priority)
        self.check_scope(priority)


def read_hand(duel, side):
    base = duel.players + side * 0xB3C
    count = duel.word(base + 12)
    expect("hand size within test bounds", count <= 6, True)
    return tuple(duel.word(base + 0x124 + 4 * i) & 0x3FFF for i in range(count))


def check_openings(root, image, save, cards, controls, opponent, swap, minimum, priority):
    """Continue the confirmation, then pass the actual menu setup to overlay 3."""
    # The earlier block left r9 pointing to the action and r7 set to zero.
    # Run SetPlayer and InitMode0 up to the first resource teardown call.
    confirm = save.addr["func_ov007_02156b88"]
    save.replay.run(confirm + 0x308, confirm + 0x3C0, limit=2000000)
    save.check_io("initialize download duel")
    config = bytes(save.cpu.mem_read(save.addr["gDuelSetup"], SETUP_SIZE))
    expect("single duel mode", struct.unpack_from("<I", config, 0x80)[0], 0)
    expect("four players", struct.unpack_from("<I", config, 0xBC)[0], 0)
    expect("player and slot options", struct.unpack_from("<3I", config, 0x464), (0, 0, 1))
    expect("pending download", struct.unpack_from("<I", config, 0x7E0)[0], 190)
    expected = bytearray(opponent)
    if swap:
        struct.pack_into("<H", expected, FIRST, 4096)
    decks = [controls[0], bytes(expected)]
    expect("player and opponent from menu", config[DECK_START:DECK_START + 2 * DECK_SIZE] == b"".join(decks), True)
    unused = b"".join(controls[1:])
    expect("inactive menu slots", config[DECK_START + 2 * DECK_SIZE:DECK_START + 4 * DECK_SIZE] == unused, True)

    # Fixed seeds put the changed card in the opening hand in either turn order.
    for first, shuffle_seed, player_hand, original, edited in (
        (0, 84, (6601, 5505, 8055, 8742, 8682), (8352, 4909, 8098, 5127, 8396), (8352, 4096, 8098, 4909, 8352)),
        (1, 82, (8453, 8029, 8055, 8593, 8453), (4909, 8096, 8396, 9139, 9139), (4096, 8096, 8352, 9139, 9139)),
    ):
        recorder, ordered = record_setup(root, cards, config, decks, first, shuffle_seed)
        if first:
            lengths = struct.unpack("<2H", recorder.cpu.mem_read(recorder.log + 0x238, 4))
            expect("packed deck lengths", lengths, (67, 76 if swap else 75))
            cursor = 0x240 + sum(lengths) + 3
            duel = DownloadDecision(root, image, recorder, extra=cursor - 0x2C8)
            expect("download controllers", (duel.word(duel.modes), duel.word(duel.modes + 4)), (0, 1))
        else:
            duel = StoryOpening(root, cards, recorder)
        duel.play(ordered, 0, first=first, seed=shuffle_seed, expired=False)
        hands = []
        for side, hand in enumerate((player_hand, edited if swap else original)):
            actual = read_hand(duel, side)
            expect(f"first {first}, side {side} opening", actual, hand)
            hands.append(actual)
        if first:
            duel.check_turn(*hands, swap, minimum, priority)
        inactive = duel.setup + 0x2C + 2 * DECK_SIZE
        expect("inactive decks", duel.cpu.mem_read(inactive, len(unused)) == unused, True)
        print(f"{root} seed {shuffle_seed}, first {first}: player {hands[0]}, opponent {hands[1]}")


def verify(root, swap, minimum, priority):
    image = (root / "yugioh2011_eur.nds").read_bytes()
    with ExitStack() as hooks:
        save = cartridge(root, hooks)
        save.cpu.mem_write(overlays(image)["ov007"][1], (root / "build/arm9_ov007.bin").read_bytes())
        view = save.addr["data_ov007_021610a0"]
        check_pages(save, view)
        deck, controls, cards = load_decks(save, pac.nitrofs_files(image))
        player = controls[0]
        marker, = struct.unpack_from("<H", player, FIRST)
        profile_deck = struct.pack("<B21sHB3x", 1, b"My Deck", marker, 0) + player
        save.cpu.mem_write(save.profile + 0xEC, profile_deck)
        records = [download(i, deck) for i in range(2)]
        seed(save, records)
        before = save.backup.copy()

        # Isolate each guard. The artificial counts test the branch only.
        filter_downloads(save, 0x2001, [(1, records[1])])
        for options in ({"slot": 0}, {"slot": 2}, {"action": 0x2002}, {"identifier": 188}, {"keep": True}, {"count": 0}):
            check_selection(save, view, deck, **options)
        other = bytearray(deck)
        struct.pack_into("<H", other, FIRST, 8397)
        check_selection(save, view, bytes(other))
        for size in (39, 60, 61):
            sample = struct.pack("<I", size) + deck[4:]
            check_selection(save, view, sample, swap=swap and size == 60)

        # Rebuild from the cartridge and apply the actual filtered row.
        filter_downloads(save, 0x2001, [(1, records[1])])
        expect("original limits", save.call("Deck_CheckLimits", view + 0x19C, 0), 1)
        check_selection(save, view, deck, swap=swap, controls=controls)
        expect("opponent limits", save.call("Deck_CheckLimits", save.addr["gDuelSetup"] + 0x54C, 0), 1)
        confirm_download(save, 189)
        check_openings(root, image, save, cards, controls, deck, swap, minimum, priority)
        expect("selection preserved save", save.backup == before, True)
        resolve(save, 1, 7, 189)
        updated = bytearray(records[1])
        updated[COUNTS] += 1
        reload_records(root, save.backup, [records[0], bytes(updated)], 5, profile_deck=profile_deck)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--swap-card", action="store_true", help="expect CID 4096 in the opponent's duel deck")
    parser.add_argument("--minimum", type=int, choices=(0, 18, 19), default=0,
                        help="expect the stock Fossil Dig parameter or the two sides of the 18-target boundary")
    parser.add_argument("--download-priority", action="store_true",
                        help="expect extra priority for Stauriko during download 189")
    args = parser.parse_args()
    for link in args.links:
        verify(link, args.swap_card, args.minimum, args.download_priority)
        print(f"{link} OK: pages, download 189, duel CID {4096 if args.swap_card else 8396}, "
              "limits, both turn orders, saved CID 8396")
