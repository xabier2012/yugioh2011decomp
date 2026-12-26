"""Locate the turn and query fields inside overlay 3's linked DuelState."""


def turn_state(addresses):
    """The LP check reads the active side at offset 0x34 in this block."""
    return addresses["gDuelState"] + 0x3080


def query_state(addresses):
    """Text_Get reads the token count at offset 0x38 in this block."""
    return addresses["gDuelState"] + 0x3100
