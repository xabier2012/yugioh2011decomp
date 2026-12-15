#!/usr/bin/env python3
"""Read, rebuild and verify Konami PAC archives (Data_arc_pac/*.pac).

Format (verified on BYYP, see docs/formats/pac.md):
  * Name area: chunks of 0x200 bytes, each starting with a 3-byte header:
      - `{u16 used_bytes, u8 0}` when names and table fit in a single chunk
        (used_bytes counts the header, the entries and the terminating zero);
      - `{u16 0, u8 chunk_count}` in every name chunk otherwise.
    Entries are `{u8 len, u8 xor_of_name_bytes, char name[len]}` until a zero length byte.
  * Table: right after the names (offset used_bytes) in single-chunk archives, otherwise at
    the next 0x200 boundary. Blocks of an 8-byte head `{u16 0, u16 count, u32 0}`
    (count 0xFFFF = 63 entries and another block follows) followed by offset/size pairs;
    each block ends on a 0x200 boundary.
  * Data starts at the first 0x200 boundary after the table; offsets are relative to it.
    Members with .lz* extensions use LZ10 (0x10) or LZ11 (0x11).

Usage:
    python tools/pac.py list    orig/baserom_eur.nds [--pac bin2.pac]
    python tools/pac.py extract orig/baserom_eur.nds extract/eur_pac
    python tools/pac.py verify  orig/baserom_eur.nds
    python tools/pac.py pack extract/eur/files/Data_arc_pac/bin2.pac extract/eur_pac/Data_arc_pac/bin2 build/bin2.pac
"""

import argparse
import json
import operator
import os
import re
import struct
import sys
from functools import reduce
from pathlib import Path

CHUNK = 0x200
PLAIN_GRAPHICS = {".5bg": b"NTBG", ".5pl": b"NTPL"}
PALETTE_SUFFIXES = (".lznclr.csv", ".lz5bg.csv", ".lz5tx.csv", ".5bg.csv", ".5pl.csv")
MAP_SUFFIXES = (".lz5bg.map.csv", ".5bg.map.csv")
BG_TILE_SUFFIXES = (".lz5bg.png", ".5bg.png")
CHARACTER_SUFFIXES = (".lzncgr.png", ".lzncbr.png")
TEXTURE_SUFFIX = ".lz5tx.png"
BLOCK_SUFFIX = ".lz5tx.map.csv"
SCREEN_SUFFIX = ".lznscr.map.csv"
CELL_SUFFIX = ".lzncer.csv"
ANIMATION_SUFFIX = ".lznanr.csv"
MULTICELL_SUFFIXES = (".lznmcr.csv", ".lznmar.csv")
NARC_SUFFIX = ".narc.lz"
NSB_PATTERN = "*.lznsb??"
RPG_MES_SUFFIX = ".lzmes.jsonl"
RPG_WS_SUFFIX = ".lzws"
PAIRS_PER_CHUNK = 63
MORE_PAIRS = 0xFFFF
INDEX_BLOCKS = 64
NAME_HEADER = struct.Struct("<HB")
TABLE_HEADER = struct.Struct("<HHI")
ENTRY = struct.Struct("<II")


def name_check(raw: bytes) -> int:
    return reduce(operator.xor, raw, 0)


def u16(b: bytes, o: int) -> int:
    return struct.unpack_from("<H", b, o)[0]


def u32(b: bytes, o: int) -> int:
    return struct.unpack_from("<I", b, o)[0]


def nitrofs_files(rom: bytes) -> dict[str, bytes]:
    """Return {path: data} for every NitroFS file."""
    fnt_off, fnt_size = u32(rom, 0x40), u32(rom, 0x44)
    fat_off = u32(rom, 0x48)
    fnt = rom[fnt_off : fnt_off + fnt_size]
    out: dict[str, bytes] = {}

    def walk(dir_id: int, prefix: str) -> None:
        base = (dir_id & 0xFFF) * 8
        p = u32(fnt, base)
        fid = u16(fnt, base + 4)
        while (t := fnt[p]) != 0:
            p += 1
            name = fnt[p : p + (t & 0x7F)].decode("latin-1")
            p += t & 0x7F
            if t & 0x80:
                walk(u16(fnt, p), prefix + name + "/")
                p += 2
            else:
                start, end = u32(rom, fat_off + fid * 8), u32(rom, fat_off + fid * 8 + 4)
                out[prefix + name] = rom[start:end]
                fid += 1

    walk(0xF000, "")
    return out


def parse_pac(data: bytes) -> list[tuple[str, bytes]]:
    """Return [(name, bytes)] in archive order. Raises ValueError on malformed input."""
    if len(data) < CHUNK:
        raise ValueError("not a .pac archive (too small)")
    used, separate_chunks = NAME_HEADER.unpack_from(data)
    name_chunks = separate_chunks or 1
    if bool(used) == bool(separate_chunks) or used > CHUNK or name_chunks * CHUNK > len(data):
        raise ValueError("invalid name area")
    names: list[str] = []
    for c in range(name_chunks):
        if NAME_HEADER.unpack_from(data, c * CHUNK) != (used, separate_chunks):
            raise ValueError(f"name chunk {c}: header mismatch")
        p = c * CHUNK + NAME_HEADER.size
        end = used or (c + 1) * CHUNK
        while p < end and (length := data[p]) != 0:
            if p + 2 + length >= end:
                raise ValueError(f"name chunk {c}: missing terminator")
            raw = data[p + 2 : p + 2 + length]
            if name_check(raw) != data[p + 1]:
                raise ValueError(f"bad name checksum for {raw!r}")
            names.append(raw.decode("latin-1"))
            p += 2 + length

    if not names:
        raise ValueError("empty archive")

    # A separate table starts on a block boundary even for a single name block.
    pos = used if used else name_chunks * CHUNK
    pairs: list[tuple[int, int]] = []
    while True:
        end = (pos // CHUNK + 1) * CHUNK
        if end > len(data) or pos + TABLE_HEADER.size > end:
            raise ValueError("truncated table block")
        _, marker, _ = TABLE_HEADER.unpack_from(data, pos)
        count = PAIRS_PER_CHUNK if marker == MORE_PAIRS else marker
        pos += TABLE_HEADER.size
        if not count or pos + count * ENTRY.size > end:
            raise ValueError("invalid table count")
        pairs.extend(ENTRY.iter_unpack(data[pos:pos + count * ENTRY.size]))
        pos = end
        if marker != MORE_PAIRS:
            break
        if used or len(pairs) >= len(names):
            raise ValueError("unexpected table continuation")
    if len(pairs) != len(names):
        raise ValueError(f"{len(names)} names but {len(pairs)} table entries")
    data_start = pos

    files = []
    for name, (off, size) in zip(names, pairs):
        start = data_start + off
        if start + size > len(data):
            raise ValueError(f"{name}: out of range")
        files.append((name, data[start : start + size]))
    return files


def pack_pac(files: list[tuple[str, bytes]]) -> bytes:
    """Rebuild the index and aligned payloads in the supplied member order."""
    if not files:
        raise ValueError("empty archive")
    blocks = [bytearray(NAME_HEADER.size)]
    for name, _ in files:
        raw = name.encode("latin-1")
        if not 1 <= len(raw) <= 255 or b"\0" in raw:
            raise ValueError(f"invalid member name: {name!r}")
        # RomFile_Lookup advances to the next block at a zero length byte.
        if len(blocks[-1]) + 2 + len(raw) >= CHUNK:
            blocks.append(bytearray(NAME_HEADER.size))
        blocks[-1].extend((len(raw), name_check(raw)))
        blocks[-1].extend(raw)

    table_blocks = (len(files) + PAIRS_PER_CHUNK - 1) // PAIRS_PER_CHUNK
    if len(blocks) + table_blocks > INDEX_BLOCKS:
        raise ValueError("index exceeds the game's 64-block cache")
    index = bytearray()
    used = len(blocks[0]) + 1
    if len(blocks) == 1 and used + TABLE_HEADER.size + ENTRY.size * len(files) <= CHUNK:
        index = blocks[0]
        index.append(0)
        NAME_HEADER.pack_into(index, 0, used, 0)
    else:
        for block in blocks:
            NAME_HEADER.pack_into(block, 0, 0, len(blocks))
            index.extend(block.ljust(CHUNK, b"\0"))

    payload = bytearray()
    for first in range(0, len(files), PAIRS_PER_CHUNK):
        group = files[first:first + PAIRS_PER_CHUNK]
        count = MORE_PAIRS if first + len(group) < len(files) else len(group)
        index.extend(TABLE_HEADER.pack(0, count, 0))
        for _, blob in group:
            index.extend(ENTRY.pack(len(payload), len(blob)))
            payload.extend(blob)
            payload.extend(bytes(-len(blob) % CHUNK))
        index.extend(bytes(-len(index) % CHUNK))
    return bytes(index + payload)


def safe_name(name: str) -> str:
    """Escape characters that Windows does not allow in file names (e.g. `?` -> `%3F`)."""
    if name in (".", ".."):
        return "%2E" * len(name)
    return "".join(f"%{ord(ch):02X}" if ch in '<>:"/\\|?*%' or ord(ch) < 0x20 else ch for ch in name)


def has_source(name: str) -> bool:
    """Members eligible for the grouped graphics and LZ source editors."""
    suffix = Path(name).suffix.lower()
    return suffix.startswith(".lz") or suffix in PLAIN_GRAPHICS


def group_sources(sources: list[Path] | tuple[Path, ...]) -> dict[str, dict[str, Path]]:
    """Group edits by extracted name, allowing separate image, map and palette inputs."""
    groups = {}
    for path in sources:
        name = path.stem
        if path.name.endswith(NARC_SUFFIX):
            name = path.name
            kind = "narc"
        elif path.match(NSB_PATTERN):
            name = path.name
            kind = "nsb"
        elif path.name.endswith(RPG_WS_SUFFIX):
            name = path.name
            kind = "rpg_ws"
        elif path.name.endswith(CELL_SUFFIX):
            kind = "cells"
        elif path.name.endswith(ANIMATION_SUFFIX):
            kind = "animations"
        elif path.name.endswith(MULTICELL_SUFFIXES):
            kind = "multicell"
        elif path.name.endswith(RPG_MES_SUFFIX):
            kind = "rpg_mes"
        elif path.name.endswith(SCREEN_SUFFIX):
            name = name.removesuffix(".map")
            kind = "screen"
        elif path.name.endswith((*MAP_SUFFIXES, BLOCK_SUFFIX)):
            name = name.removesuffix(".map")
            kind = "blocks" if path.name.endswith(BLOCK_SUFFIX) else "map"
        elif path.name.endswith(PALETTE_SUFFIXES):
            kind = "palette"
        elif path.name.endswith(BG_TILE_SUFFIXES):
            kind = "bgtiles"
        elif path.name.endswith(TEXTURE_SUFFIX):
            kind = "texture"
        elif path.name.endswith(CHARACTER_SUFFIXES):
            kind = "tiles"
        elif path.name.endswith(".raw"):
            if Path(name).suffix.lower() in PLAIN_GRAPHICS:
                raise ValueError(f"{path}: .raw requires an LZ member")
            kind = "raw"
        else:
            raise ValueError(f"{path}: unsupported compressed member source")
        inputs = groups.setdefault(name, {})
        allowed = {"texture", "palette", "blocks"} if name.endswith(".lz5tx") else {"map", "palette", "bgtiles"}
        if kind in inputs or (inputs and not {kind, *inputs} <= allowed):
            raise ValueError(f"duplicate replacement or conflicting inputs for {name}: {path}")
        inputs[kind] = path
    return groups


def pack_directory(template: Path, directory: Path, output: Path, *replacements: Path,
                   raw_members: tuple[Path, ...] = ()) -> None:
    """Use only the original names and ordering from the template."""
    if output.exists() and output.samefile(template):
        raise ValueError("choose a separate output archive")
    members = parse_pac(template.read_bytes())
    paths = {name: directory / safe_name(name) for name, _ in members}
    if len(paths) != len(members):
        raise ValueError("duplicate member name")
    if output.exists() and any(output.samefile(path) for path in paths.values() if path.exists()):
        raise ValueError("output would overwrite an input member")
    replaced = set()
    for replacement in replacements:
        if replacement.name not in paths:
            raise ValueError(f"{replacement.name} is absent from {template}")
        if replacement.name in replaced:
            raise ValueError(f"duplicate replacement for {replacement.name}")
        replaced.add(replacement.name)
        if output.exists() and output.samefile(replacement):
            raise ValueError("output would overwrite the replacement")
        paths[replacement.name] = replacement
    compressed = {}
    screens = {}
    cells = {}
    animations = {}
    multicells = {}
    if raw_members:
        from lz import compress

        originals = {safe_name(name): (name, blob) for name, blob in members if has_source(name)}
        for filename, inputs in group_sources(raw_members).items():
            if filename not in originals:
                raise ValueError(f"{filename}: no matching editable member in {template}")
            name, blob = originals[filename]
            magic = PLAIN_GRAPHICS.get(Path(name).suffix.lower())
            if magic and not blob.startswith(magic):
                raise ValueError(f"{name}: expected {magic!r}")
            if name in replaced:
                raise ValueError(f"duplicate replacement for {name}")
            if output.exists() and any(output.samefile(path) for path in inputs.values()):
                raise ValueError("output would overwrite an uncompressed input")
            if not blob:
                raise ValueError(f"{name}: missing compression header")
            if "narc" in inputs:
                compressed[name] = inputs["narc"].read_bytes()
            elif "nsb" in inputs:
                from nsb import rebuild

                folder = inputs["nsb"]
                if output.exists() and any(output.samefile(p) for p in folder.iterdir()):
                    raise ValueError("output would overwrite a 3D resource input")
                compressed[name] = rebuild(blob, folder)
            elif "rpg_ws" in inputs:
                compressed[name] = inputs["rpg_ws"].read_bytes()
            elif "rpg_mes" in inputs:
                from rpg_mes import rebuild

                compressed[name] = rebuild(blob, inputs["rpg_mes"])
            elif "screen" in inputs:
                screens[name] = (blob, inputs["screen"])
            elif "cells" in inputs:
                cells[name] = (blob, inputs["cells"])
            elif "animations" in inputs:
                animations[name] = (blob, inputs["animations"])
            elif "multicell" in inputs:
                multicells[name] = (blob, inputs["multicell"])
            elif "texture" in inputs or "blocks" in inputs:
                from nttx import rebuild

                compressed[name] = rebuild(blob, inputs.get("texture"), inputs.get("palette"), inputs.get("blocks"))
            elif "bgtiles" in inputs:
                from bgtiles import rebuild

                compressed[name] = rebuild(blob, inputs["bgtiles"], inputs.get("map"), inputs.get("palette"))
            elif "map" in inputs:
                from bgmap import rebuild

                compressed[name] = rebuild(blob, inputs["map"], inputs.get("palette"))
            elif "palette" in inputs:
                from nclr import rebuild

                compressed[name] = rebuild(blob, inputs["palette"])
            elif "tiles" in inputs:
                from ncgr import rebuild

                compressed[name] = rebuild(blob, inputs["tiles"], bitmap=name.endswith(".lzncbr"))
            else:
                compressed[name] = compress(inputs["raw"].read_bytes(), blob[0])

    def member_data(name: str) -> bytes:
        if name not in paths:
            raise ValueError(f"missing companion {name} in {template}")
        return compressed[name] if name in compressed else paths[name].read_bytes()

    # Validate maps against the actual graphics and palette packed with them.
    for name, (blob, source) in screens.items():
        from nscr import rebuild

        stem = name.removesuffix(".lznscr")
        compressed[name] = rebuild(blob, source, member_data(stem + ".lzncgr"), member_data(stem + ".lznclr"))
    for name, (blob, source) in cells.items():
        from ncer import rebuild

        stem = name.removesuffix(".lzncer")
        bitmap = stem + ".lzncgr" not in paths
        image = member_data(stem + (".lzncbr" if bitmap else ".lzncgr"))
        compressed[name] = rebuild(blob, source, image, bitmap)
    # Frame indices refer to the final cell bank, including its empty cells.
    for name, (blob, source) in animations.items():
        from nanr import rebuild

        stem = name.removesuffix(".lznanr")
        compressed[name] = rebuild(blob, source, member_data(stem + ".lzncer"))
    if multicells:
        import multicell

        # NMCR nodes use NANR sequences. NMAR frames use the resulting groups.
        for suffix, companion in multicell.COMPANIONS.items():
            for name, (blob, source) in multicells.items():
                if name.endswith(suffix):
                    target = name.removesuffix(suffix) + companion
                    compressed[name] = multicell.rebuild(blob, source, member_data(target))
    data = pack_pac([(name, member_data(name)) for name in paths])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def rom_config(source: Path, files: Path, output: Path) -> None:
    """Point a copy of the generated dsd config at the rebuilt NitroFS tree."""
    if source.resolve().parent != output.resolve().parent or source.resolve() == output.resolve():
        raise ValueError("the PAC configuration must be a separate file beside the original")
    relative = Path(os.path.relpath(files, output.parent)).as_posix()
    text = source.read_text(encoding="utf-8")
    text, count = re.subn(r"^files_dir: .+$", f"files_dir: {relative}", text, flags=re.MULTILINE)
    if count != 1:
        raise ValueError("expected one files_dir in the generated ROM configuration")
    output.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="list archive contents")
    ls.add_argument("rom", type=Path)
    ls.add_argument("--pac", help="only this archive (file name, e.g. bin2.pac)")
    ex = sub.add_parser("extract", help="extract every archive")
    ex.add_argument("rom", type=Path)
    ex.add_argument("out", type=Path)
    verify = sub.add_parser("verify", help="rebuild and compare every archive byte for byte")
    verify.add_argument("rom", type=Path)
    pack = sub.add_parser("pack", help="pack extracted files in the original order")
    pack.add_argument("template", type=Path, help="original .pac for names and ordering")
    pack.add_argument("directory", type=Path)
    pack.add_argument("output", type=Path)
    pack.add_argument("--replace", type=Path, action="append", default=[],
                      help="use a generated file for the member of the same name (repeatable)")
    pack.add_argument("--replace-list", type=Path, help="JSON array of generated member paths")
    pack.add_argument("--raw-list", type=Path, help="JSON array of raw, palette, map and tile input paths")
    config = sub.add_parser("rom-config", help="prepare a dsd configuration for ninja pac")
    config.add_argument("source", type=Path)
    config.add_argument("files", type=Path)
    config.add_argument("output", type=Path)
    args = ap.parse_args()

    if args.cmd == "rom-config":
        rom_config(args.source, args.files, args.output)
        return 0
    if args.cmd == "pack":
        def member_list(path: Path | None) -> tuple[Path, ...]:
            if path is None:
                return ()
            if args.output.exists() and args.output.samefile(path):
                raise ValueError("output would overwrite the member list")
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
                raise ValueError(f"expected an array of member paths in {path}")
            return tuple(map(Path, data))

        pack_directory(args.template, args.directory, args.output, *args.replace,
                       *member_list(args.replace_list), raw_members=member_list(args.raw_list))
        return 0

    rom = args.rom.read_bytes()
    archives = {path: data for path, data in nitrofs_files(rom).items() if path.endswith(".pac")}
    if args.cmd == "list" and args.pac:
        archives = {path: data for path, data in archives.items() if Path(path).name == args.pac}
    if not archives:
        raise ValueError("no matching PAC archives found")
    total = 0
    for path, data in archives.items():
        files = parse_pac(data)
        total += len(files)
        if args.cmd == "verify":
            if pack_pac(files) != data:
                raise ValueError(f"{path}: rebuilt archive differs")
        elif args.cmd == "list":
            print(f"{path} (files: {len(files)})")
            for name, blob in files:
                print(f"  {len(blob):9d}  {name}")
        else:
            dest = args.out / Path(path).with_suffix("")
            dest.mkdir(parents=True, exist_ok=True)
            for name, blob in files:
                (dest / safe_name(name)).write_bytes(blob)
    print(f"Archives: {len(archives)}, files: {total}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, struct.error) as error:
        sys.exit(f"pac: {error}")
