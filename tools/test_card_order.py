"""Check the language-specific All Cards examples without a ROM."""

import sys

import card_sort
import check_card_order as order
import pytest


def pair(suffix, first):
    cards = [0, *first, *(i for i in range(1, card_sort.RECORD_COUNT) if i not in first)]
    ranks = [0] * len(cards)
    for position, index in enumerate(cards):
        ranks[index] = position
    forward, inverse = card_sort.filenames(suffix)
    return {forward: card_sort.TABLE.pack(*ranks), inverse: card_sort.TABLE.pack(*cards)}


@pytest.mark.parametrize(
    "language, suffix, indices, cids, edited_frame",
    [
        ("EN", "e", (2334, 2503, 2242), (7128, 7315, 6994, 4007), (4007, 7315, 7128, 6994)),
        ("SP", "s", (3391, 1387, 1848), (8315, 5839, 6443, 4007), (4007, 8315, 5839, 6443)),
    ],
)
def test_frame_priority(tmp_path, monkeypatch, language, suffix, indices, cids, edited_frame):
    edited = tmp_path / "edited.nds"
    original = pair(suffix, indices)
    changed = pair(suffix, (indices[1], indices[0], indices[2]))
    monkeypatch.setattr(order, "tables", lambda rom: changed if rom == edited else original)
    calls = []
    monkeypatch.setattr(order, "check_order", lambda *args: calls.append(args[2:]))
    order.check(tmp_path, edited, None, language=language)
    ranks, _ = card_sort.filenames(suffix)
    assert calls == [
        (original[ranks], cids, (4007, *cids[:3])),
        (changed[ranks], (cids[1], cids[0], *cids[2:]), edited_frame),
    ]

    with pytest.raises(SystemExit, match="sort tables changed"):
        order.check(tmp_path, edited, None, language="EN" if language == "SP" else "SP")
    changed["card_name_s.bin"] = b"unexpected"
    with pytest.raises(SystemExit, match="sort tables changed"):
        order.check(tmp_path, edited, None, language=language)
    assert len(calls) == 2


@pytest.mark.parametrize("option", ["--initial-abc", "--spells", "--frame-cid"])
def test_spanish_requires_pac(monkeypatch, capsys, option):
    monkeypatch.setattr(sys, "argv", ["check_card_order.py", "link", option, "mod", "--language", "SP"])
    with pytest.raises(SystemExit) as exc:
        order.main()
    assert exc.value.code == 2
    assert "--language SP requires the edited PAC ROM" in capsys.readouterr().err
