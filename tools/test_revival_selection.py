"""Negative controls for the graveyard-to-field event sequence."""

import pytest
from check_revival_selection import SABER_BEETLE, check_transfer

# Same card ID, distinct instances 28 and 32.
FIRST = (14 << 23) | SABER_BEETLE
SECOND = (16 << 23) | SABER_BEETLE


def test_revival_instance_and_graveyard_order():
    events = [(26, 0x20020, 0x405C, 0x4000), (57, 0x4000, 32, 0)]
    check_transfer(events, SECOND, [FIRST, SECOND])
    for graveyard in ([], [SECOND, FIRST], [SECOND]):
        with pytest.raises(SystemExit):
            check_transfer(events, SECOND, graveyard)
    with pytest.raises(SystemExit):
        check_transfer(events, FIRST, [SECOND, FIRST])


@pytest.mark.parametrize("change", [
    [(26, 0x2001C, 0x401C, 0x4000)],
    [(26, 0x2001C, 0x401C, 0x4000), (57, 0x4000, 32, 0)],
    [(26, 0x2001C, 0x401C, 0x4006), (57, 0x4006, 28, 0)],
])
def test_revival_requires_both_events_in_the_expected_zone(change):
    with pytest.raises(SystemExit, match="transfer and placement"):
        check_transfer(change, FIRST, [FIRST])
