"""Inspect or change field returns in one unpacked BYYP replay entry."""

import argparse
import struct
from pathlib import Path
from typing import NamedTuple

# Record widths from the writer at 0x0219E59C, indexed by the low seven bits.
WIDTHS = (0, 4, 4, 3, 4, 6, 1, 2, 2, 2, 2, 2, 2, 3, 5, 5, 1, 1, 1)
DESTINATIONS = {"hand": 3, "deck": 4}


class Return(NamedTuple):
    offset: int
    action: str
    side: int
    zone: int


def returns(data: bytes) -> list[Return]:
    """Walk action boundaries, preserving unrelated records and external padding."""
    if len(data) < 0x243:
        raise ValueError("Incomplete replay header")
    length, relative = struct.unpack_from("<II", data)
    start = relative + 4
    if start != 0x243 + sum(struct.unpack_from("<4H", data, 0x238)):
        raise ValueError("First action does not follow the packed decks")
    if not start < length <= min(len(data), 0xEFC):
        raise ValueError("Invalid replay length or action offset")
    found = []
    pos = start
    while pos < length:
        tag = data[pos] & 0x7F
        # The ninth bit of a list index occupies bit 6 of the tag.
        if 0x49 <= tag <= 0x4C:
            tag &= 0x3F
        if not 0 < tag < len(WIDTHS):
            raise ValueError(f"Unknown action at {pos:#x}")
        if pos + WIDTHS[tag] > length:
            raise ValueError(f"Truncated action at {pos:#x}")
        if tag == 18:
            if pos + 1 != length:
                raise ValueError("Data after the replay end marker")
            return found
        if data[pos] == 4:
            action, location = struct.unpack_from("<BH", data, pos + 1)
            # Only direct field slots. Leave other piles and subindices opaque.
            if action in (3, 4) and location < 22:
                found.append(Return(pos, "hand" if action == 3 else "deck", location & 1, location >> 1))
        pos += WIDTHS[tag]
    raise ValueError("Missing replay end marker")


def change(data: bytes, offset: int, *, action=None, side=None, zone=None) -> bytes:
    record = next((r for r in returns(data) if r.offset == offset), None)
    if record is None:
        raise ValueError(f"No direct field return at {offset:#x}")
    action = record.action if action is None else action
    side = record.side if side is None else side
    zone = record.zone if zone is None else zone
    if action not in DESTINATIONS or side not in (0, 1) or zone not in range(11):
        raise ValueError("Expected hand or deck, side 0 or 1 and zone 0 through 10")
    payload = struct.pack("<BH", DESTINATIONS[action], side | zone << 1)
    return data[: offset + 1] + payload + data[offset + 4 :]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("entry", type=Path, help="single list entry including its length word")
    parser.add_argument("--offset", type=lambda s: int(s, 0), help="byte offset printed by the listing")
    parser.add_argument("--action", choices=DESTINATIONS)
    parser.add_argument("--side", type=int, choices=(0, 1))
    parser.add_argument("--zone", type=int, choices=range(11))
    parser.add_argument("--output", type=Path, help="new file for the edited entry")
    args = parser.parse_args()
    editing = any(value is not None for value in (args.action, args.side, args.zone))
    if (args.offset is not None) != editing or (args.output is not None) != editing:
        parser.error("editing requires --offset, --output and at least one of --action, --side or --zone")
    try:
        data = args.entry.read_bytes()
        if editing:
            data = change(data, args.offset, action=args.action, side=args.side, zone=args.zone)
            with args.output.open("xb") as out:
                out.write(data)
        for record in returns(data):
            print(f"{record.offset:#x}  {record.action}  side {record.side}  zone {record.zone}")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
