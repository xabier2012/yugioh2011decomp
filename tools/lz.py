#!/usr/bin/env python3
"""Read and reproduce the LZ10 and LZ11 members of BYYP archives.

    python tools/lz.py verify orig/baserom_eur.nds
    python tools/lz.py decompress member.lznclr palette.nclr
    python tools/lz.py compress --format lz11 palette.nclr build/member.lznclr

See docs/formats/pac.md. The game uses a 24-bit size even for an empty member.
"""

import argparse
import sys
from collections import Counter, defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

LZ10 = 0x10
LZ11 = 0x11
WINDOW = 4096
MAX_LENGTH = {LZ10: 18, LZ11: 0x10110}


def decompress(data: bytes) -> bytes:
    """Decode a complete member, rejecting truncated tokens and trailing bytes."""
    if len(data) < 4 or data[0] not in MAX_LENGTH:
        raise ValueError("expected an LZ10 or LZ11 header")
    size = int.from_bytes(data[1:4], "little")
    out = bytearray()
    pos = 4
    try:
        while len(out) < size:
            flags = data[pos]
            pos += 1
            for bit in range(7, -1, -1):
                if len(out) == size:
                    break
                if not flags & (1 << bit):
                    out.append(data[pos])
                    pos += 1
                    continue
                high = data[pos] >> 4
                if data[0] == LZ10:
                    length = high + 3
                elif high >= 2:
                    length = high + 1
                elif high == 0:
                    length = 17 + (data[pos] << 4) + (data[pos + 1] >> 4)
                    pos += 1
                else:
                    length = (
                        273
                        + ((data[pos] & 15) << 12)
                        + (data[pos + 1] << 4)
                        + (data[pos + 2] >> 4)
                    )
                    pos += 2
                distance = 1 + ((data[pos] & 15) << 8) + data[pos + 1]
                pos += 2
                if distance > len(out) or len(out) + length > size:
                    raise ValueError("LZ reference outside the output buffer")
                # Overlapping copies repeat the bytes already in the window.
                start = len(out) - distance
                part = out[start : start + length]
                if length > distance:
                    part = (part * ((length + distance - 1) // distance))[:length]
                out.extend(part)
    except IndexError as error:
        raise ValueError("truncated LZ stream") from error
    if pos != len(data):
        raise ValueError("trailing bytes after LZ stream")
    return bytes(out)


def reference(mode: int, length: int, distance: int) -> bytes:
    if mode == LZ10:
        code = length - 3
    elif length <= 16:
        code = length - 1
    elif length <= 272:
        return ((length - 17) << 12 | (distance - 1)).to_bytes(3, "big")
    else:
        return (0x10000000 | (length - 273) << 12 | (distance - 1)).to_bytes(4, "big")
    return (code << 12 | (distance - 1)).to_bytes(2, "big")


def compress(data: bytes, mode: int) -> bytes:
    """Greedy longest match, preferring the oldest start and skipping distance one."""
    if mode not in MAX_LENGTH or len(data) >= 1 << 24:
        raise ValueError("expected LZ10 or LZ11 and a 24-bit size")
    out = bytearray([mode])
    out.extend(len(data).to_bytes(3, "little"))
    starts = defaultdict(deque)
    pos = 0
    while pos < len(data):
        flags = len(out)
        out.append(0)
        for bit in range(7, -1, -1):
            if pos == len(data):
                break
            limit = min(MAX_LENGTH[mode], len(data) - pos)
            length = 2
            for start in starts.get(data[pos : pos + 3], ()):
                if start == pos - 1:
                    break
                if data[start + length] != data[pos + length]:
                    continue
                if (
                    length > 2
                    and data[start : start + length] != data[pos : pos + length]
                ):
                    continue
                distance = pos - start
                length += 1
                while length < limit and data[start + length] == data[pos + length]:
                    length += 1
                if length == limit:
                    break
            if length < 3:
                length = 1
                out.append(data[pos])
            else:
                out[flags] |= 1 << bit
                out.extend(reference(mode, length, distance))
            # Include starts inside references as well as literal positions.
            for index in range(pos, pos + length):
                if index >= WINDOW:
                    old = index - WINDOW
                    key = data[old : old + 3]
                    starts[key].popleft()
                    if not starts[key]:
                        del starts[key]
                starts[data[index : index + 3]].append(index)
            pos += length
    return bytes(out)


def verify_member(item: tuple[str, bytes]) -> int:
    name, data = item
    try:
        if compress(decompress(data), data[0]) != data:
            raise ValueError("recompressed bytes differ")
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    return data[0]


def verify(rom: Path) -> None:
    from pac import nitrofs_files, parse_pac

    members = (
        (f"{path}/{name}", data)
        for path, archive in nitrofs_files(rom.read_bytes()).items()
        if path.endswith(".pac")
        for name, data in parse_pac(archive)
        if Path(name).suffix.lower().startswith(".lz")
    )
    with ProcessPoolExecutor(max_workers=4) as pool:
        counts = Counter(pool.map(verify_member, members, chunksize=32))
    if not counts:
        raise ValueError("no compressed members found")
    print(f"Byte-identical members: {counts[LZ10]} LZ10, {counts[LZ11]} LZ11")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser(
        "verify", help="recompress all .lz* members and compare bytes"
    )
    check.add_argument("rom", type=Path)
    for action in ("compress", "decompress"):
        sub = commands.add_parser(action)
        sub.add_argument("source", type=Path)
        sub.add_argument("output", type=Path)
        if action == "compress":
            sub.add_argument("--format", choices=("lz10", "lz11"), required=True)
    args = parser.parse_args()
    if args.command == "verify":
        verify(args.rom)
        return
    source = args.source.read_bytes()
    if args.command == "decompress":
        output = decompress(source)
    else:
        output = compress(source, LZ10 if args.format == "lz10" else LZ11)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"lz: {error}")
