"""Binary YQ puzzle records used by tools/ydq.py. See docs/formats/ydq.md."""

import json
import struct

HEADER = struct.Struct("<2sHH")
WORD = struct.Struct("<H")
PARAM = struct.Struct("<I")
CARD = struct.Struct("<HB")
ACTION = struct.Struct("<BHBBH")
SLOTS = 11
ZONES = ("hand", "extra", "deck", "graveyard", "banished")
ACTION_TYPES = {3: "ONLYFACE", 10: "EQUIPMENT", 12: "CAPTURED"}
TYPE_CODES = {name: code for code, name in ACTION_TYPES.items()}
FIELD_KEYS = {"slot", "cid", "face", "turn", "owner", "flags", "param"}
ACTION_KEYS = {"type", "dst_player", "dst_location", "param"}


def flag_names(slot: int) -> tuple[str, str, str]:
    return ("PARTICULAR", "SPECIALSUMMONED", "TRAPMONSTER" if slot < 5 else "CAPTURED")


def parse(data: bytes) -> dict:
    """Read the two player masks and their variable-length records."""
    pos = 0

    def read(record: struct.Struct) -> tuple:
        nonlocal pos
        if pos + record.size > len(data):
            raise ValueError(f"truncated YQ record at {pos:#x}")
        fields = record.unpack_from(data, pos)
        pos += record.size
        return fields

    byte = struct.Struct("<B")
    magic, lp0, lp1 = read(HEADER)
    if magic != b"YQ":
        raise ValueError("expected binary YQ header")
    players = []
    for side, lp in enumerate((lp0, lp1)):
        (mask,) = read(WORD)
        field = []
        for slot in range(SLOTS):
            if not mask & (1 << slot):
                continue
            cid, attr = read(CARD)
            if attr & 0x80:
                raise ValueError("unsupported YQ field attribute")
            field.append(
                {
                    "slot": slot,
                    "cid": cid,
                    "face": attr & 1,
                    "turn": (attr >> 1) & 1,
                    "owner": side ^ ((attr >> 2) & 1),
                    "flags": [
                        name
                        for bit, name in enumerate(flag_names(slot), 3)
                        if attr & (1 << bit)
                    ],
                    "param": read(PARAM)[0] if attr & 0x40 else None,
                }
            )
        player = {"lp": lp, "field": field}
        for bit, name in enumerate(ZONES, SLOTS):
            count = read(byte)[0] if mask & (1 << bit) else 0
            player[name] = [read(WORD)[0] for _ in range(count)]
        players.append(player)
    actions = []
    for _ in range(read(byte)[0]):
        kind, src, dst_player, dst_location, param = read(ACTION)
        if kind not in ACTION_TYPES:
            raise ValueError(f"unsupported YQ action {kind}")
        action = {"type": ACTION_TYPES[kind]}
        if kind == 3:
            action["src_cid"] = src
        else:
            action.update(src_player=src & 255, src_location=src >> 8)
        action.update(dst_player=dst_player, dst_location=dst_location, param=param)
        actions.append(action)
    if pos != len(data):
        raise ValueError("trailing bytes in YQ puzzle")
    return {"players": players, "actions": actions}


def integer(value: object, key: str, high: int, low: int = 0) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"expected {key} in {low}..{high}")
    return value


def check_keys(value: object, keys: set[str], label: str) -> None:
    if not isinstance(value, dict) or value.keys() != keys:
        raise ValueError(f"expected {label} with fields {', '.join(sorted(keys))}")


def card_id(value: object, cids: set[int] | None) -> int:
    cid = integer(value, "CID", 0x3FFF, 1)
    if cids is not None and cid not in cids:
        raise ValueError(f"unknown card ID {cid}")
    return cid


def pack_player(player: dict, side: int, cids: set[int] | None) -> bytes:
    field = player["field"]
    if not isinstance(field, list) or len(field) > SLOTS:
        raise ValueError("expected a field array with up to 11 cards")
    slots = {}
    mask = 0
    for card in field:
        check_keys(card, FIELD_KEYS, "field card")
        slot = integer(card["slot"], "slot", SLOTS - 1)
        if slot in slots:
            raise ValueError(f"duplicate field slot {slot}")
        attr = integer(card["face"], "face", 1)
        attr |= integer(card["turn"], "turn", 1) << 1
        attr |= (integer(card["owner"], "owner", 1) ^ side) << 2
        flags = card["flags"]
        names = flag_names(slot)
        if (
            not isinstance(flags, list)
            or any(flag not in names for flag in flags)
            or len(set(flags)) != len(flags)
        ):
            raise ValueError(f"invalid flags for slot {slot}")
        for flag in flags:
            attr |= 1 << (3 + names.index(flag))
        extra = b""
        if card["param"] is not None:
            attr |= 0x40
            extra = PARAM.pack(integer(card["param"], "field param", 0xFFFFFFFF))
        slots[slot] = CARD.pack(card_id(card["cid"], cids), attr) + extra
        mask |= 1 << slot

    body = bytearray()
    for slot in sorted(slots):
        body.extend(slots[slot])
    for bit, zone in enumerate(ZONES, SLOTS):
        cards = player[zone]
        limit = 15 if zone == "extra" else 75
        if not isinstance(cards, list) or len(cards) > limit:
            raise ValueError(f"expected a {zone} array with up to {limit} cards")
        if not cards:
            continue
        mask |= 1 << bit
        body.append(len(cards))
        for cid in cards:
            body.extend(WORD.pack(card_id(cid, cids)))
    if len(player["hand"]) + len(player["deck"]) > 60:
        raise ValueError("hand and deck exceed 60 cards")
    return WORD.pack(mask) + body


def pack_action(action: dict, cids: set[int] | None) -> bytes:
    if not isinstance(action, dict) or action.get("type") not in ACTION_TYPES.values():
        raise ValueError("unknown YQ action type")
    kind = TYPE_CODES[action["type"]]
    if kind == 3:
        check_keys(action, ACTION_KEYS | {"src_cid"}, "action")
        src = card_id(action["src_cid"], cids)
    else:
        check_keys(action, ACTION_KEYS | {"src_player", "src_location"}, "action")
        src = integer(action["src_player"], "source player", 1)
        src |= integer(action["src_location"], "source location", 11) << 8
    return ACTION.pack(
        kind,
        src,
        integer(action["dst_player"], "destination player", 1),
        integer(action["dst_location"], "destination location", 11),
        integer(action["param"], "action param", 65535),
    )


def pack(puzzle: dict, cids: set[int] | None = None) -> bytes:
    check_keys(puzzle, {"players", "actions"}, "puzzle")
    players = puzzle["players"]
    if not isinstance(players, list) or len(players) != 2:
        raise ValueError("expected two players")
    lp = []
    for player in players:
        check_keys(player, {"lp", "field", *ZONES}, "player")
        lp.append(integer(player["lp"], "LP", 65535, 1))
    output = bytearray(HEADER.pack(b"YQ", *lp))
    for side, player in enumerate(players):
        try:
            output.extend(pack_player(player, side, cids))
        except ValueError as error:
            raise ValueError(f"player {side}: {error}") from error
    actions = puzzle["actions"]
    if not isinstance(actions, list) or len(actions) > 3:
        raise ValueError("expected up to three actions")
    output.append(len(actions))
    for action in actions:
        output.extend(pack_action(action, cids))
    return bytes(output)


def export_json(data: bytes) -> str:
    puzzle = parse(data)
    if pack(puzzle) != data:
        raise ValueError("noncanonical YQ puzzle layout")
    return json.dumps(puzzle, indent=2) + "\n"


def unique_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key}")
        result[key] = value
    return result


def build_json(text: str, cids: set[int]) -> bytes:
    return pack(json.loads(text, object_pairs_hook=unique_keys), cids)
