import struct

import ai_priority
import check_shift
import pytest


def test_extra_priority(tmp_path):
    lines = ai_priority.EXTRA.read_text("utf8").splitlines(keepends=True)
    labels = {0x202E: "Ptera", 0x20CE: "Stauriko", 0x0DB0: "Shift Down"}
    for cid in (0x20CE, 0x0DB0):
        edited = ai_priority.replace_target(lines, 0x202E, cid, labels)
        assert ai_priority.replace_target(edited, cid, 0x202E, labels) == lines
    for old, new in ((0x20CE, 0x0DB0), (0x202E, 0x217A), (0x202E, 0xFFFF), (0x202E, 0x1234)):
        with pytest.raises(ValueError):
            ai_priority.replace_target(lines, old, new, labels)
    pos = lines.index("    0x202E,\n")
    for bad in ([], [lines[pos - 1]], ["    0x217B,\n"], ["    OTHER,\n"]):
        with pytest.raises(ValueError, match="expected"):
            ai_priority.replace_target(lines[:pos] + bad + lines[pos + 1:], 0x202E, 0x20CE, labels)
    path = tmp_path / "list.c"
    raw = "".join(lines).replace("\n", "\r\n").encode()
    path.write_bytes(raw)
    ai_priority.apply_preview(path, raw, "\r\n", edited, "replace target", False)
    assert path.read_bytes() == raw
    ai_priority.apply_preview(path, raw, "\r\n", edited, "replace target", True)
    assert path.read_bytes() == "".join(edited).replace("\n", "\r\n").encode()
    with pytest.raises(ValueError, match="source changed"):
        ai_priority.apply_preview(path, raw, "\r\n", lines, "replace target", True)


def test_optional_rule_stays_outside_reordering():
    lines = ai_priority.SOURCE.read_text("utf8").splitlines(keepends=True)
    rules = ai_priority.parse(lines)
    assert all(rule.cid != 0x16D3 for rule in rules)
    start = lines.index("#if AI_PLAY_DD_DESIGNATOR\n")
    edited = ai_priority.preferred(lines, rules, rules[-1].cid, 0x20A0)
    assert edited[start:] == lines[start:]
    lines[start + 1] = lines[start + 1].replace("0x16D3", "0x169D")
    with pytest.raises(ValueError, match="unrecognized rule"):
        ai_priority.parse(lines)


def test_main_rules():
    lines = ai_priority.SOURCE.read_text("utf8").splitlines(keepends=True)
    rules = ai_priority.parse(lines)
    assert len({r.cid for r in rules}) == 1183
    assert len({r.callback for r in rules}) == 460
    assert rules[34].cid == 0x20A0 and rules[1208].cid == 0x1AA7
    changed = ai_priority.preferred(lines, rules, 0x1AA7, 0x20A0)
    assert sum(a != b for a, b in zip(lines, changed, strict=True)) == 2
    new = ai_priority.parse(changed)
    assert new[34].callback == rules[1208].callback
    assert new[1208].callback == rules[34].callback
    assert ai_priority.preferred(changed, new, 0x1AA7, 0x20A0) == changed
    assert ai_priority.preferred(changed, new, 0x20A0, 0x1AA7) == lines


@pytest.mark.parametrize("a,b", [(1, 1), (0, 1), (1, 2)])
def test_ambiguous_swap(a, b):
    rules = [ai_priority.Rule(i, cid, "check", 0) for i, cid in enumerate([1, 2, 2])]
    with pytest.raises(ValueError):
        ai_priority.preferred(["a", "b", "c"], rules, a, b)


@pytest.mark.parametrize("entry", ["0x4000, 0x0, 0", "0x0, 0x10, 0", "0x0, 0x0, 16384", "0x0, 0x0, 010", "..."])
def test_invalid_fields(entry):
    lines = [ai_priority.HEADER + "\n", "    { " + entry + ", check },\n", "};\n"]
    with pytest.raises(ValueError):
        ai_priority.parse(lines, 1)


def test_effect_modes():
    lines = ai_priority.SOURCE.read_text("utf8").splitlines(keepends=True)
    rules = ai_priority.parse(lines)
    matching = [r for r in rules if r.callback == "DuelAI_CheckEffectMode"]
    assert len(matching) == 30
    for rule in matching:
        for mode in (0, 6, 39):
            changed = ai_priority.effect_mode(lines, rules, rule.cid, mode)
            parsed = ai_priority.parse(changed)
            assert parsed == [r._replace(param=mode) if r == rule else r for r in rules]
            assert ai_priority.effect_mode(changed, parsed, rule.cid, rule.param) == lines
    for cid, mode in [(0x14D0, -1), (0x14D0, 7), (0x14D0, 16384), (0x20A0, 39), (0, 39)]:
        with pytest.raises(ValueError):
            ai_priority.effect_mode(lines, rules, cid, mode)
    with pytest.raises(ValueError, match="2 main rules"):
        ai_priority.effect_mode(lines, rules + [matching[0]], matching[0].cid, 39)
    with pytest.raises(ValueError, match="effect-target"):
        ai_priority.minimum(lines, rules, 0x14D0, 39)


def test_shared_predicate():
    lines = ai_priority.SOURCE.read_text("utf8").splitlines(keepends=True)
    rules = ai_priority.parse(lines)
    matching = [r for r in rules if r.callback == "DuelAI_HasEnoughEffectTargets"]
    assert len(matching) == 49
    editable = 0
    for rule in matching:
        if sum(r.cid == rule.cid for r in rules) > 1:
            with pytest.raises(ValueError, match="2 main rules"):
                ai_priority.minimum(lines, rules, rule.cid, 14)
            continue
        changed = ai_priority.minimum(lines, rules, rule.cid, 14)
        parsed = ai_priority.parse(changed)
        assert ai_priority.unique(parsed, rule.cid) == rule._replace(param=14)
        assert ai_priority.minimum(changed, parsed, rule.cid, rule.param) == lines
        editable += 1
    assert editable == 45


def test_target_minimum():
    lines = ai_priority.SOURCE.read_text("utf8").splitlines(keepends=True)
    rules = ai_priority.parse(lines)
    for count in (1, 15, 16, 16383):
        changed = ai_priority.minimum(lines, rules, 0x20A0, count)
        new = ai_priority.parse(changed)
        assert new == rules[:34] + [rules[34]._replace(param=count)] + rules[35:]
        assert ai_priority.minimum(changed, new, 0x20A0, count) == changed
        assert ai_priority.minimum(changed, new, 0x20A0, rules[34].param) == lines
    for cid, count in [(0x20A0, -1), (0x20A0, 16384), (0x1AA7, 1), (0x2054, 1), (0, 1)]:
        with pytest.raises(ValueError):
            ai_priority.minimum(lines, rules, cid, count)
    with pytest.raises(ValueError, match="2 main rules"):
        ai_priority.minimum(lines, rules + [rules[34]], 0x20A0, 2)


@pytest.mark.parametrize("boundary,site,target", [
    (0x022DCD6C, 0x022DCEBC, 0x022DCB6C),
    (0x0230EAE8, 0x0230EAF6, 0x0230EA28), (0x0230EB00, 0x0230EB20, 0x0230EAE8),
    (0x0230EA28, 0x0230E9D2, 0x0230EA28), (0x0230EA28, 0x0230EBA0, 0x0230E8CC),
    (0x0230C8D4, 0x0230C8A0, 0x0230C8D4), (0x0230C8D4, 0x0230C900, 0x0230C764),
])
def test_missing_summon_crossing(monkeypatch, boundary, site, target):
    monkeypatch.setattr(check_shift, "SUMMON_CROSSINGS", {boundary: 1})
    start = min(boundary - 0x170, site, target)
    image = bytearray(max(site, target) - start + 4)
    delta = target - site - 4
    struct.pack_into("<HH", image, site - start, 0xF000 | (delta >> 12 & 2047), 0xF800 | (delta >> 1 & 2047))
    with pytest.raises(SystemExit, match=f"{site:#010x}.*{target:#010x}"):
        check_shift.check_summon_crossings(start, image, {})
    check_shift.check_summon_crossings(start, image, {site: ("thumb_call", target, "overlay(5)")})


def test_scan_relocations():
    start = 0x022C5900
    image = bytearray(0x02396CA0 - start)
    records = {}
    calls = [(site, 0x02346F78) for site in check_shift.AI_SCAN_CALLERS]
    calls.append((0x02346F94, 0x02346D64))
    calls.extend(check_shift.AI_HAND_CALLS)
    calls.extend(check_shift.AI_SCORE_CALLS)
    calls.extend(check_shift.AI_FUSION_CALLS)
    for site, target in calls:
        delta = target - site - 4
        struct.pack_into("<HH", image, site - start, 0xF000 | (delta >> 12 & 2047), 0xF800 | (delta >> 1 & 2047))
        records[site] = "thumb_call", target, "overlay(5)"
    for site in check_shift.AI_SCORE_POINTERS:
        struct.pack_into("<I", image, site - start, 0x0235DF75)
        records[site] = "load", 0x0235DF75, "overlay(5)"
    for base, count in check_shift.AI_TABLES:
        for site in range(base + 4, base + 8 * count, 8):
            struct.pack_into("<I", image, site - start, start + 1)
            records[site] = "load", start + 1, "overlay(5)"
    check_shift.check_ai_rules(start, image, records)
    with pytest.raises(SystemExit, match="AI hand"):
        check_shift.check_ai_hand_calls(start, image, 4)
    for site in (0x02387878, 0x0234238E, 0x02313A34, 0x02342214, *check_shift.AI_SCAN_CALLERS,
                 0x02346F94, 0x023946F0, 0x02396BA0):
        record = records.pop(site)
        with pytest.raises(SystemExit, match=f"{site:#010x}"):
            check_shift.check_ai_rules(start, image, records)
        records[site] = record
