"""Exercise the two-deck control and the scoring trace without a ROM."""

import struct

import check_salida
import pac
import pytest
from check_deck_redirect import DECK
from check_fusion_choice import check_scores, fusion_files


@pytest.mark.parametrize("flags", [
    ["--summon-turn", "5"],
    ["--fusion-rom", "two.nds"],
    ["--reply-rom", "other.nds", "--summon-turn", "5"],
    ["--fusion-rom", "two.nds", "--summon-turn", "3"],
])
def test_ai_placement_requires_a_two_target_summon(monkeypatch, flags):
    monkeypatch.setattr("sys.argv", ["check", "link", "--fusion-first", "--ai-placement", *flags])
    with pytest.raises(SystemExit) as exc:
        check_salida.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("flag", ["--dark-blade", "--missing-material", "--require-materials"])
def test_field_comparison_requires_stock_recipe(monkeypatch, flag):
    monkeypatch.setattr("sys.argv", ["check", "link", "--avoid-field-materials", flag])
    with pytest.raises(SystemExit) as exc:
        check_salida.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("flag", ["--wait-for-fusion", "--require-materials", "--avoid-field-materials"])
def test_retry_probe_expects_original_effect_callback(monkeypatch, flag):
    monkeypatch.setattr("sys.argv", ["check", "link", "--strict-retry", flag])
    with pytest.raises(SystemExit) as exc:
        check_salida.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("flags", [["--mode", "39"], ["--minimum-rows", "13"], ["--fusion-first"]])
def test_flexible_cap_requires_original_opening(monkeypatch, flags):
    monkeypatch.setattr("sys.argv", ["check", "link", "--flexible-cap", "1", *flags])
    with pytest.raises(SystemExit) as exc:
        check_salida.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("flags", [["--mode", "39"], ["--minimum-rows", "13"], ["--fusion-first"], ["--wait-for-fusion"]])
@pytest.mark.parametrize("probe", [["--elemental-heroes"], ["--max-summons", "1"], ["--summon-position", "0"]])
def test_dreadmaster_probe_requires_original_opening(monkeypatch, flags, probe):
    monkeypatch.setattr("sys.argv", ["check", "link", *probe, *flags])
    with pytest.raises(SystemExit) as exc:
        check_salida.main()
    assert exc.value.code == 2


def test_fusion_rom_isolates_both_substitutions(tmp_path):
    def archive(material, fusion):
        data = bytearray(100)
        struct.pack_into("<H", data, 8, 40)
        struct.pack_into("<H", data, 28, material)
        struct.pack_into("<4H", data, 90, 3, fusion, 6454, 6454)
        return pac.pack_pac([("rpg026_8_sarida.ydc", bytes(data))])

    files = {DECK: archive(5581, 6454)}
    link = b"link" + files[DECK]
    path = tmp_path / "edited.nds"
    path.write_bytes(b"link" + archive(5582, 6204))
    both, missing = fusion_files(files, link, path)
    assert both[DECK] == archive(5582, 6204)
    assert missing[DECK] == archive(5581, 6204)
    assert files[DECK] == archive(5581, 6454)
    for wrong in (link, b"link" + missing[DECK], b"edit" + both[DECK]):
        path.write_bytes(wrong)
        with pytest.raises(SystemExit, match="only Salida"):
            fusion_files(files, link, path)


def test_projection_and_resolution_must_agree():
    trace = []
    for tick in (84, 122):
        trace.extend([(tick, "row", 0), (tick, "score", 204200), (tick, "row", 1), (tick, "score", 203800),
                      (tick, "choice", 0, (0x1480583C, 0x15005936, 0x15805936))])
    check_scores(trace, True, False)
    with pytest.raises(SystemExit, match="Future Fusion"):
        check_scores(trace, False, False)
    trace[-1] = (122, "choice", 1, trace[-1][-1])
    with pytest.raises(SystemExit, match="Future Fusion"):
        check_scores(trace, True, False)
