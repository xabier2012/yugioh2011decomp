"""Exercise Records menu input timing without a ROM or native window."""

import struct
from types import SimpleNamespace
from unittest.mock import Mock

import check_last_turn_battle as battle
import check_melonds_replays as replays
import pytest


@pytest.mark.parametrize("extra", [[], ["--turns"], ["--decks"]])
def test_last_turn_lp_requires_battle(monkeypatch, extra):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", *extra, "--last-turn-lp", "1500"])
    with pytest.raises(SystemExit) as exc:
        replays.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("lp", [0, -1, 32768])
def test_reject_invalid_story_lp(monkeypatch, lp):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--last-turn", "--last-turn-lp", str(lp)])
    with pytest.raises(SystemExit) as exc:
        replays.main()
    assert exc.value.code == 2


@pytest.mark.parametrize(("extra", "expected"), [([], 1000), (["--last-turn-lp", "1500"], 1500)])
def test_last_turn_passes_defender_lp(monkeypatch, extra, expected):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--last-turn", *extra])
    replays.main()
    run.assert_called_once_with(replays.Path("emu"), replays.Path("link"), 2,
                                playback=replays.BattleReplay(battle.CASES[0]), lp=expected, rom=None)


@pytest.mark.parametrize("extra", [
    ["--last-turn-row", "0"], ["--rom", "edited.nds"], ["--garnet-atk", "1800"],
    ["--last-turn", "--last-turn-row", "1"],
    ["--last-turn-no-defender", "--last-turn-row", "0"],
    ["--last-turn-no-defender", "--last-turn"],
    ["--exclude-water", "base"], ["--dna-transplant", "--exclude-water", "base", "--water-wind"],
    ["--water-wind"], ["--dna-transplant", "--dna-surgery"], ["--dna-transplant", "--machine-zombie"],
    ["--machine-zombie"], ["--dna-surgery", "--drop-off"],
    ["--stat-icon-y", "138"], ["--servant", "--stat-icon-y", "135"], ["--servant", "--stat-icon-y", "145"],
    ["--allow-axe"], ["--servant", "--allow-axe"], ["--servant-equip", "--friendly-only"],
    ["--servant", "--servant-equip"], ["--rival-equip", "--servant-equip"], ["--allow-rival-axe"],
    ["--servant-equip", "--allow-rival-axe"], ["--rival-equip", "--allow-axe"],
    ["--return-entry", "file"], ["--servant", "--friendly-only", "--return-entry", "file"],
    ["--friendly-only"], ["--servant", "--drop-off"], ["--turns", "--friendly-only"],
    ["--last-turn", "--garnet-atk", "1800", "--last-turn-row", "3"],
    ["--last-turn", "--garnet-atk", "1790"], ["other", "--last-turn", "--rom", "edited.nds"],
])
def test_battle_options_reject_wrong_mode_or_row(monkeypatch, extra):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", *extra])
    with pytest.raises(SystemExit) as exc:
        replays.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("edited", [False, True])
def test_dna_surgery_uses_the_same_screens(monkeypatch, edited):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    extra = ["--machine-zombie"] if edited else []
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--dna-surgery", *extra])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    assert playback.machine_zombie == edited
    assert playback.steps() == replays.DnaReplay(False).steps()
    assert playback.steps()[-1] == replays.BACK_TO_LIST


@pytest.mark.parametrize("edited", [False, True])
def test_transplant_replays_water(monkeypatch, edited):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    extra = ["--water-wind"] if edited else []
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--dna-transplant", *extra])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    assert playback == replays.DnaReplay(transplant=True, water_wind=edited)
    assert playback.steps()[4][0] == "DNA Transplant activated"
    assert playback.steps()[5:] == replays.DnaReplay().steps()[5:]


@pytest.mark.parametrize("y", [136, 138, 144])
def test_servant_icon_position_keeps_the_replay(monkeypatch, y):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--servant", "--stat-icon-y", str(y)])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    assert playback.stat_icon_y == y
    assert playback.steps() == replays.ServantReplay(False).steps()


def test_servant_requires_both_icons_and_both_numbers(monkeypatch):
    screen = Mock()
    fields = {(8, 136, 48, 152): 0x0923D0C6, (56, 136, 96, 152): 0x299E167B}
    screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: fields[rect])
    monkeypatch.setattr(replays, "zlib", SimpleNamespace(crc32=lambda value: value))
    pixels = {(1, 136): (248, 0, 0), (50, 138): (0, 248, 0)}
    screen.load.return_value = pixels
    expected = {(1, 136): 31, (50, 138): 31 << 5}
    assert replays.stat_icons_visible(screen, expected)
    for values in (fields, expected):
        for key in values:
            values[key] ^= 1
            assert not replays.stat_icons_visible(screen, expected)
            values[key] ^= 1


@pytest.mark.parametrize("edited", [False, True])
def test_servant_checks_both_destinations(monkeypatch, edited):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    extra = ["--friendly-only"] if edited else []
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--servant", *extra])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    control = replays.ServantReplay(not edited)
    assert playback.friendly_only == edited
    assert playback.steps()[:-2] == control.steps()[:-2]
    assert playback.steps()[-2][2] != control.steps()[-2][2]
    assert playback.graveyard() != control.graveyard()
    assert playback.steps()[-1] == replays.BACK_TO_LIST


@pytest.mark.parametrize("extra", [0, 1])
def test_pyramid_duration_uses_four_turns(monkeypatch, extra):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--pyramid-duration", str(extra)])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    assert playback == replays.PyramidReplay(1, extra)
    control = replays.PyramidReplay(1, 1 - extra)
    assert playback.steps() == control.steps()
    assert playback.field("Garnet on turn 3") != control.field("Garnet on turn 3")
    assert playback.field("Garnet on turn 4") == control.field("Garnet on turn 4")


@pytest.mark.parametrize("boosts", [1, 2])
def test_pyramid_defense_changes_panel_but_preserves_damage_and_lp(monkeypatch, boosts):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--pyramid-defense", str(boosts)])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    assert playback == replays.PyramidReplay(boosts, defense=True)
    steps = playback.steps()
    control = replays.PyramidReplay(3 - boosts, defense=True).steps()
    assert steps[:4] == control[:4]
    assert steps[4][0] == "Garnet DEF"
    assert steps[4][2] != control[4][2]
    assert steps[5:] == control[5:]
    assert [step[2] for step in steps[5:7]] == [0x4DF3DE70, 0xC8DCAA30]


@pytest.mark.parametrize("boosts", [1, 2])
def test_pyramid_replay_checks_damage_and_remaining_lp(monkeypatch, boosts):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--pyramid-energy", str(boosts)])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    assert playback == replays.PyramidReplay(boosts)
    control = replays.PyramidReplay(3 - boosts).steps()
    steps = playback.steps()
    assert steps[:4] == control[:4]
    assert steps[4][2] != control[4][2]
    assert steps[5][2] != control[5][2]
    assert steps[6:] == control[6:]


@pytest.mark.parametrize("edited", [False, True])
@pytest.mark.parametrize("rival", [False, True])
def test_equip_replay_uses_the_same_activation(monkeypatch, edited, rival):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    mode = "--rival-equip" if rival else "--servant-equip"
    extra = ["--allow-rival-axe" if rival else "--allow-axe"] if edited else []
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", mode, *extra])
    replays.main()
    playback = run.call_args.kwargs["playback"]
    control = replays.EquipReplay(not edited, rival)
    assert playback.rival == rival
    assert playback.steps()[3 if rival else 2] == replays.LAST_TURN[3]
    assert len(playback.zones()) == (3 if rival else 2)
    assert playback.allow_axe == edited
    assert playback.steps()[:-2] == control.steps()[:-2]
    assert playback.steps()[-2][2] != control.steps()[-2][2]
    assert all(a != b for a, b in zip(playback.zones(), control.zones(), strict=True))


def test_transplant_replays_a_base_declaration(monkeypatch):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "mod", "--dna-transplant", "--exclude-water", "base"])
    replays.main()
    assert run.call_args.args[1] == replays.Path("mod")
    assert run.call_args.kwargs["playback"] == replays.DnaReplay(transplant=True, record_root=replays.Path("base"))


def test_card_edit_keeps_the_garnet_choice(monkeypatch):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--last-turn", "--rom", "edited.nds",
                                    "--garnet-atk", "1800", "--reverse-discards"])
    replays.main()
    assert run.call_args.kwargs["rom"] == replays.Path("edited.nds")
    replay = run.call_args.kwargs["playback"]
    assert replay.reverse
    assert replay.case == (0, 1800, 3, 0, 375, 52, False)
    assert replay.blocks == 7
    assert replay.steps()[-2][0] == "Draw"
    assert battle.actions(0, 3) == battle.actions(0, 2)
    assert battle.actions(0, 3) != battle.actions(6, 3)


def test_restricted_target_skips_battle_and_changes_the_winner(monkeypatch):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--last-turn-no-defender"])
    replays.main()
    replay = run.call_args.kwargs["playback"]
    assert replay.case == (3, 200, 2, 6, 290, 38, True)
    assert replay.blocks == 7
    assert len(battle.actions(3, 2, no_defender=True)) == 82
    control = replays.BattleReplay(battle.CASES[1])
    assert control.steps()[-3][1] == replays.ATTACKER_ATK
    assert control.steps()[-2][0] == "YOU WIN"
    assert replay.steps()[:-2] == control.steps()[:-3]
    assert replay.steps()[-2][0] == "YOU LOSE"


@pytest.mark.parametrize("atk,winner,size", [(1790, 1, 113), (1800, 3, 111), (1810, 2, 111)])
def test_garnet_neighbors_leave_other_rows_alone(atk, winner, size):
    case, *controls = battle.battle_cases(atk)
    assert case.row == 0 and case.attack == atk and case.winner == winner
    assert len(battle.actions(case.row, case.winner)) == size
    assert tuple(controls) == battle.CASES[1:]


@pytest.mark.parametrize("count", [0, 2, 4])
def test_last_unlock_can_cover_the_story_menu(monkeypatch, count):
    user = Mock()
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value
    now = 0
    monkeypatch.setattr(replays, "time", SimpleNamespace(monotonic=lambda: now, sleep=lambda _: None))
    # Supply the recognized rectangles for each frame, including overlapping ones.
    monkeypatch.setattr(replays, "zlib", SimpleNamespace(crc32=lambda value: value))

    def window(root, seconds, inspect):
        nonlocal now

        def frame(*visible):
            regions = {box: crc for _, box, crc, _ in visible}
            screen.crop.side_effect = lambda box: Mock(tobytes=lambda: regions.get(box))
            user.reset_mock()
            inspect(user, 1, image)
            return [call.args[2] for call in user.PostMessageW.call_args_list if call.args[1] == 0x100]

        accept = replays.KEYS["A"][0]
        for notice in replays.OPEN[:4]:
            assert frame(notice) == [accept]
        disk, title = replays.OPEN[3:5]
        selected = replays.CONTINUE[4]
        now = 2.9
        assert frame(disk, title) == []
        now = 3
        assert frame(disk, title) == [accept]
        now = 6
        assert frame(title) == []
        assert frame(selected) == []
        assert frame(title, selected) == [replays.KEYS["Down"][0]]
        return True

    monkeypatch.setattr(replays, "run_window", window)
    replays.play(None, count)


def test_reverse_discards_requires_last_turn(monkeypatch):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--turns", "--reverse-discards"])
    with pytest.raises(SystemExit) as exc:
        replays.main()
    assert exc.value.code == 2


def test_reverse_requires_coin_replay(monkeypatch):
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--drop-off", "--reverse-coin"])
    with pytest.raises(SystemExit) as exc:
        replays.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("reply,reverse,banish", [(1, False, True), (0, False, False), (1, True, False), (0, True, True)])
def test_coin_reversal_preserves_the_call(reply, reverse, banish):
    coin = replays.CoinReplay(reply, reverse)
    assert coin.banish is banish
    assert coin.steps()[-4][0] == ("HEADS" if reply else "TAILS")
    assert coin.steps()[-3][2] == (0x7C310057 if banish else 0x92DD9130)
    assert coin.pile_checks()[1][1] == (0x425D3BC2 if banish else 0xC263D2B8)


def laquari_entry(action):
    entry = bytearray(0x337)
    struct.pack_into("<II", entry, 0, len(entry) + 5, 0x308)
    struct.pack_into("<H", entry, 0x238, 0x30C - 0x243)
    entry[0x30C:] = b"\x06" * 43
    return bytes(entry) + bytes((4, action, 5, 0, 18))


def test_servant_return_requires_the_right_destination(monkeypatch, tmp_path):
    run = Mock()
    monkeypatch.setattr(replays, "check_replays", run)
    path = tmp_path / "deck.bin"
    path.write_bytes(laquari_entry(4))
    monkeypatch.setattr("sys.argv", ["check", "emu", "link", "--servant", "--return-entry", str(path)])
    replays.main()
    deck = run.call_args.kwargs["playback"]
    hand = replays.ServantReplay(False, laquari_entry(3))
    assert deck.destination == "deck" and hand.destination == "hand"
    assert deck.steps() == hand.steps() == replays.ServantReplay(True).steps()
    assert deck.zones()[:2] == hand.zones()[:2]
    assert deck.zones()[1] != replays.ServantReplay(True).zones()[1]
    assert deck.zones()[2:] != hand.zones()[2:]


@pytest.mark.parametrize("playback, sequence", [
    ("turns", replays.FIVE_TURNS), ("drop", replays.DROP_OFF),
    *((game, game.steps()) for game in (
        *(replays.BattleReplay(case) for case in battle.CASES),
        replays.BattleReplay(battle.NO_DEFENDER),
        replays.BattleReplay(battle.CASES[0], True), replays.BattleReplay(battle.battle_cases(1800)[0]),
    )),
    *((game, game.steps()) for game in (
        replays.ServantReplay(False), replays.ServantReplay(True),
        replays.ServantReplay(False, laquari_entry(3)), replays.ServantReplay(False, laquari_entry(4)),
    )),
    *((game, game.steps()) for game in (
        replays.EquipReplay(edited, rival) for edited in (False, True) for rival in (False, True)
    )),
    *((game, game.steps()) for game in (replays.PyramidReplay(1), replays.PyramidReplay(2))),
    *((game, game.steps()) for game in (replays.PyramidReplay(1, defense=True), replays.PyramidReplay(2, defense=True))),
    *((game, game.steps()) for game in (replays.PyramidReplay(1, 0), replays.PyramidReplay(1, 1))),
    *((coin, coin.steps()) for coin in (replays.CoinReplay(0, False), replays.CoinReplay(1, False))),
])
def test_playback_requires_each_frame_without_sending_duel_input(monkeypatch, playback, sequence):
    user = Mock()
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value
    monkeypatch.setattr(replays, "time", SimpleNamespace(monotonic=lambda: 0, sleep=lambda _: None))
    monkeypatch.setattr(replays, "zlib", SimpleNamespace(crc32=lambda value: value))

    def window(root, seconds, inspect, *, poll_ms=120):
        defense = isinstance(playback, replays.PyramidReplay) and playback.defense
        assert poll_ms == (50 if defense else 120)

        def frame(step, *, corrupt=False):
            _, box, crc, _ = step
            eight = isinstance(playback, replays.CoinReplay) or (
                isinstance(playback, replays.BattleReplay) and playback.case.row == 3 and not playback.case.no_defender
            )
            if isinstance(playback, replays.PyramidReplay):
                eight = playback.extra_turns is not None
            regions = {box: crc ^ int(corrupt)}
            if box == replays.DETAIL:
                regions[(15, 211, 217, 346)] = 0xB38022A6 if eight else replays.RECORDED[2][2]
            if box == replays.ATTACKER_ATK:
                regions[replays.DEFENDER_ATK] = 0x013101FA
            if step[0] in ("equip result", "Servant final field"):
                regions.update(playback.zones())
            if step[0] in ("Garnet on turn 3", "Garnet on turn 4"):
                regions.update(playback.field(step[0]))
            if step[0] == "resolved piles":
                regions.update(playback.pile_checks())
            if step[0] in replays.HAND_CHECKS:
                bottom, expected = replays.HAND_CHECKS[step[0]][2:]
                regions[bottom] = expected
            if damaged is not None and step == sequence[damaged] and damaged_box in regions:
                regions[damaged_box] ^= 1
            if step[3] == "Down":
                _, icon, selected, _ = replays.CONTINUE[4]
                regions[icon] = selected
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: regions.get(rect))
            user.reset_mock()
            done = inspect(user, 1, image)
            keys = [call.args[2] for call in user.PostMessageW.call_args_list if call.args[1] == 0x100]
            return done, keys

        for step in replays.OPEN:
            assert frame(step)[1] == [replays.KEYS[step[3]][0]]
        for index, step in enumerate(sequence):
            if index == damaged:
                assert frame(step, corrupt=damaged_box is None) == (None, [])
                break
            button = step[3]
            assert frame(step) == (None, [replays.KEYS[button][0]] if button else [])
        done, keys = frame(replays.OPEN[-1])
        assert keys == []
        return done

    monkeypatch.setattr(replays, "run_window", window)
    damaged = damaged_box = None
    replays.play(None, 2, playback)
    for damaged, step in enumerate(sequence):
        with pytest.raises(SystemExit) as exc:
            replays.play(None, 2, playback)
        assert str(exc.value) == f"timed out waiting for {step[0]}"
    if isinstance(playback, replays.BattleReplay):
        checks = [(0, (15, 211, 217, 346)), (len(sequence) - 1, (15, 211, 217, 346))]
        if not playback.case.no_defender:
            checks.append((len(sequence) - 3, replays.DEFENDER_ATK))
        for damaged, damaged_box in checks:
            with pytest.raises(SystemExit, match=f"timed out waiting for {sequence[damaged][0]}"):
                replays.play(None, 2, playback)
        for damaged in (7, 8, 9):
            damaged_box = replays.HAND_CHECKS[sequence[damaged][0]][2]
            with pytest.raises(SystemExit, match=f"timed out waiting for {sequence[damaged][0]}"):
                replays.play(None, 2, playback)
    if isinstance(playback, replays.PyramidReplay) and playback.extended:
        for damaged in (6, 7):
            label = sequence[damaged][0]
            for damaged_box, _ in playback.field(label):
                with pytest.raises(SystemExit, match=f"timed out waiting for {label}"):
                    replays.play(None, 2, playback)
    if isinstance(playback, replays.EquipReplay):
        damaged = len(sequence) - 2
        for damaged_box, _ in playback.zones():
            with pytest.raises(SystemExit, match="timed out waiting for equip result"):
                replays.play(None, 2, playback)
    if isinstance(playback, replays.ServantReplay):
        damaged = len(sequence) - 2
        for damaged_box, _ in playback.zones():
            with pytest.raises(SystemExit, match="timed out waiting for Servant final field"):
                replays.play(None, 2, playback)
    if isinstance(playback, replays.CoinReplay):
        damaged = len(sequence) - 3
        for damaged_box, _ in playback.pile_checks():
            with pytest.raises(SystemExit, match="timed out waiting for resolved piles"):
                replays.play(None, 2, playback)


@pytest.mark.parametrize("left_list", [False, True])
def test_retry_start_only_while_the_same_replay_is_selected(monkeypatch, left_list):
    user = Mock()
    image = Mock(height=384)
    screen = image.crop.return_value.convert.return_value
    now = 0
    monkeypatch.setattr(replays, "time", SimpleNamespace(monotonic=lambda: now, sleep=lambda _: None))
    monkeypatch.setattr(replays, "zlib", SimpleNamespace(crc32=lambda value: value))

    def window(root, seconds, inspect):
        nonlocal now

        def frame(step, row=None):
            _, box, crc, _ = step
            regions = {box: crc, (15, 211, 217, 346): row}
            if step[3] == "Down":
                _, icon, selected, _ = replays.CONTINUE[4]
                regions[icon] = selected
            screen.crop.side_effect = lambda rect: Mock(tobytes=lambda: regions.get(rect))
            user.reset_mock()
            inspect(user, 1, image)
            return [call.args[2] for call in user.PostMessageW.call_args_list if call.args[1] == 0x100]

        start, first = replays.LAST_TURN[:2]
        row = replays.RECORDED[2][2]
        accept = [replays.KEYS["A"][0]]
        for step in replays.OPEN:
            frame(step)
        assert frame(start, row) == accept
        now = 2.9
        assert frame(start, row) == []
        if left_list:
            assert frame(replays.LAST_TURN[3]) == []
        now = 3
        assert frame(start, row ^ 1) == []
        assert frame(start, row) == ([] if left_list else accept)
        now = 7
        assert frame(start, row) == []
        assert frame(first) == []
        now = 11
        assert frame(start, row) == []
        return True

    monkeypatch.setattr(replays, "run_window", window)
    replays.play(None, 2, replays.BattleReplay(battle.CASES[0]))
