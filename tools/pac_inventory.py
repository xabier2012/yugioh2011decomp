#!/usr/bin/env python3
"""Inventory BYYP PAC members and the source formats accepted by configure.py."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from typing import NamedTuple

import battle_effect
import bgmap
import card_kana
import card_limit
import card_picture
import card_picture64
import card_sort
import card_text
import deck_diagnosis
import deck_index
import evalplayer
import fw_font
import game_text
import lcfont
import lz
import monbattle_index
import name_filter
import narc
import ncgr
import nsb
import ntbg
import nttx
import opponents
import pac
import pack_text
import race_gimmick
import race_road
import rader_map
import rpg_font
import rpg_text
import talk
import tutorial_text


class Row(NamedTuple):
    archive: str
    member: str
    child: str
    format: str
    compression: str
    size: int
    decoded_size: int
    access: str
    options: str


def named_sources() -> dict[tuple[str, str], str]:
    """Resolve tables by archive and exact name, including generated indexes."""
    names = {
        ("bin", deck_index.INDEX): "deck-index",
        ("bin", deck_index.NAMES): "deck-index",
        ("bin2", "card_intid.bin"): "card-ids",
        ("bin2", "card_prop.bin"): "card-props",
        ("bin2", "card_genre.bin"): "card-genres",
        ("bin2", "card_pack.bin"): "card-packs",
        ("bin2", "card_pass.bin"): "card-passwords",
        ("bin2", "card_pwcost.bin"): "card-password-costs",
        ("bin2", "card_link.bin"): "card-links",
        ("card", card_picture.DATA): "card-pictures",
        ("card", card_picture.INDEX): "card-pictures",
        ("card", card_picture64.DATA): "card-pictures64",
    }
    for name in name_filter.MEMBERS:
        names["bin", name] = "name-filter"
    for stem in card_limit.LISTS:
        names["bin", stem + ".bin"] = "limits"
    for lang in pack_text.SUFFIXES:
        for name in pack_text.filenames(lang):
            names["bin", name] = "pack-text"
    for lang in talk.LANGUAGES:
        for name in talk.filenames(lang):
            names["bin", name] = "talk"
    for pair in card_kana.PAIRS:
        for name in card_kana.filenames(pair):
            names["bin2", name] = "card-kana"
    for lang in card_text.LANGUAGES:
        for name in card_sort.filenames(lang):
            names["bin2", name] = "card-sort"
        for name in card_text.filenames(lang):
            names["bin2", name] = "card-text"
        for table in game_text.TABLES:
            for name in game_text.filenames(Path(f"{table}_{lang}.jsonl")):
                names["bin2", name] = "game-text"
    for lang in tutorial_text.LANGUAGES:
        names["tutorial", f"tuto_text_{lang}.bin"] = "tutorial-text"
    return names


NAMED = named_sources()
GRAPHICS = {
    ".lznclr": (b"RLCN", "palettes"),
    ".lzncgr": (b"RGCN", "tiles"),
    ".lzncer": (b"RECN", "cells"),
    ".lznanr": (b"RNAN", "animations"),
    ".lznmcr": (b"RCMN", "multicells"),
    ".lznmar": (b"RAMN", "multicells"),
    ".lznscr": (b"RCSN", "maps"),
}


def editor(archive: str, name: str, suffix: str, raw: bytes) -> str:
    if archive == "bin" and name == monbattle_index.MEMBER:
        monbattle_index.decode(raw)
        return "monbattle-index"
    if archive == "bin" and name == deck_diagnosis.MEMBER:
        deck_diagnosis.decode(raw)
        return "deck-diagnosis"
    if archive == "bin" and name == battle_effect.MEMBER:
        battle_effect.decode(raw)
        return "battle-effects"
    if archive == "bin" and name in opponents.MEMBERS:
        opponents.decode(name, raw)
        return "opponents"
    if archive == "bin" and name == evalplayer.MEMBER:
        evalplayer.decode(raw)
        return "evalplayer"
    if archive == "bin" and name == rader_map.MEMBER:
        rader_map.decode(raw)
        return "rader-map"
    if archive == "RPG" and name == rpg_font.MEMBER:
        rpg_font.validate(raw)
        return "rpg-font"
    if archive == "RACE" and race_gimmick.MEMBER.fullmatch(name):
        race_gimmick.decode(raw)
        return "race-gimmicks"
    if archive == "RACE" and race_road.MEMBER.fullmatch(name):
        race_road.row_count(raw)
        return "race-roads"
    if archive == "font" and name in fw_font.FONTS:
        fw_font.layout(name, raw)
        return "fw-fonts"
    if archive == "LCFont" and name in lcfont.FONTS:
        lcfont.layout(name, raw)
        return "fonts"
    if suffix == ".lzncbr":
        ncgr.bitmap_pixels(raw)
        return "tiles"
    if suffix in GRAPHICS:
        magic, option = GRAPHICS[suffix]
        if not raw.startswith(magic):
            raise ValueError(f"expected {magic!r}")
        return option
    if suffix in pac.PLAIN_GRAPHICS:
        magic = pac.PLAIN_GRAPHICS[suffix]
        if not raw.startswith(magic):
            raise ValueError(f"expected {magic!r}")
        ntbg.color_offsets(raw)
        if suffix == ".5pl":
            return "palettes"
    if suffix in ntbg.BACKGROUND_SUFFIXES:
        mapped = bgmap.layout(raw) is not None
        return "palettes tiles maps" if mapped else "palettes tiles"
    if suffix == ".lz5tx":
        mapped = nttx.layout(raw).mode == nttx.BLOCK4X4
        return "palettes tiles maps" if mapped else "palettes tiles"
    if archive == "tutorial" and name.startswith("tuto_cmd_") and suffix == ".lzbin":
        return "tutorial-commands"
    if archive in (rpg_text.INDEX, rpg_text.TEXT) and suffix == ".bin":
        group, _, lang = Path(name).stem.rsplit("_", 2)
        idx, txt, _ = rpg_text.filenames(Path(f"{group}_{lang}.jsonl"))
        if name != (idx if archive == rpg_text.INDEX else txt):
            raise ValueError("unexpected RPG text member")
        return "rpg-text"
    return NAMED.get((archive, name)) or {
        ("RPG_SCRIPT_J", ".lzmes"): "rpg-mes",
        ("RPG_SCRIPT_J", ".lzws"): "rpg-ws",
        ("deck", ".ydc"): "decks",
        ("puzzle", ".ydq"): "questions",
        ("tutorial", ".lzydq"): "questions",
    }.get((archive, suffix), "")


def member_rows(archive: str, name: str, members: dict[str, bytes]):
    stem = archive.removeprefix("Data_arc_pac/").removesuffix(".pac")
    suffix = Path(name).suffix.lower()
    data = members[name]
    if suffix in nsb.FORMATS:
        item = nsb.parse(data)
        if item.suffix != suffix:
            raise ValueError(f"expected {item.suffix}")
        yield Row(
            archive,
            name,
            "",
            suffix,
            "LZ11",
            len(data),
            int.from_bytes(data[1:4], "little"),
            "editor",
            "nsb",
        )
        for child, payload in [
            (item.filename, item.payload),
            ("TEX0.bin", item.texture),
        ]:
            if payload is not None:
                yield Row(
                    archive,
                    name,
                    child,
                    child[:-4],
                    "",
                    len(payload),
                    len(payload),
                    "payload",
                    "nsb",
                )
        return

    compressed = suffix.startswith(".lz")
    raw = lz.decompress(data) if compressed else data
    compression = f"LZ{data[0]:02X}" if compressed else ""
    if name.endswith(pac.NARC_SUFFIX) or raw.startswith(b"NARC"):
        if not name.endswith(pac.NARC_SUFFIX):
            raise ValueError("unexpected NARC name")
        files = narc.parse(raw)
        if narc.pack(files) != raw:
            raise ValueError("NARC rebuild differs")
        narc.check_node_counts(files)
        editable = set()
        for child, blob in files:
            has_editor = child.endswith(narc.EDITABLE_SUFFIXES)
            if stem in ("monmodel", "effect") or has_editor:
                narc.check_resource(child, blob)
            if has_editor:
                editable.add(child)
        yield Row(
            archive,
            name,
            "",
            "NARC",
            compression,
            len(data),
            len(raw),
            "editor" if editable else "container",
            "narcs",
        )
        for child, blob in files:
            yield Row(
                archive,
                name,
                child,
                blob[:4].decode("ascii"),
                "",
                len(blob),
                len(blob),
                "editor" if child in editable else "binary",
                "narcs",
            )
        return

    options = editor(stem, name, suffix, raw)
    if options == "rpg-font" and data[0] != lz.LZ11:
        raise ValueError("expected an LZ11 RPG font")
    access = "editor" if options else "raw" if compressed else "binary"
    yield Row(
        archive,
        name,
        "",
        suffix,
        compression,
        len(data),
        len(raw),
        access,
        options or ("lz" if compressed else ""),
    )
    if options == "card-pictures" and name == card_picture.DATA:
        for i, packed, _ in card_picture.records(data, members[card_picture.INDEX]):
            # Only record zero stores the shared palette.
            yield Row(
                archive,
                name,
                str(i),
                "NTBG",
                "LZ10",
                len(packed),
                int.from_bytes(packed[1:4], "little"),
                "editor",
                options,
            )
    if options == "card-pictures64":
        for i, record in card_picture64.records(data, card_picture.RECORD_COUNT):
            yield Row(
                archive,
                name,
                str(i),
                "NTBG",
                "",
                len(record),
                len(record),
                "editor",
                options,
            )


def inventory(files: dict[str, bytes]) -> list[Row]:
    rows = []
    for path in sorted(files):
        if not path.endswith(".pac"):
            continue
        entries = pac.parse_pac(files[path])
        members = dict(entries)
        if len(entries) != len(members):
            raise ValueError(f"{path}: duplicate member")
        for name in members:
            try:
                rows.extend(member_rows(path, name, members))
            except (KeyError, ValueError) as error:
                raise ValueError(f"{path}/{name}: {error}") from error
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".csv":
            raise ValueError("expected a CSV output path")
        rom = args.rom.read_bytes()
        if rom[12:16] != b"BYYP":
            raise ValueError("expected BYYP")
        rows = inventory(pac.nitrofs_files(rom))
        members = [r for r in rows if not r.child]
        if len({r.archive for r in members}) != 73 or len(members) != 15491:
            raise ValueError("expected 73 PACs with 15,491 members")
        args.output.parent.mkdir(exist_ok=True, parents=True)
        with args.output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(Row._fields)
            writer.writerows(rows)
        print(f"{len(members)} members, {len(rows) - len(members)} nested entries")
        for access, count in sorted(Counter(r.access for r in members).items()):
            print(f"{access}: {count}")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
