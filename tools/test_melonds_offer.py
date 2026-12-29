"""Check the English fortune purchase sequence without a ROM or native window."""

import check_melonds_offer as offer
import pytest


def frame(check, *, text=0, row=None, dp=None, radar=0):
    return check.step(text, radar, row is not None, offer.BALANCES.get(dp), row)


@pytest.mark.parametrize("back_first", [False, True])
def test_menu_only_stops_before_payment(back_first):
    check = offer.Offer(50, back_first, False)
    assert frame(check, row=offer.FIRST, dp=100) is None
    assert frame(check, text=offer.QUOTES[50]) == "A"
    if back_first:
        assert frame(check, row=offer.BACK, dp=100) == "Up"
        assert frame(check, row=offer.BACK, dp=100) is None
    assert frame(check, row=offer.FIRST, dp=100) == "done"


def test_reject_other_price_and_wrong_cursor():
    check = offer.Offer(75, False, True)
    with pytest.raises(SystemExit, match="price"):
        frame(check, text=offer.QUOTES[50])
    frame(check, text=offer.QUOTES[75])
    with pytest.raises(SystemExit, match="highlight"):
        frame(check, row=offer.BACK, dp=100)


def purchase(price, initial=100, *, back_first=False):
    check = offer.Offer(price, back_first, True, initial)
    assert frame(check, text=offer.QUOTES[price]) == "A"
    if not back_first:
        assert frame(check, row=offer.FIRST, dp=initial) == "Down"
        assert frame(check, row=offer.FIRST, dp=initial) is None
    assert frame(check, row=offer.BACK, dp=initial) == "A"
    assert frame(check, text=offer.CANCELLED, row=offer.BACK, dp=initial) is None
    assert frame(check, text=offer.CANCELLED) == "A"
    assert frame(check, text=offer.QUOTES[price]) is None
    assert frame(check, radar=0xE0DB0E4A) == "A"
    assert frame(check, text=offer.QUOTES[price]) == "A"
    if back_first:
        assert frame(check, row=offer.BACK, dp=25) is None
        assert frame(check, row=offer.BACK, dp=initial) == "Up"
        assert frame(check, row=offer.BACK, dp=initial) is None
    assert frame(check, row=offer.FIRST, dp=25) is None
    assert frame(check, row=offer.FIRST, dp=initial) == "A"
    return check


def test_back_first_rejects_payment_on_cancel():
    check = offer.Offer(50, True, True)
    assert frame(check, text=offer.QUOTES[50]) == "A"
    assert frame(check, row=offer.BACK, dp=100) == "A"
    with pytest.raises(SystemExit, match="after selecting Back"):
        frame(check, text=offer.PAID, dp=50)


@pytest.mark.parametrize("reopen", [False, True])
def test_back_first_checks_both_highlights(reopen):
    check = offer.Offer(50, True, True)
    assert frame(check, text=offer.QUOTES[50]) == "A"
    if reopen:
        assert frame(check, row=offer.BACK, dp=100) == "A"
        assert frame(check, text=offer.CANCELLED) == "A"
        assert frame(check, radar=0xE0DB0E4A) == "A"
        assert frame(check, text=offer.QUOTES[50]) == "A"
    with pytest.raises(SystemExit, match="highlight"):
        frame(check, row=offer.FIRST, dp=100)


def test_exact_payment_leaves_zero():
    check = purchase(50, initial=50)
    for _ in range(2):
        assert frame(check, dp=0) is None
    assert frame(check, text=offer.PAID) == "done"


@pytest.mark.parametrize("back_first", [False, True])
def test_refusal_requires_the_edited_reply_and_unchanged_balance_on_return(back_first):
    check = purchase(75, initial=50, back_first=back_first)
    assert frame(check, text=offer.CANCELLED, dp=50) is None
    assert frame(check, text=offer.REFUSED, row=offer.FIRST, dp=50) is None
    assert frame(check, text=offer.REFUSED, dp=50) == "A"
    assert frame(check, row=offer.FIRST, dp=50) is None
    assert frame(check, radar=0xE0DB0E4A) == "A"
    assert frame(check, text=offer.QUOTES[75]) == "A"
    if back_first:
        assert frame(check, row=offer.BACK, dp=50) == "Up"
    assert frame(check, row=offer.FIRST, dp=0) is None
    assert frame(check, row=offer.FIRST, dp=50) == "done"


@pytest.mark.parametrize("reply", [offer.PAID, offer.REFUSED])
def test_refusal_cannot_spend_dp(reply):
    check = purchase(75, initial=50)
    with pytest.raises(SystemExit, match="insufficient DP|balance during refusal"):
        frame(check, text=reply, dp=0)


@pytest.mark.parametrize(("price", "remaining"), [(50, 50), (75, 25)])
@pytest.mark.parametrize("back_first", [False, True])
def test_purchase_requires_debit_and_reply(price, remaining, back_first):
    check = purchase(price, back_first=back_first)
    assert frame(check, dp=100) is None
    assert frame(check, dp=remaining) is None
    assert frame(check, dp=remaining) is None
    assert frame(check) is None
    assert frame(check, text=offer.PAID) == "done"


@pytest.mark.parametrize("samples", [[], [100, 100], [50, 50], [25], [25, None, 25], [25, 25, 100]])
def test_wrong_or_transient_balance(samples):
    check = purchase(75)
    for dp in samples:
        frame(check, dp=dp)
    with pytest.raises(SystemExit, match="25 DP"):
        frame(check, text=offer.PAID)


def test_balance_only_counts_after_menu_closes():
    check = purchase(50)
    for _ in range(2):
        frame(check, dp=50, row=offer.FIRST)
    with pytest.raises(SystemExit, match="50 DP"):
        frame(check, text=offer.PAID)
