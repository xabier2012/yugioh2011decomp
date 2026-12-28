import struct

import ai_priority
import check_shift
import pytest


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
    rules = [ai_priority.Rule(i, cid, "check") for i, cid in enumerate([1, 2, 2])]
    with pytest.raises(ValueError):
        ai_priority.preferred(["a", "b", "c"], rules, a, b)


@pytest.mark.parametrize("entry", ["0x4000, 0x0, 0", "0x0, 0x10, 0", "0x0, 0x0, 16384", "..."])
def test_invalid_fields(entry):
    lines = [ai_priority.HEADER + "\n", "    { " + entry + ", check },\n", "};\n"]
    with pytest.raises(ValueError):
        ai_priority.parse(lines, 1)


def test_scan_relocations():
    start = 0x022C5900
    image = bytearray(0x02396CA0 - start)
    records = {}
    for site in (*check_shift.AI_SCAN_CALLERS, 0x02346F94):
        target = 0x02346D64 if site == 0x02346F94 else 0x02346F78
        delta = target - site - 4
        struct.pack_into("<HH", image, site - start, 0xF000 | (delta >> 12 & 2047), 0xF800 | (delta >> 1 & 2047))
        records[site] = "thumb_call", target, "overlay(5)"
    for base, count in check_shift.AI_TABLES:
        for site in range(base + 4, base + 8 * count, 8):
            struct.pack_into("<I", image, site - start, start + 1)
            records[site] = "load", start + 1, "overlay(5)"
    check_shift.check_ai_rules(start, image, records)
    for site in (*check_shift.AI_SCAN_CALLERS, 0x02346F94, 0x023946F0, 0x02396BA0):
        record = records.pop(site)
        with pytest.raises(SystemExit, match=f"{site:#010x}"):
            check_shift.check_ai_rules(start, image, records)
        records[site] = record
