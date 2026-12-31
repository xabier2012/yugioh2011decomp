#!/usr/bin/env python3
# Structure adapted from zeldaret/ph tools/configure.py (CC0-1.0).
"""Generate build.ninja for one game version.

Usage:
    python tools/configure.py eur            # then: ninja
    python tools/configure.py eur --no-extract
    python tools/configure.py eur --course5-pitch
    python tools/configure.py eur --card-ids extract/eur_pac/card_ids.csv
    python tools/configure.py eur --card-props extract/eur_pac/card_prop.csv
    python tools/configure.py eur --card-text extract/eur_pac/text
    python tools/configure.py eur --card-sort extract/eur_pac/sort
    python tools/configure.py eur --card-kana extract/eur_pac/kana
    python tools/configure.py eur --card-pictures extract/eur_pac/pictures
    python tools/configure.py eur --card-pictures64 extract/eur_pac/pictures64
    python tools/configure.py eur --decks extract/eur_pac/decks.jsonl
    python tools/configure.py eur --deck-index extract/eur_pac/deck_index.csv
    python tools/configure.py eur --name-filter extract/eur_pac/name_filter.json
    python tools/configure.py eur --limits extract/eur_pac/limits
    python tools/configure.py eur --lz extract/eur_pac/raw
    python tools/configure.py eur --narcs extract/eur_pac/narcs
    python tools/configure.py eur --nsb extract/eur_pac/nsb
    python tools/configure.py eur --palettes extract/eur_pac/palettes
    python tools/configure.py eur --tiles extract/eur_pac/tiles
    python tools/configure.py eur --fonts extract/eur_pac/fonts
    python tools/configure.py eur --fw-fonts extract/eur_pac/fw_fonts
    python tools/configure.py eur --rader-map extract/eur_pac/rader_map.csv
    python tools/configure.py eur --evalplayer extract/eur_pac/evalplayer.csv
    python tools/configure.py eur --opponents extract/eur_pac/opponents.csv
    python tools/configure.py eur --battle-effects extract/eur_pac/battle_effects.csv
    python tools/configure.py eur --deck-diagnosis extract/eur_pac/deck_diagnosis.csv
    python tools/configure.py eur --monbattle-index extract/eur_pac/monbattle_index.csv
    python tools/configure.py eur --rpg-font extract/eur_pac/font12.png
    python tools/configure.py eur --race-roads extract/eur_pac/roads
    python tools/configure.py eur --race-gimmicks extract/eur_pac/gimmicks
    python tools/configure.py eur --maps extract/eur_pac/maps
    python tools/configure.py eur --cells extract/eur_pac/cells
    python tools/configure.py eur --animations extract/eur_pac/animations
    python tools/configure.py eur --multicells extract/eur_pac/multicells
    python tools/configure.py eur --questions extract/eur_pac/questions
    python tools/configure.py eur --tutorial-text extract/eur_pac/tutorial_text
    python tools/configure.py eur --tutorial-commands extract/eur_pac/tutorial_commands
    python tools/configure.py eur --rpg-text extract/eur_pac/rpg_text
    python tools/configure.py eur --rpg-mes extract/eur_pac/rpg_mes
    python tools/configure.py eur --rpg-ws extract/eur_pac/rpg_ws
    python tools/configure.py eur --game-text extract/eur_pac/game_text
    python tools/configure.py eur --pack-text extract/eur_pac/pack_text
    python tools/configure.py eur --talk extract/eur_pac/talk

Ninja targets:
    (default)     objdiff.json, dsd checks and the SHA-1 comparison
    sha1          build the ROM and compare it with yugioh2011_<version>.sha1
    rom           build the ROM only
    mod           link edited units and package a separate ROM in build/<version>/mod
    pac           package the mod link with rebuilt archives in build/<version>/pac
    pac-sha1      compare the repacked ROM with the original SHA-1
    rpg-refs      compare RPG resource candidates in the repacked and original ROMs
    shift         build and check a deliberately shifted ROM in build/<version>/shift
    shift-duel    test growth of overlays 3 and 5 in separate links
    shift-aliases test growth of overlays 47 and 49 separately and together
    shift-transitions test growth through startup, the title menu and New Game
    arm9          link build/<version>/arm9.o only
    check         dsd check modules + dsd check symbols
    objdiff       objdiff.json for the objdiff GUI / CLI
    report        build/<version>/report.json (progress)
    code-progress split reported code into game, library and unclassified ranges
    check-progress compare README metrics with objdiff and the PAC inventory
    dis           disassembly in build/<version>/asm (read-only reference)
    download_tools
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import card_kana
import card_limit
import card_sort
import card_text
import deck_index
import game_text
import name_filter
import ninja_syntax
import pac
import pack_text
import rpg_price
import rpg_text
import talk
import tutorial_text
from get_platform import get_platform

# ---------------------------------------------------------------------------
# Pinned configuration
# ---------------------------------------------------------------------------

GAME = "yugioh2011"
VERSIONS = {
    "eur": {"baserom_sha1": "7617788d197ffd45d2ab2bb6deadbf0f9874e2fa", "define": "VERSION_EUR"},
}

DSD_VERSION = "v0.12.1"
OBJDIFF_VERSION = "v3.8.3"
SJISWRAP_VERSION = "v1.2.2"
WIBO_VERSION = "1.1.0"

# CodeWarrior for DSi. Game code matches every dsi/1.x version and no 1.2 or 2.0 version; no
# test has told dsi/1.1 to 1.3p1 apart yet (see docs/toolchain.md). Thumb files start with
# `#pragma thumb on`.
MWCC_VERSION = "dsi/1.2p1"
DECOMP_ME_COMPILER = "mwcc_40_1027"

CC_FLAGS = " ".join([  # noqa: FLY002 (one commented flag per line)
    "-O4,s",                # optimize for size (verified: -O4,p changes loop shapes)
    "-enum int",            # int-sized enums
    "-char signed",         # plain char is signed
    "-str noreuse",         # identical strings are separate objects
    "-proc arm946e",        # ARM9 CPU
    "-gccext,on",           # GCC extensions
    "-fp soft",             # software floating point
    "-inline noauto",       # inline only functions marked inline
    "-ipa file",            # file-level IPA: sorts each file's .rodata by size, as in the ROM
    "-Cpp_exceptions off",  # no C++ exceptions
    "-RTTI off",            # no C++ RTTI
    "-interworking",        # ARM/Thumb interworking
    "-w off",               # no warnings
    "-sym on",              # debug info
    "-gccinc",              # treat #include "" and <> alike
    "-nolink",              # compile only
    "-msgstyle gcc",        # gcc-style messages
])
LD_FLAGS = " ".join([  # noqa: FLY002
    "-proc arm946e",
    "-nodead",              # keep every delinked object: some have no references (e.g. overlay 16)
    "-nostdlib",
    "-interworking",
    "-map closure,unused",
    "-msgstyle gcc",
])
ARM9_LD_FLAGS = "-m Entry"
DSD_BASE_FLAGS = "--force-color"

# ---------------------------------------------------------------------------
# Paths (all relative to the repository root, which is the working directory)
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)

root_path = Path(".")
config_path = root_path / "config"
build_path = root_path / "build"
src_path = root_path / "src"
libs_path = root_path / "libs"
orig_path = root_path / "orig"
extract_path = root_path / "extract"
tools_path = root_path / "tools"
arm7_bios_path = root_path / "arm7_bios.bin"

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("version", choices=VERSIONS, help="game version")
parser.add_argument("--no-extract", action="store_true", help="do not (re)extract the base ROM")
parser.add_argument("--course5-pitch", action="store_true", help="use mods/course5_pitch.c for the player's course 5 pitch")
parser.add_argument("--card-ids", type=Path, help="read the CID mapping and flags from a CSV")
parser.add_argument("--card-props", type=Path, help="read card properties from this CSV for the PAC build")
parser.add_argument("--card-packs", type=Path, help="read pack slots and rarities from this CSV for the PAC build")
parser.add_argument("--card-passwords", type=Path, help="read card passwords from this CSV for the PAC build")
parser.add_argument("--card-password-costs", type=Path, help="read password costs from this CSV for the PAC build")
parser.add_argument("--card-genres", type=Path, help="read card genre flags from this CSV for the PAC build")
parser.add_argument("--card-links", type=Path, help="read card links from this CSV for the PAC build")
parser.add_argument("--card-text", type=Path, help="read card_text_<language>.jsonl files from this directory")
parser.add_argument("--card-sort", type=Path, help="read card_sort_<language>.csv files in display order")
parser.add_argument("--card-kana", type=Path, help="read card_kana_<language>.jsonl search keys")
parser.add_argument("--card-pictures", type=Path, help="read 24x32 card PNGs and palette.csv from this directory")
parser.add_argument("--card-pictures64", type=Path, help="read 64x64 card PNGs and numbered palette CSVs from this directory")
parser.add_argument("--decks", type=Path, help="read decks from this JSON Lines file for the PAC build")
parser.add_argument("--deck-index", type=Path, help="read the indexed deck filenames from this CSV")
parser.add_argument("--name-filter", type=Path, help="read both New Game name filters from this JSON file")
parser.add_argument("--limits", type=Path, help="read limitYYYYMM.json files from this directory")
parser.add_argument("--lz", type=Path, help="recompress <archive>/<member>.lz*.raw files from this directory")
parser.add_argument("--narcs", type=Path, help="rebuild <archive>/<member>.narc.lz directories for the PAC build")
parser.add_argument("--nsb", type=Path, help="read split Nitro 3D models and animations from this directory")
parser.add_argument("--palettes", type=Path, help="read NCLR, NTPL and embedded PALT color CSVs from this directory")
parser.add_argument("--tiles", type=Path, help="read NCGR, NCBR, NTBG and NTTX PNGs from this directory")
parser.add_argument("--fonts", type=Path, help="read LCFont monochrome PNG sheets from this directory")
parser.add_argument("--fw-fonts", type=Path, help="read FW grayscale PNGs and Latin advance CSVs")
parser.add_argument("--rader-map", type=Path, help="read the RPG minimap projection CSV")
parser.add_argument("--evalplayer", type=Path, help="read the EvalPlayer profile adjustments CSV")
parser.add_argument("--opponents", type=Path, help="read the character offsets and enemy status CSV")
parser.add_argument("--battle-effects", type=Path, help="read the per-card battle effect CSV")
parser.add_argument("--deck-diagnosis", type=Path, help="read the per-card deck diagnosis CSV")
parser.add_argument("--monbattle-index", type=Path, help="read the battle monster index CSV")
parser.add_argument("--rpg-font", type=Path, help="read the RPG font12 PNG sheet")
parser.add_argument("--race-roads", type=Path, help="read RACE road table CSVs from this directory")
parser.add_argument("--race-gimmicks", type=Path, help="read RACE gimmick JSON files from this directory")
parser.add_argument("--maps", type=Path, help="read NTBG and NSCR maps and NTTX block CSVs from this directory")
parser.add_argument("--cells", type=Path, help="read NCER sprite object CSVs from this directory")
parser.add_argument("--animations", type=Path, help="read NANR sprite animation CSVs from this directory")
parser.add_argument("--multicells", type=Path, help="read NMCR group and NMAR animation CSVs from this directory")
parser.add_argument("--questions", type=Path, help="read text and JSON duel questions from this directory")
parser.add_argument("--tutorial-text", type=Path, help="read tuto_text_<language>.jsonl files from this directory")
parser.add_argument("--tutorial-commands", type=Path, help="read tuto_cmd_<lesson>.csv files from this directory")
parser.add_argument("--rpg-text", type=Path, help="read RPG <group>_<language>.jsonl files from this directory")
parser.add_argument("--rpg-mes", type=Path, help="read RPG_SCRIPT_J/*.lzmes.jsonl script messages from this directory")
parser.add_argument("--rpg-ws", type=Path, help="rebuild RPG_SCRIPT_J/*.lzws script directories for the PAC build")
parser.add_argument("--game-text", type=Path, help="read game_<language>.jsonl and dlg_<language>.jsonl from this directory")
parser.add_argument("--pack-text", type=Path, help="read pack_text_<language>.jsonl files from this directory")
parser.add_argument("--talk", type=Path, help="read talk_<language>.jsonl files from this directory")
parser.add_argument("--compiler", type=Path, help="pre-installed mwccarm root (contains <version>/mwccarm.exe)")
parser.add_argument("--dsd", type=Path, help="pre-installed dsd executable")
parser.add_argument("-w", dest="wine", default="./wibo", help="wibo/wine path (Linux/macOS only)")
args = parser.parse_args()
picture_sources = {}
for size, folder in ((24, args.card_pictures), (64, args.card_pictures64)):
    if not folder:
        continue
    import card_picture
    import card_picture64

    try:
        picture_sources[size] = [path.as_posix() for path in card_picture.sources(folder, large=size == 64)]
    except (OSError, ValueError) as error:
        parser.error(str(error))

question_sources = {}
if args.questions:
    for path in args.questions.rglob("*ydq.*"):
        if not path.is_file() or not path.name.endswith((".lzydq.txt", ".ydq.txt", ".ydq.json")):
            continue
        archive = path.parent.relative_to(args.questions).as_posix()
        questions = question_sources.setdefault(f"Data_arc_pac/{archive}.pac", {})
        if path.stem in questions:
            parser.error(f"conflicting inputs for {path.stem} in {archive}")
        questions[path.stem] = path.as_posix()
    if not question_sources:
        parser.error(f"no duel question files in {args.questions}")

tutorial_sources = {}
if args.tutorial_text:
    for language in tutorial_text.LANGUAGES:
        path = args.tutorial_text / f"tuto_text_{language}.jsonl"
        if path.is_file():
            tutorial_sources[language] = path.as_posix()
    if not tutorial_sources:
        parser.error(f"no supported tuto_text_<language>.jsonl files in {args.tutorial_text}")

talk_sources = {}
if args.talk:
    for language in talk.LANGUAGES:
        path = args.talk / f"talk_{language}.jsonl"
        if path.is_file():
            talk_sources[language] = path.as_posix()
    if not talk_sources:
        parser.error(f"no supported talk_<language>.jsonl files in {args.talk}")

pack_text_sources = {}
if args.pack_text:
    for language in pack_text.SUFFIXES:
        path = args.pack_text / f"pack_text_{language}.jsonl"
        if path.is_file():
            pack_text_sources[language] = path.as_posix()
    if not pack_text_sources:
        parser.error(f"no supported pack_text_<language>.jsonl files in {args.pack_text}")

game_sources = {}
if args.game_text:
    for path in sorted(args.game_text.glob("*.jsonl")):
        if path.is_file():
            try:
                game_sources[game_text.filenames(path)] = path.as_posix()
            except ValueError as error:
                parser.error(str(error))
    if not game_sources:
        parser.error(f"no game or dialogue files in {args.game_text}")

rpg_sources = {}
extra_lines = {}
if args.rpg_text:
    for path in sorted(args.rpg_text.glob("*.jsonl")):
        if path.is_file():
            try:
                idx, txt, _ = rpg_text.filenames(path)
            except ValueError as error:
                parser.error(str(error))
            rpg_sources[idx] = (txt, path.as_posix())
    if not rpg_sources:
        parser.error(f"no RPG message files in {args.rpg_text}")
    for group in rpg_text.EXTRA_START:
        extra = args.rpg_text / f"{group}_extra.csv"
        if extra.is_file():
            for language in rpg_text.LANGUAGES:
                if f"{group}_idx_{language}.bin" not in rpg_sources:
                    parser.error(f"{extra} requires {group}_{language}.jsonl")
            extra_lines[group] = extra.as_posix()

offer_prices = {}
if args.rpg_ws:
    for price in args.rpg_ws.rglob("price.csv"):
        group = price.parent.stem
        if group not in rpg_price.OFFERS or price != args.rpg_ws / "RPG_SCRIPT_J" / f"{group}.lzws" / "price.csv":
            parser.error(f"unsupported story price table {price}")
        for language in rpg_text.LANGUAGES:
            if f"{group}_idx_{language}.bin" not in rpg_sources:
                parser.error(f"{price} requires --rpg-text with {group}_{language}.jsonl")
        offer_prices[group] = price.as_posix()

# Single-member editors with a template and one input per output.
member_editors = []
if args.race_roads:
    import race_road

    road_sources = {}
    for path in sorted(args.race_roads.glob("*.csv")):
        if not path.is_file():
            continue
        if not race_road.MEMBER.fullmatch(path.stem):
            parser.error(f"unknown road table: {path}")
        road_sources[path.stem] = path.as_posix()
    if not road_sources:
        parser.error(f"no road CSV files in {args.race_roads}")
    member_editors.append((race_road.ARCHIVE, "roads", "race_road", road_sources))

if args.race_gimmicks:
    import race_gimmick

    gimmick_sources = {}
    for path in sorted(args.race_gimmicks.glob("*.json")):
        if not path.is_file():
            continue
        if not race_gimmick.MEMBER.fullmatch(path.stem):
            parser.error(f"unknown gimmick table: {path}")
        gimmick_sources[path.stem] = path.as_posix()
    if not gimmick_sources:
        parser.error(f"no gimmick JSON files in {args.race_gimmicks}")
    member_editors.append((race_gimmick.ARCHIVE, "gimmicks", "race_gimmick", gimmick_sources))

if args.battle_effects:
    import battle_effect

    if not args.battle_effects.is_file():
        parser.error(f"missing battle effects CSV: {args.battle_effects}")
    member_editors.append((battle_effect.ARCHIVE, "battle_effect", "battle_effect",
                           {battle_effect.MEMBER: args.battle_effects.as_posix()}))

if args.monbattle_index:
    import monbattle_index

    if not args.monbattle_index.is_file():
        parser.error(f"missing battle monster index CSV: {args.monbattle_index}")
    member_editors.append((monbattle_index.ARCHIVE, "monbattle_index", "monbattle_index",
                           {monbattle_index.MEMBER: args.monbattle_index.as_posix()}))

if args.deck_diagnosis:
    import deck_diagnosis

    if not args.deck_diagnosis.is_file():
        parser.error(f"missing deck diagnosis CSV: {args.deck_diagnosis}")
    member_editors.append((deck_diagnosis.ARCHIVE, "deck_diagnosis", "deck_diagnosis",
                           {deck_diagnosis.MEMBER: args.deck_diagnosis.as_posix()}))

if args.opponents:
    import opponents

    if not args.opponents.is_file():
        parser.error(f"missing opponents CSV: {args.opponents}")
    member_editors.append((opponents.ARCHIVE, "opponents", "opponents",
                           {member: args.opponents.as_posix() for member in opponents.MEMBERS}))

if args.evalplayer:
    import evalplayer

    if not args.evalplayer.is_file():
        parser.error(f"missing EvalPlayer CSV: {args.evalplayer}")
    member_editors.append((evalplayer.ARCHIVE, "evalplayer", "evalplayer",
                           {evalplayer.MEMBER: args.evalplayer.as_posix()}))

if args.rader_map:
    import rader_map

    if not args.rader_map.is_file():
        parser.error(f"missing minimap CSV: {args.rader_map}")
    member_editors.append((rader_map.ARCHIVE, "rader_map", "rader_map",
                           {rader_map.MEMBER: args.rader_map.as_posix()}))

if args.rpg_font:
    import rpg_font

    if not args.rpg_font.is_file():
        parser.error(f"missing RPG font sheet: {args.rpg_font}")
    member_editors.append((rpg_font.ARCHIVE, "rpg_font", "rpg_font",
                           {rpg_font.MEMBER: args.rpg_font.as_posix()}))

if args.fonts:
    import lcfont

    font_sources = {}
    for path in sorted(args.fonts.glob("*.png")):
        if not path.is_file():
            continue
        if path.stem not in lcfont.FONTS:
            parser.error(f"unknown LCFont sheet: {path}")
        font_sources[path.stem] = path.as_posix()
    if not font_sources:
        parser.error(f"no LCFont PNG files in {args.fonts}")
    member_editors.append((lcfont.ARCHIVE, "fonts", "lcfont", font_sources))

if args.fw_fonts:
    import fw_font

    try:
        fw_sources = fw_font.sources(args.fw_fonts)
    except ValueError as error:
        parser.error(str(error))
    member_editors.append((fw_font.ARCHIVE, "fw_fonts", "fw_font", fw_sources))

command_sources = {}
if args.tutorial_commands:
    for path in sorted(args.tutorial_commands.glob("tuto_cmd_*.csv")):
        if path.is_file():
            command_sources[path.with_suffix(".lzbin").name] = path.as_posix()
    if not command_sources:
        parser.error(f"no tutorial command files in {args.tutorial_commands}")

limit_sources = {}
if args.limits:
    for stem in card_limit.LISTS:
        path = args.limits / f"{stem}.json"
        if path.is_file():
            limit_sources[f"{stem}.bin"] = path.as_posix()
    if not limit_sources:
        parser.error(f"no supported limitYYYYMM.json files in {args.limits}")
text_sources = {}
if args.card_text:
    for language in card_text.LANGUAGES:
        path = args.card_text / f"card_text_{language}.jsonl"
        if path.is_file():
            text_sources[language] = path.as_posix()
    if not text_sources:
        parser.error(f"no supported card_text_<language>.jsonl files in {args.card_text}")
kana_sources = {}
if args.card_kana:
    for language in card_kana.PAIRS:
        path = args.card_kana / f"card_kana_{language}.jsonl"
        if path.is_file():
            kana_sources[language] = path.as_posix()
    if not kana_sources:
        parser.error(f"no supported card_kana_<language>.jsonl files in {args.card_kana}")
sort_sources = {}
if args.card_sort:
    for language in card_text.LANGUAGES:
        path = args.card_sort / f"card_sort_{language}.csv"
        if path.is_file():
            sort_sources[language] = path.as_posix()
    if not sort_sources:
        parser.error(f"no supported card_sort_<language>.csv files in {args.card_sort}")

platform = get_platform()
if platform is None:
    sys.exit(1)
IS_WINDOWS = platform.system == "windows"
EXE = platform.exe
PYTHON = Path(sys.executable).as_posix()

# Tool paths as ninja targets (DSD, OBJDIFF, SJISWRAP) and as commands (*_CMD): commands need an
# explicit "./" or ".\\" because Windows does not search the current directory.
DSD = args.dsd.as_posix() if args.dsd else f"dsd{EXE}"
OBJDIFF = f"objdiff-cli{EXE}"
SJISWRAP = "sjiswrap.exe"
WINE = "" if IS_WINDOWS else args.wine
mwcc_root = args.compiler or tools_path / "mwccarm"
CC = mwcc_root / MWCC_VERSION / "mwccarm.exe"
LD = mwcc_root / MWCC_VERSION / "mwldarm.exe"
LICENSE = mwcc_root / "license.dat"


def native(path: Path | str) -> str:
    """Path in the host's native form (cmd.exe needs backslashes for executables)."""
    return os.path.normpath(str(path))


def command_path(path: str) -> str:
    """Form of a repo-relative executable path that both ninja and cmd.exe can run."""
    if os.path.isabs(path):
        return native(path)
    return (".\\" if IS_WINDOWS else "./") + native(path)


DSD_CMD = command_path(DSD)
OBJDIFF_CMD = command_path(OBJDIFF)
SJISWRAP_CMD = command_path(SJISWRAP)


def with_license(command: str) -> str:
    """CodeWarrior needs LM_LICENSE_FILE; without it, it pops up a FLEXlm dialog on Windows."""
    if IS_WINDOWS:
        return f"cmd /c set LM_LICENSE_FILE={native(LICENSE)}&& {command}"
    return f"LM_LICENSE_FILE={LICENSE} {command}"


# ---------------------------------------------------------------------------
# Project model
# ---------------------------------------------------------------------------


def get_config_files(game_config: Path, name: str) -> list[str]:
    return sorted(
        (Path(root) / file).as_posix()
        for root, _, files in os.walk(game_config)
        for file in files
        if file == name
    )


def source_files() -> list[Path]:
    files = []
    for top in (src_path, libs_path):
        for root, _, names in os.walk(top):
            files.extend(Path(root) / n for n in names if Path(n).suffix in (".c", ".cpp"))
    return sorted(files)


class Project:
    def __init__(self, version: str, delinks_json: dict[str, Any] | None):
        self.version = version
        self.game_config = config_path / version
        self.build = build_path / version
        self.extract = extract_path / version
        self.delinks_json = delinks_json
        self.delinks_files = get_config_files(self.game_config, "delinks.txt")
        self.relocs_files = get_config_files(self.game_config, "relocs.txt")
        self.symbols_files = get_config_files(self.game_config, "symbols.txt")

    def dsd_configs(self) -> list[str]:
        return self.delinks_files + self.relocs_files + self.symbols_files

    @property
    def arm9_config(self) -> str:
        return (self.game_config / "arm9" / "config.yaml").as_posix()

    @property
    def baserom(self) -> Path:
        return orig_path / f"baserom_{self.version}.nds"

    @property
    def extract_config(self) -> str:
        return (self.extract / "config.yaml").as_posix()

    @property
    def arm9_o(self) -> str:
        return (self.build / "arm9.o").as_posix()

    @property
    def rom_raw(self) -> str:
        return (self.build / f"{GAME}_{self.version}_raw.nds").as_posix()

    @property
    def rom(self) -> str:
        return (self.build / f"{GAME}_{self.version}.nds").as_posix()

    @property
    def sha1_file(self) -> str:
        return f"{GAME}_{self.version}.sha1"

    def files(self) -> list[dict[str, str]]:
        return self.delinks_json["files"] if self.delinks_json else []

    def delink_outputs(self) -> list[str]:
        return sorted({Path(f["delink_file"]).as_posix() for f in self.files()})

    def objects_to_link(self) -> list[str]:
        return [Path(f["object_to_link"]).as_posix() for f in self.files()]


# ---------------------------------------------------------------------------
# Checks run at configure time
# ---------------------------------------------------------------------------


def check_baserom(project: Project) -> None:
    expected = VERSIONS[project.version]["baserom_sha1"]
    if not project.baserom.is_file():
        sys.exit(f"Missing base ROM: put your dump at {project.baserom} (see orig/README.md)")
    actual = hashlib.sha1(project.baserom.read_bytes()).hexdigest()
    if actual != expected:
        sys.exit(
            f"{project.baserom} has SHA-1 {actual}, expected {expected}.\n"
            "Use a clean dump of the right version; do not change this check."
        )


def dsd_is_ready() -> bool:
    try:
        out = subprocess.run([DSD_CMD, "--version"], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return False
    version = out.stdout.strip().split(" ")[-1]
    return args.dsd is not None or f"v{version.lstrip('v')}" == DSD_VERSION


def load_delinks_json(project: Project) -> dict[str, Any] | None:
    if not Path(project.arm9_config).is_file():
        sys.exit(f"Missing {project.arm9_config}: run dsd init first (see docs/toolchain.md)")
    out = subprocess.run(
        [DSD_CMD, "json", "delinks", "--config-path", project.arm9_config],
        capture_output=True,
        text=True,
        check=False,
    )
    if out.returncode != 0:
        sys.exit(f"dsd json delinks failed:\n{out.stderr.strip()}")
    return json.loads(out.stdout)


# ---------------------------------------------------------------------------
# build.ninja
# ---------------------------------------------------------------------------


def write_rules(n: ninja_syntax.Writer, project: Project) -> None:
    includes = [root_path / "include"] + [
        Path(root) / d for root, dirs, _ in os.walk(libs_path) for d in dirs if d == "include"
    ]
    cc_includes = " ".join(f"-i {native(p)}" for p in includes)
    bios_flag = f"--arm7-bios {arm7_bios_path.as_posix()}" if arm7_bios_path.is_file() else ""
    define = VERSIONS[project.version]["define"]

    n.variable("python", PYTHON)
    n.newline()
    n.rule("download_tool", "$python tools/download_tool.py $tool $tag --path $path", description="DOWNLOAD $tool $tag")
    n.rule("extract", f"{DSD_CMD} {DSD_BASE_FLAGS} rom extract --rom $in --output-path $output_path {bios_flag}", description="EXTRACT $in")
    n.rule("delink", f"{DSD_CMD} {DSD_BASE_FLAGS} delink --config-path $config_path", description="DELINK")
    n.rule("disassemble", f"{DSD_CMD} {DSD_BASE_FLAGS} dis --config-path $config_path --asm-path $output_path --ual", description="DIS")
    n.rule("lcf", f"{DSD_CMD} {DSD_BASE_FLAGS} lcf --config-path $config_path", description="LCF")
    n.rule("layout", "$python tools/link_layout.py $in $layout $options", description="LAYOUT $layout")
    n.rule("card_ids", "$python tools/card_ids.py build $in $out $check_props", description="CARD IDS $out")
    n.rule("card_table", "$python tools/card_prop.py build --table $table $in $out", description="CARD TABLE $out")
    n.rule("card_text", "$python tools/card_text.py build $language $in $directory", description="CARD TEXT $language")
    n.rule("card_sort", "$python tools/card_sort.py build $language $in $directory", description="CARD SORT $language")
    n.rule("card_kana", "$python tools/card_kana.py build $language $in $directory", description="CARD KANA $language")
    n.rule("card_pictures", "$python tools/card_picture.py build $options $source $directory --list $directory/pictures$size.rsp",
           rspfile="$directory/pictures$size.rsp", rspfile_content="$pictures", description="CARD PICTURES $size")
    n.rule("decks", "$python tools/deck.py build $in $out", description="DECKS $out")
    n.rule("deck_index", "$python tools/deck_index.py build $in $directory", description="DECK INDEX $out")
    n.rule("name_filter", "$python tools/name_filter.py build $in $directory", description="NAME FILTER $out")
    n.rule("question", "$python tools/ydq.py build $in $out", description="QUESTION $out")
    n.rule("tutorial_text", "$python tools/tutorial_text.py build $language $in $out", description="TUTORIAL TEXT $language")
    n.rule("tutorial_cmd", "$python tools/tutorial_cmd.py build $in $out", description="TUTORIAL COMMANDS $out")
    n.rule("rpg_text", "$python tools/rpg_text.py build $in $directory $extra_lines $price", description="RPG TEXT $out")
    n.rule("game_text", "$python tools/game_text.py build $in $bin2 $directory", description="GAME TEXT $out")
    n.rule("pack_text", "$python tools/pack_text.py build $language $in $directory", description="PACK TEXT $language")
    n.rule("talk", "$python tools/talk.py build $language $in $directory", description="TALK $language")
    n.rule("pack_many", "$python tools/pac.py pack $in $directory $out --replace-list $out.rsp",
           rspfile="$out.rsp", rspfile_content="$replacements", description="PACK $out")
    n.rule("card_limit", "$python tools/card_limit.py build $in $out", description="LIMIT $out")
    n.rule("lcfont", "$python tools/lcfont.py build $in $out", description="FONT $out")
    n.rule("fw_font", "$python tools/fw_font.py build $in $out", description="FW FONT $out")
    n.rule("rader_map", "$python tools/rader_map.py build $in $out", description="MINIMAPS $out")
    n.rule("evalplayer", "$python tools/evalplayer.py build $in $out", description="EVALPLAYER $out")
    n.rule("opponents", "$python tools/opponents.py build $in $out", description="OPPONENTS $out")
    n.rule("battle_effect", "$python tools/battle_effect.py build $in $out", description="BATTLE EFFECTS $out")
    n.rule("deck_diagnosis", "$python tools/deck_diagnosis.py build $in $out", description="DECK DIAGNOSIS $out")
    n.rule("monbattle_index", "$python tools/monbattle_index.py build $in $out", description="BATTLE MONSTER INDEX $out")
    n.rule("rpg_font", "$python tools/rpg_font.py build $in $out", description="RPG FONT $out")
    n.rule("race_road", "$python tools/race_road.py build $in $out", description="ROAD $out")
    n.rule("race_gimmick", "$python tools/race_gimmick.py build $in $out", description="GIMMICK $out")
    n.rule("pack_pac", "$python tools/pac.py pack $in $directory $out $options", description="PACK $out")
    n.rule("narc", "$python tools/narc.py build $in $out", description="NARC $out")
    n.rule("rpg_ws", "$python tools/rpg_ws.py build $in $out $extra_lines $prize_ids $price", description="RPG SCRIPT $out")
    n.rule("rpg_refs", "$python tools/rpg_refs.py $in --base $baserom --csv $out --replace",
           description="RPG REFERENCES $out")
    n.rule("pack_lz", "$python tools/pac.py pack $in $directory $out $options --raw-list $out.rsp",
           rspfile="$out.rsp", rspfile_content="$raw", description="PACK LZ $out")
    n.rule("pac_config", "$python tools/pac.py rom-config $in $files $out", description="PAC CONFIG")
    n.rule("copy_file", '$python -c "import shutil, sys; shutil.copyfile(*sys.argv[1:])" $in $out',
           description="COPY $out")
    n.rule("check_shift", "$python tools/check_shift.py $version $out", description="CHECK $out")

    mwcc = f'{WINE} {SJISWRAP_CMD} {native(CC)} {CC_FLAGS} {cc_includes} -d {define} $cc_flags -MD -c $in -o $basedir'.strip()
    if not IS_WINDOWS:
        mwcc += " && $python tools/transform_dep.py $basefile.d $basefile.d"
    n.rule("mwcc", with_license(mwcc), depfile="$basefile.d", description="MWCC $in")
    n.rule("mwld", with_license(f"{WINE} {native(LD)} {LD_FLAGS} $extra_ld_flags @$objects_file $lcf_file -o $out".strip()), description="MWLD $out")

    n.rule("rom_config", f"{DSD_CMD} {DSD_BASE_FLAGS} rom config --elf $in --config $config_path", description="ROM CONFIG")
    n.rule("rom_build", f"{DSD_CMD} {DSD_BASE_FLAGS} rom build --config $in --rom $out {bios_flag}", description="ROM BUILD $out")
    n.rule("header_crc", "$python tools/fix_header_crc.py $in --baserom $baserom -o $out", description="HEADER CRC $out")
    n.rule("sha1", "$python tools/sha1.py $in -c $sha1_file", description="SHA1 $in")
    n.rule("check_modules", f"{DSD_CMD} {DSD_BASE_FLAGS} check modules --config-path $config_path --fail", description="CHECK modules")
    n.rule("check_symbols", f"{DSD_CMD} {DSD_BASE_FLAGS} check symbols --config-path $config_path --elf-path $elf_path --fail --max-lines 20", description="CHECK symbols")
    objdiff_args = f'--scratch --compiler {DECOMP_ME_COMPILER} --c-flags "{CC_FLAGS}" --custom-make ninja'
    n.rule("objdiff", f"$python tools/objdiff_config.py $out $comparison {DSD_CMD} {DSD_BASE_FLAGS} "
           f"objdiff --config-path $config_path {objdiff_args}", description="OBJDIFF")
    n.rule("objdiff_report", f"{OBJDIFF_CMD} report generate -o $out", description="REPORT $out")
    n.rule("code_progress", "$python tools/code_progress.py", description="CODE PROGRESS")
    n.rule("check_progress", "$python tools/code_progress.py --check-readme --inventory $inventory",
           description="CHECK README PROGRESS")
    n.rule("pac_inventory", "$python tools/pac_inventory.py $in $out", description="PAC INVENTORY $out")
    configure_args = subprocess.list2cmdline(sys.argv[1:])
    n.rule("configure", f"$python tools/configure.py {configure_args}", generator=True, description="CONFIGURE")
    n.newline()


def write_downloads(n: ninja_syntax.Writer) -> None:
    downloads = []
    if args.dsd is None:
        n.build(DSD, "download_tool", variables={"tool": "dsd", "tag": DSD_VERSION, "path": DSD})
        downloads.append(DSD)
    n.build(OBJDIFF, "download_tool", variables={"tool": "objdiff", "tag": OBJDIFF_VERSION, "path": OBJDIFF})
    downloads.append(OBJDIFF)
    n.build(SJISWRAP, "download_tool", variables={"tool": "sjiswrap", "tag": SJISWRAP_VERSION, "path": SJISWRAP})
    downloads.append(SJISWRAP)
    if args.compiler is None:
        outputs = [CC.as_posix(), LD.as_posix(), LICENSE.as_posix()]
        n.build(outputs, "download_tool", variables={"tool": "mwccarm", "tag": "latest", "path": tools_path.as_posix()})
        downloads.extend(outputs)
    if not IS_WINDOWS and WINE == "./wibo":
        n.build("wibo", "download_tool", variables={"tool": "wibo", "tag": WIBO_VERSION, "path": "wibo"})
        downloads.append("wibo")
    n.build("download_tools", "phony", downloads)
    n.newline()


def write_link(n: ninja_syntax.Writer, project: Project, lcf: str, objects: str, variant: str = "") -> None:
    directory = project.build / variant
    layout = (directory / "link.lcf").as_posix()
    config = project.arm9_config
    outputs = [layout]
    extra_objects = []
    dependencies = ["tools/link_layout.py", project.arm9_config]
    options = ""
    if variant:
        config = (directory / "config.yaml").as_posix()
        outputs.append(config)
        options = f"--config {project.arm9_config}"
        if variant.startswith("shift"):
            options += f" --shift {variant}"
        elif variant == "mod":
            options += f" --objects {objects}"
            dependencies.extend([objects, *project.objects_to_link()])
            if args.course5_pitch:
                pitch = directory / "course5_pitch.o"
                n.build(pitch.as_posix(), "mwcc", "mods/course5_pitch.c",
                        implicit=[CC.as_posix(), SJISWRAP, LICENSE.as_posix()],
                        variables={"cc_flags": "-lang=c", "basedir": native(directory),
                                   "basefile": pitch.with_suffix("").as_posix()})
                options += " --course5-pitch"
                dependencies.append("tools/course5_pitch.py")
                objects = (directory / "objects.txt").as_posix()
                effects = (directory / "race_effects_mod.o").as_posix()
                outputs.extend([objects, effects])
                extra_objects.extend([pitch.as_posix(), effects])

    n.build(outputs, "layout", lcf, implicit=dependencies,
            variables={"layout": layout, "options": options})
    elf = (directory / "arm9.o").as_posix()
    # mwldarm needs the output directory to exist. Track its side outputs so
    # Ninja creates the directory and relinks if any module goes missing.
    module_names = ["arm9", "itcm", "dtcm"] + [
        f"arm9_{Path(path).parent.name}" for path in project.delinks_files if "/overlays/" in path
    ]
    modules = [(directory / "build" / f"{name}.bin").as_posix() for name in module_names]
    n.build(elf, "mwld", project.objects_to_link() + [layout, objects] + extra_objects,
            implicit=[LD.as_posix(), LICENSE.as_posix()],
            implicit_outputs=modules,
            variables={"extra_ld_flags": ARM9_LD_FLAGS, "lcf_file": layout, "objects_file": objects})

    rom_config = (directory / "build" / "rom_config.yaml").as_posix()
    raw = (directory / Path(project.rom_raw).name).as_posix()
    rom = (directory / Path(project.rom).name).as_posix()
    metadata = [(directory / "build" / f"{name}.yaml").as_posix()
                for name in ("arm9", "itcm", "dtcm", "arm9_overlays")]
    n.build(rom_config, "rom_config", elf, implicit=[DSD, config], implicit_outputs=metadata,
            variables={"config_path": config})
    n.build(raw, "rom_build", rom_config, implicit=[DSD])
    n.build(rom, "header_crc", raw, implicit=[project.baserom.as_posix(), "tools/fix_header_crc.py"],
            variables={"baserom": project.baserom.as_posix()})
    if variant.startswith("shift"):
        n.build(variant, "check_shift", [rom, "sha1"], implicit=["tools/check_shift.py"],
                variables={"version": project.version})
    else:
        n.build(variant or "rom", "phony", rom)
    n.newline()


MemberSources = dict[str, dict[str, list[str]]]


def raw_sources(files: dict[str, bytes]) -> MemberSources:
    """Resolve editable graphics and compressed members before writing Ninja."""
    sources = {}
    for root, pattern in ((args.lz, "*.raw"), (args.narcs, "*" + pac.NARC_SUFFIX),
                          (args.palettes, ("*.lz*.csv", "*.5bg.csv", "*.5pl.csv")),
                          (args.tiles, ("*.lz*.png", "*.5bg.png")), (args.maps, ("*.lz*.map.csv", "*.5bg.map.csv")),
                          (args.cells, "*" + pac.CELL_SUFFIX), (args.animations, "*" + pac.ANIMATION_SUFFIX),
                          (args.multicells, "*.lznm[ac]r.csv"), (args.rpg_mes, "*" + pac.RPG_MES_SUFFIX),
                          (args.rpg_ws, "*" + pac.RPG_WS_SUFFIX), (args.nsb, pac.NSB_PATTERN)):
        if not root:
            continue
        found = False
        patterns = pattern if isinstance(pattern, tuple) else (pattern,)
        for raw in (path for glob in patterns for path in root.rglob(glob)):
            if pattern in ("*" + pac.NARC_SUFFIX, "*" + pac.RPG_WS_SUFFIX, pac.NSB_PATTERN):
                if not raw.is_dir():
                    continue
            elif not raw.is_file():
                continue
            if "*.lz*.csv" in patterns and raw.name.endswith(
                    (*pac.MAP_SUFFIXES, pac.BLOCK_SUFFIX, pac.SCREEN_SUFFIX, pac.CELL_SUFFIX,
                     pac.ANIMATION_SUFFIX, *pac.MULTICELL_SUFFIXES)):
                continue
            found = True
            archive = raw.parent.relative_to(root).as_posix()
            path = f"Data_arc_pac/{archive}.pac"
            sources.setdefault(path, []).append(raw)
        if not found:
            parser.error(f"no <archive>/{' or '.join(patterns)} files in {root}")
    result = {}
    for path, inputs in sources.items():
        if path not in files:
            parser.error(f"unknown archive: {path}")
        names = {pac.safe_name(name): name for name, _ in pac.parse_pac(files[path]) if pac.has_source(name)}
        try:
            groups = pac.group_sources(inputs)
        except ValueError as error:
            parser.error(str(error))
        for filename, edits in groups.items():
            if filename not in names:
                parser.error(f"no editable member {filename} in {path}")
            result.setdefault(path, {})[names[filename]] = [src.as_posix() for src in edits.values()]
    if rpg_sources:
        indexes = dict(pac.parse_pac(files[f"Data_arc_pac/{rpg_text.INDEX}.pac"]))
        texts = dict(pac.parse_pac(files[f"Data_arc_pac/{rpg_text.TEXT}.pac"]))
        for idx, (txt, source) in rpg_sources.items():
            if idx not in indexes or txt not in texts:
                parser.error(f"no RPG message pair for {source}")
    edited = set()
    for archive, _, _, sources_by_name in member_editors:
        members = dict(pac.parse_pac(files[archive]))
        for name in sources_by_name:
            if name not in members:
                parser.error(f"no member {name} in {archive}")
            if name in result.get(archive, {}) or (archive, name) in edited:
                parser.error(f"conflicting inputs for {name} in {archive}")
            edited.add((archive, name))
    if command_sources:
        path = "Data_arc_pac/tutorial.pac"
        members = dict(pac.parse_pac(files[path]))
        for name in command_sources:
            if name not in members:
                parser.error(f"no tutorial commands {name} in {path}")
            if name in result.get(path, {}):
                parser.error(f"conflicting inputs for {name} in {path}")
    for path, questions in question_sources.items():
        if path not in files:
            parser.error(f"unknown archive: {path}")
        members = dict(pac.parse_pac(files[path]))
        for name, source in questions.items():
            if name not in members:
                parser.error(f"no duel question {name} in {path}")
            if members[name].startswith(b"YQ") != source.endswith(".json"):
                parser.error(f"wrong duel question format for {source}")
            if name in result.get(path, {}):
                parser.error(f"conflicting inputs for {name} in {path}")
    return result


def write_pac_build(n: ninja_syntax.Writer, project: Project, files: dict[str, bytes],
                    raw: MemberSources) -> None:
    """Track editable members as inputs only. Ninja must never re-extract over edits."""
    directory = project.build / "pac"
    bin2 = extract_path / f"{project.version}_pac" / "Data_arc_pac" / "bin2"
    ids = bin2 / "card_intid.bin"
    if args.card_ids:
        ids = directory / "generated" / "card_intid.bin"
        dependencies = ["tools/card_ids.py", "tools/card_prop.py"]
        # A rebuilt property table checks its own rows against the generated IDs.
        check_props = ""
        if not args.card_props:
            props = (bin2 / "card_prop.bin").as_posix()
            dependencies.append(props)
            check_props = f'--properties "{props}"'
        n.build(ids.as_posix(), "card_ids", args.card_ids.as_posix(),
                implicit=dependencies, variables={"check_props": check_props})
    outputs = []
    rpg_files = {}
    if rpg_sources:
        folder = directory / "rpg_text"
        indexes = {}
        texts = {}
        for idx, (txt, text_path) in rpg_sources.items():
            template = extract_path / f"{project.version}_pac" / "Data_arc_pac" / rpg_text.INDEX / idx
            indexes[idx] = (folder / idx).as_posix()
            texts[txt] = (folder / txt).as_posix()
            deps = ["tools/rpg_text.py", "tools/message_text.py", "tools/card_text.py", "tools/card_prop.py"]
            variables = {"directory": folder.as_posix()}
            group = idx.split("_")[0]
            if group in offer_prices:
                deps.extend([offer_prices[group], "tools/rpg_price.py"])
                variables["price"] = f'--price "{offer_prices[group]}"'
            extra = extra_lines.get(group)
            if extra:
                deps.append(extra)
                variables["extra_lines"] = f'--extra-lines "{extra}"'
            n.build([indexes[idx], texts[txt]], "rpg_text", [text_path, template.as_posix()],
                    implicit=deps, variables=variables)
        rpg_files[f"Data_arc_pac/{rpg_text.INDEX}.pac"] = indexes
        rpg_files[f"Data_arc_pac/{rpg_text.TEXT}.pac"] = texts
    for path, data in files.items():
        template = (project.extract / "files" / path).as_posix()
        output = (directory / "files" / path).as_posix()
        outputs.append(output)
        if path.endswith(".pac"):
            source = extract_path / f"{project.version}_pac" / Path(path).with_suffix("")
            if path == "Data_arc_pac/deck.pac" and args.decks:
                n.build(output, "decks", [template, ids.as_posix(), args.decks.as_posix()],
                        implicit=["tools/deck.py", "tools/card_prop.py", "tools/pac.py"])
                continue
            members = {name: (source / pac.safe_name(name)).as_posix() for name, _ in pac.parse_pac(data)}
            if path in rpg_files:
                members.update(rpg_files[path])
                replacements = json.dumps(list(rpg_files[path].values())).replace("$", "$$")
                n.build(output, "pack_many", template, implicit=["tools/pac.py", *members.values()],
                        variables={"directory": source.as_posix(), "replacements": replacements})
                continue
            options = []
            for archive, subdir, rule, sources_by_name in member_editors:
                if path != archive:
                    continue
                for name, edit in sources_by_name.items():
                    generated = (directory / subdir / name).as_posix()
                    dependencies = [f"tools/{rule}.py"]
                    if rule in ("opponents", "deck_diagnosis", "monbattle_index"):
                        inputs = [edit, ids.as_posix()]
                        dependencies.append("tools/card_prop.py")
                    elif rule in ("fw_font", "rader_map", "evalplayer", "battle_effect"):
                        inputs = [edit]
                        if rule == "fw_font" and fw_font.FONTS[name].latin:
                            dependencies.append(Path(edit).with_suffix(".csv").as_posix())
                    else:
                        inputs = [members[name], edit]
                        dependencies.append("tools/lz.py")
                        if rule == "rpg_font":
                            dependencies.append("tools/lcfont.py")
                    n.build(generated, rule, inputs, implicit=dependencies)
                    members[name] = generated
                    options.append(f"--replace {generated}")
            if path in question_sources:
                for name, text_path in question_sources[path].items():
                    generated = (directory / "questions" / Path(path).stem / name).as_posix()
                    n.build(generated, "question", [members[name], text_path, ids.as_posix()],
                            implicit=["tools/ydq.py", "tools/yq.py", "tools/card_prop.py", "tools/lz.py"])
                    members[name] = generated
                    options.append(f"--replace {generated}")
            if path == "Data_arc_pac/tutorial.pac":
                for name, csv_path in command_sources.items():
                    generated = (directory / "generated" / name).as_posix()
                    n.build(generated, "tutorial_cmd", [csv_path, ids.as_posix()],
                            implicit=["tools/tutorial_cmd.py", "tools/tutorial_text.py", "tools/message_text.py", "tools/card_text.py",
                                      "tools/card_prop.py", "tools/lz.py"])
                    members[name] = generated
                    options.append(f"--replace {generated}")
                for language, text_path in tutorial_sources.items():
                    name = f"tuto_text_{language}.bin"
                    generated = (directory / "generated" / name).as_posix()
                    n.build(generated, "tutorial_text", [text_path],
                            implicit=["tools/tutorial_text.py", "tools/message_text.py", "tools/card_text.py", "tools/card_prop.py"],
                            variables={"language": language})
                    members[name] = generated
                    options.append(f"--replace {generated}")
            if path == "Data_arc_pac/card.pac" and picture_sources:
                folder = directory / "generated"
                scripts = ["tools/card_picture.py", "tools/card_picture64.py", "tools/card_prop.py", "tools/bgtiles.py", "tools/bgmap.py",
                           "tools/ntbg.py", "tools/ncgr.py", "tools/nclr.py", "tools/lz.py"]
                for size, paths in picture_sources.items():
                    names = [card_picture64.DATA] if size == 64 else [card_picture.DATA, card_picture.INDEX]
                    n.build([(folder / name).as_posix() for name in names], "card_pictures",
                            [members[name] for name in names], implicit=[*scripts, *paths],
                            variables={"source": source.as_posix(), "directory": folder.as_posix(),
                                       "size": str(size), "options": "--large" if size == 64 else "",
                                       "pictures": json.dumps(paths).replace("$", "$$")})
                    for name in names:
                        members[name] = (folder / name).as_posix()
                        options.append(f"--replace {members[name]}")
            if path == "Data_arc_pac/bin.pac":
                if args.name_filter:
                    folder = directory / "generated"
                    generated_files = [(folder / name).as_posix() for name in name_filter.MEMBERS]
                    n.build(generated_files, "name_filter", args.name_filter.as_posix(),
                            implicit=["tools/name_filter.py"], variables={"directory": folder.as_posix()})
                    for name, generated in zip(name_filter.MEMBERS, generated_files):
                        members[name] = generated
                        options.append(f"--replace {generated}")
                if args.deck_index:
                    folder = directory / "generated"
                    # Check actual output members, including a simultaneous --decks build.
                    decks = directory / "files" / "Data_arc_pac" / "deck.pac"
                    generated_files = []
                    for name in (deck_index.INDEX, deck_index.NAMES):
                        members[name] = (folder / name).as_posix()
                        generated_files.append(members[name])
                        options.append(f"--replace {members[name]}")
                    n.build(generated_files, "deck_index", [args.deck_index.as_posix(), decks.as_posix()],
                            implicit=["tools/deck_index.py", "tools/pac.py"],
                            variables={"directory": folder.as_posix()})
                for language, text_path in talk_sources.items():
                    folder = directory / "generated"
                    names = talk.filenames(language)
                    generated_files = [(folder / name).as_posix() for name in names]
                    n.build(generated_files, "talk", [text_path, members[names[0]], members[names[1]]],
                            implicit=["tools/talk.py", "tools/message_text.py", "tools/card_text.py", "tools/card_prop.py"],
                            variables={"directory": folder.as_posix(), "language": language})
                    for name, generated in zip(names, generated_files):
                        members[name] = generated
                        options.append(f"--replace {generated}")
                for language, text_path in pack_text_sources.items():
                    folder = directory / "generated"
                    generated_files = []
                    for name in pack_text.filenames(language):
                        members[name] = (folder / name).as_posix()
                        generated_files.append(members[name])
                        options.append(f"--replace {members[name]}")
                    n.build(generated_files, "pack_text", [text_path],
                            implicit=["tools/pack_text.py", "tools/message_text.py", "tools/card_text.py", "tools/card_prop.py"],
                            variables={"directory": folder.as_posix(), "language": language})
                for name, json_path in limit_sources.items():
                    generated = (directory / "generated" / name).as_posix()
                    n.build(generated, "card_limit", [json_path, ids.as_posix()],
                            implicit=["tools/card_limit.py", "tools/card_prop.py"])
                    members[name] = generated
                    options.append(f"--replace {generated}")
            if path == "Data_arc_pac/bin2.pac":
                if args.card_ids:
                    members["card_intid.bin"] = ids.as_posix()
                    options.append(f"--replace {ids.as_posix()}")
                for names, text_path in game_sources.items():
                    folder = directory / "generated"
                    generated_files = [(folder / name).as_posix() for name in names]
                    n.build(generated_files, "game_text", [text_path],
                            implicit=[members[name] for name in names] + ["tools/game_text.py", "tools/message_text.py",
                                                                         "tools/card_text.py", "tools/card_prop.py"],
                            variables={"directory": folder.as_posix(), "bin2": source.as_posix()})
                    for name, generated in zip(names, generated_files):
                        members[name] = generated
                        options.append(f"--replace {generated}")
                tables = {
                    "prop": args.card_props, "pack": args.card_packs, "pass": args.card_passwords,
                    "pwcost": args.card_password_costs, "genre": args.card_genres, "link": args.card_links,
                }
                for table, csv_path in tables.items():
                    if csv_path is None:
                        continue
                    name = f"card_{table}.bin"
                    generated = (directory / "generated" / name).as_posix()
                    dependencies = ["tools/card_prop.py"]
                    if table == "link":
                        dependencies.extend(["tools/card_link.py", "src/main/card.c", "include/card_archetype.h"])
                    n.build(generated, "card_table", [csv_path.as_posix(), members["card_intid.bin"]],
                            implicit=dependencies, variables={"table": table})
                    members[name] = generated
                    options.append(f"--replace {generated}")
                for rule, editor, sources in (
                    ("card_text", card_text, text_sources),
                    ("card_sort", card_sort, sort_sources),
                    ("card_kana", card_kana, kana_sources),
                ):
                    folder = directory / "generated"
                    scripts = ["tools/card_text.py", "tools/card_prop.py"]
                    if rule != "card_text":
                        scripts.append(f"tools/{rule}.py")
                    for language, edit_path in sources.items():
                        generated_files = []
                        for name in editor.filenames(language):
                            members[name] = (folder / name).as_posix()
                            generated_files.append(members[name])
                            options.append(f"--replace {members[name]}")
                        n.build(generated_files, rule, [edit_path, members["card_intid.bin"]],
                                implicit=scripts, variables={"directory": folder.as_posix(), "language": language})
            variables = {"directory": source.as_posix(), "options": " ".join(options)}
            scripts = ["tools/pac.py"]
            if path in raw:
                inputs = []
                for name, paths in raw[path].items():
                    original = members.pop(name)
                    if paths[0].endswith(pac.NARC_SUFFIX):
                        folder = Path(paths[0])
                        generated = (directory / "narcs" / Path(path).stem / folder.name).as_posix()
                        patterns = ("*.bin", "*_visanm.csv", "*_texanm.csv", "*_texptn.csv",
                                    "*_matanm.csv", "*_mdlanm.csv", "*_mdl.csv", "*_mdl.materials.csv",
                                    "*_mdl.palettes.csv")
                        sources = sorted(p.as_posix() for pattern in patterns
                                         for p in folder.glob(pattern) if p.is_file())
                        n.build(generated, "narc", [original, paths[0]],
                                implicit=["tools/narc.py", "tools/yiva.py", "tools/yita.py",
                                          "tools/yima_pattern.py", "tools/yima_material.py",
                                          "tools/yica.py", "tools/yimd.py", "tools/yimd_material.py",
                                          "tools/yimd_texture.py", "tools/nclr.py", "tools/ntbg.py", "tools/lz.py", *sources])
                        inputs.append(generated)
                    elif paths[0].endswith(pac.RPG_WS_SUFFIX):
                        folder = Path(paths[0])
                        generated = (directory / "rpg_ws" / folder.name).as_posix()
                        sources = [(folder / file).as_posix() for file in ("code.csv", "data.bin")]
                        for optional in ("paths.csv", "label.csv", "backgrounds.csv", "before_wait.csv",
                                         "before_message.csv", "message_if.csv", "message_choice.csv",
                                         "race_courses.csv", "race_limits.csv", "shop_duels.csv", "campaign_duels.csv",
                                         "bik01_duels.csv", "pickup_dp.csv", "pickup_unlock.csv"):
                            if (folder / optional).is_file():
                                sources.append((folder / optional).as_posix())
                        script_options = {}
                        prizes = folder / "memory_prizes.csv"
                        if prizes.is_file():
                            sources.extend([prizes.as_posix(), ids.as_posix(), "tools/card_prop.py"])
                            script_options["prize_ids"] = f'--card-ids "{ids.as_posix()}"'
                        if folder.stem in offer_prices:
                            price = offer_prices[folder.stem]
                            sources.extend([price, "tools/rpg_price.py", "tools/message_text.py",
                                            "tools/card_text.py", "tools/card_prop.py"])
                            script_options["price"] = f'--price "{price}"'
                        extra = extra_lines.get(folder.stem)
                        if extra:
                            sources.extend([extra, "tools/rpg_text.py", "tools/message_text.py",
                                            "tools/card_text.py", "tools/card_prop.py"])
                            script_options["extra_lines"] = f'--extra-lines "{extra}"'
                        n.build(generated, "rpg_ws", [original, paths[0]],
                                implicit=["tools/rpg_ws.py", "tools/lz.py", *sources], variables=script_options)
                        inputs.append(generated)
                    else:
                        inputs.extend(paths)
                scripts.extend(inputs)
                scripts.append("tools/lz.py")
                resources = [Path(src) for src in inputs if Path(src).match(pac.NSB_PATTERN)]
                if resources:
                    scripts.extend(["tools/nsb.py", "tools/tex0.py", "tools/teximage.py",
                                    "tools/materials.py", "tools/geometry.py", "tools/nodes.py",
                                    "tools/scene.py", "tools/visibility.py", "tools/vis0.py",
                                    "tools/pat0.py", "tools/mat0.py", "tools/srt0.py",
                                    "tools/jnt0.py"])
                    for folder in resources:
                        scripts.append((folder / "name.txt").as_posix())
                        scripts.extend(sorted(p.as_posix() for p in folder.glob("*.bin") if p.is_file()))
                        for name in ("palette.csv", "textures.csv", "blocks.csv", "direct.csv",
                                     "materials.csv", "transforms.csv", "vertex_colors.csv", "texcoords.csv",
                                     "vertices.csv", "normals.csv", "translations.csv", "rotations.csv",
                                     "scales.csv", "visibility.csv", "visibility_frames.csv", "patterns.csv",
                                     "material_keys.csv", "transform_keys.csv", "joint_translations.csv",
                                     "joint_scales.csv", "joint_rotation_keys.csv",
                                     "joint_rotation_matrices.csv"):
                            if (folder / name).is_file():
                                scripts.append((folder / name).as_posix())
                        for pattern in ("texture_*.png", "block_*.png", "block_*.csv", "direct_*.png"):
                            scripts.extend(sorted(p.as_posix() for p in folder.glob(pattern)))
                if any(src.endswith(pac.RPG_MES_SUFFIX) for src in inputs):
                    scripts.extend(["tools/rpg_mes.py", "tools/card_text.py", "tools/card_prop.py"])
                bg_tiles = any(src.endswith(pac.BG_TILE_SUFFIXES) for src in inputs)
                screens = any(src.endswith(pac.SCREEN_SUFFIX) for src in inputs)
                if screens:
                    scripts.append("tools/nscr.py")
                multicells = any(src.endswith(pac.MULTICELL_SUFFIXES) for src in inputs)
                if multicells:
                    scripts.append("tools/multicell.py")
                animations = multicells or any(src.endswith(pac.ANIMATION_SUFFIX) for src in inputs)
                if animations:
                    scripts.append("tools/nanr.py")
                cells = animations or any(src.endswith(pac.CELL_SUFFIX) for src in inputs)
                if cells:
                    scripts.append("tools/ncer.py")
                textures = any(src.endswith((pac.TEXTURE_SUFFIX, pac.BLOCK_SUFFIX)) for src in inputs)
                if textures:
                    scripts.append("tools/nttx.py")
                if resources or textures:
                    scripts.append("tools/txblocks.py")
                if bg_tiles:
                    scripts.append("tools/bgtiles.py")
                if bg_tiles or screens or any(src.endswith(pac.MAP_SUFFIXES) for src in inputs):
                    scripts.append("tools/bgmap.py")
                if resources or bg_tiles or textures or screens or cells or any(
                        src.endswith((*pac.PALETTE_SUFFIXES, *pac.MAP_SUFFIXES)) for src in inputs):
                    scripts.extend(["tools/nclr.py", "tools/ntbg.py"])
                if resources or bg_tiles or textures or screens or cells or any(src.endswith(pac.CHARACTER_SUFFIXES) for src in inputs):
                    scripts.append("tools/ncgr.py")
                variables["raw"] = json.dumps(inputs).replace("$", "$$")
            n.build(output, "pack_lz" if path in raw else "pack_pac", template,
                    implicit=[*scripts, *members.values()], variables=variables)
        else:
            n.build(output, "copy_file", template)

    # A sibling configuration keeps every relative path except files_dir valid.
    metadata = project.build / "mod" / "build"
    config = (metadata / "rom_pac.yaml").as_posix()
    n.build(config, "pac_config", (metadata / "rom_config.yaml").as_posix(),
            implicit=["tools/pac.py"], variables={"files": (directory / "files").as_posix()})
    raw = (directory / Path(project.rom_raw).name).as_posix()
    rom = (directory / Path(project.rom).name).as_posix()
    n.build(raw, "rom_build", config, implicit=[DSD, *outputs])
    n.build(rom, "header_crc", raw, implicit=[project.baserom.as_posix(), "tools/fix_header_crc.py"],
            variables={"baserom": project.baserom.as_posix()})
    n.build("pac", "phony", rom)
    n.build("pac-sha1", "sha1", rom, implicit=[project.sha1_file], variables={"sha1_file": project.sha1_file})
    refs = (directory / "rpg_refs.csv").as_posix()
    n.build(refs, "rpg_refs", rom,
            implicit=[project.baserom.as_posix(), "tools/rpg_refs.py", "tools/rpg_ws.py", "tools/pac.py", "tools/lz.py"],
            variables={"baserom": project.baserom.as_posix()})
    n.build("rpg-refs", "phony", refs)
    n.newline()


def write_builds(n: ninja_syntax.Writer, project: Project, files: dict[str, bytes],
                 raw: MemberSources) -> None:
    tools_implicit = [CC.as_posix(), SJISWRAP, LICENSE.as_posix()]

    if not args.no_extract:
        n.build(project.extract_config, "extract", project.baserom.as_posix(), implicit=[DSD],
                implicit_outputs=[(project.extract / "files" / path).as_posix() for path in files],
                variables={"output_path": project.extract.as_posix()})
        n.newline()

    delink_outputs = project.delink_outputs()
    n.build(delink_outputs, "delink", project.dsd_configs() + [project.extract_config, project.arm9_config], implicit=[DSD],
            variables={"config_path": project.arm9_config})
    n.build("delink", "phony", delink_outputs)
    n.newline()

    lcf = Path(project.delinks_json["arm9_lcf_file"]).as_posix()
    objects_txt = Path(project.delinks_json["arm9_objects_file"]).as_posix()
    n.build([lcf, objects_txt], "lcf", project.delinks_files + [project.extract_config, project.arm9_config], implicit=[DSD],
            variables={"config_path": project.arm9_config})
    n.newline()

    source_objects = []
    for source in source_files():
        obj = (project.build / source).with_suffix(".o")
        source_objects.append(obj.as_posix())
        lang = "-lang=c++" if source.suffix == ".cpp" else "-lang=c"
        # The startup table shares paths. Both caption paths share the "system" stem.
        if source.as_posix() in ("src/ov002/startup.c", "src/ov031/story_caption_lookup.c"):
            lang += " -str reuse"
        # Keep the four public tables together so the halfword arrays retain 2-byte alignment.
        # The panel needs its animation slots and sprite state in one BSS section.
        if source.as_posix() in ("src/main/duelist_tables.c", "src/main/card_info_animation.c"):
            lang += " -ipa off"
        n.build(obj.as_posix(), "mwcc", source.as_posix(), implicit=tools_implicit,
                variables={"cc_flags": lang, "basedir": native(obj.parent), "basefile": obj.with_suffix("").as_posix()})
    n.newline()

    duel_tests = ["shift-ov003", "shift-ov005"]
    alias_tests = ["shift-ov047", "shift-ov049", "shift-shared"]
    transition_tests = [
        "shift-ov000", "shift-ov002", "shift-ov006", "shift-ov016",
        "shift-ov028", "shift-ov031", "shift-transition", "shift-handoff",
        "shift-setup", "shift-ov035", "shift-menu",
    ]
    for variant in ("", "mod", "shift", *duel_tests, *alias_tests, *transition_tests):
        write_link(n, project, lcf, objects_txt, variant)
    n.build("shift-duel", "phony", duel_tests)
    n.build("shift-aliases", "phony", alias_tests)
    n.build("shift-transitions", "phony", transition_tests)
    write_pac_build(n, project, files, raw)
    n.build("arm9", "phony", project.arm9_o)
    n.build("sha1", "sha1", project.rom, implicit=[project.sha1_file], variables={"sha1_file": project.sha1_file})
    n.newline()

    n.build("check_modules", "check_modules", project.arm9_o, implicit=[DSD], variables={"config_path": project.arm9_config})
    n.build("check_symbols", "check_symbols", project.arm9_o, implicit=[DSD],
            variables={"config_path": project.arm9_config, "elf_path": project.arm9_o})
    n.build("check", "phony", ["check_modules", "check_symbols"])
    n.newline()

    participant = "src/main/deck_participants.o"
    comparison = (project.build / "comparison" / participant).as_posix()
    n.build("objdiff.json", "objdiff", project.dsd_configs(),
            implicit=[DSD, "tools/objdiff_config.py", (project.build / "delinks" / participant).as_posix()],
            implicit_outputs=[comparison], variables={"config_path": project.arm9_config, "comparison": comparison})
    n.build("objdiff", "phony", "objdiff.json")
    report = (project.build / "report.json").as_posix()
    n.build(report, "objdiff_report", "objdiff.json", implicit=[OBJDIFF] + delink_outputs + source_objects)
    n.build("report", "phony", report)
    n.build("code-progress", "code_progress", report,
            implicit=["tools/code_progress.py", "tools/check_shift.py"] + project.dsd_configs())
    inventory = (project.build / "pac-inventory.csv").as_posix()
    inventory_tools = (
        "pac_inventory pac lz lcfont fw_font rader_map evalplayer opponents battle_effect deck_diagnosis monbattle_index "
        "race_road race_gimmick narc yiva yita yima_pattern yima_material yica yimd yimd_material yimd_texture "
        "nsb bgmap nttx ntbg card_picture card_picture64 bgtiles ncgr nclr "
        "card_prop card_limit card_text card_sort card_kana deck_index game_text name_filter pack_text rpg_text rpg_font talk tutorial_text message_text "
        "geometry jnt0 mat0 materials nodes pat0 srt0 tex0 teximage txblocks vis0 visibility"
    )
    n.build(inventory, "pac_inventory", project.baserom.as_posix(),
            implicit=[f"tools/{name}.py" for name in inventory_tools.split()])
    n.build("pac-inventory", "phony", inventory)
    n.build("check-progress", "check_progress", [report, inventory],
            implicit=["README.md", "tools/code_progress.py", "tools/check_shift.py"] + project.dsd_configs(),
            variables={"inventory": inventory})
    n.newline()

    n.build("dis", "disassemble", project.dsd_configs(), implicit=[DSD],
            variables={"config_path": project.arm9_config, "output_path": (project.build / "asm").as_posix()})
    n.newline()


def write_compile_commands(project: Project) -> None:
    includes = ["include"] + [
        (Path(root) / d).as_posix() for root, dirs, _ in os.walk(libs_path) for d in dirs if d == "include"
    ]
    entries = []
    for source in source_files():
        lang = ["-x", "c++", "-std=c++98"] if source.suffix == ".cpp" else ["-x", "c", "-std=c99"]
        entries.append({
            "directory": str(ROOT),
            "file": source.as_posix(),
            "arguments": ["clang", *lang, "--target=armv5te-none-eabi", "-nostdinc",
                          f"-D{VERSIONS[project.version]['define']}", *[f"-I{i}" for i in includes],
                          "-c", source.as_posix()],
        })
    Path("compile_commands.json").write_text(json.dumps(entries, indent=1))


def main() -> int:
    project = Project(args.version, None)
    check_baserom(project)
    ready = dsd_is_ready()
    if ready:
        project.delinks_json = load_delinks_json(project)
        files = pac.nitrofs_files(project.baserom.read_bytes())
        raw = raw_sources(files)

    with open("build.ninja", "w", encoding="utf-8") as f:
        n = ninja_syntax.Writer(f, width=120)
        n.comment(f"Generated by tools/configure.py {args.version}. Do not edit.")
        n.newline()
        write_rules(n, project)
        write_downloads(n)
        n.build("build.ninja", "configure", implicit=[
            "tools/configure.py", "tools/pac.py", "tools/card_text.py", "tools/card_sort.py", "tools/card_kana.py",
            "tools/card_limit.py", "tools/lcfont.py", "tools/fw_font.py", "tools/rader_map.py", "tools/evalplayer.py",
            "tools/opponents.py", "tools/battle_effect.py", "tools/deck_diagnosis.py", "tools/monbattle_index.py",
            "tools/card_picture.py", "tools/card_picture64.py", "tools/tutorial_text.py", "tools/race_road.py",
            "tools/race_gimmick.py", "tools/rpg_font.py", "tools/deck_index.py", "tools/name_filter.py",
            "tools/message_text.py", "tools/rpg_text.py", "tools/rpg_price.py", "tools/game_text.py", "tools/pack_text.py", "tools/talk.py",
            DSD, *project.dsd_configs()
        ])
        n.newline()
        if ready:
            write_builds(n, project, files, raw)
            n.default(["objdiff", "check", "sha1"])
        else:
            n.default(["download_tools"])

    write_compile_commands(project)
    print(f"Wrote build.ninja for {args.version}" + ("" if ready else " (tools missing: run ninja to download them)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
