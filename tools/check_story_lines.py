"""Build and preview localized story branches with the linked story renderer."""

import argparse
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

import pac
import rpg_text
import rpg_ws
from check_display_cells import expect
from check_story_race import KEY, VALUE, VICTORY, edit_script
from check_story_text import play_caption
from PIL import Image


@dataclass(frozen=True)
class Scene:
    stem: str
    call: int
    speaker: int
    original: int
    block: int
    continuation: tuple
    example: str
    variable: int | None = None
    equals: int | None = None
    minimum_dp: int | None = None

    @property
    def first(self):
        return rpg_text.EXTRA_START[self.stem]


HOME = Scene("hom01", 0x3BE5, 201, 52, 0x56D2, (0x554, 0x182E, (1, 3)),
             """id,j,e,g,f,i,s,k
149,お見事！,Great win!,Toller Sieg!,Belle victoire !,Bella vittoria!,¡Gran victoria!,멋진 승리!
""", variable=KEY, equals=VALUE)
WEST = Scene("crs01", VICTORY, 219, 103, 0x880B, (0x888, 0x1D36, (0,)),
             """id,j,e,g,f,i,s,k
278,速いね！,What a finish!,Was für ein Finish!,Quelle arrivée !,Che finale!,¡Qué final!,멋진 결승이야!
""", variable=8, equals=1)


def new_reply(scene, files, rom, *, edit=None):
    """Check all seven extensions against the original archives and the script edit."""
    with TemporaryDirectory() as tmp:
        table = Path(tmp) / f"{scene.stem}_extra.csv"
        table.write_text(scene.example, encoding="utf-8")
        return localized_reply(scene, files, table, scene.first, rom, edit=edit)


def localized_reply(scene, files, table, message, rom=None, *, edit=None):
    """Route the speaker to one translation row, keeping all earlier IDs and the final sentinel."""
    lines = rpg_text.extra_lines(table, scene.stem)
    if message not in lines:
        raise ValueError(f"{table}: missing message {message}")
    changed = (edit or conditional_reply)(scene, files, message, extra=table)
    for group in (rpg_text.INDEX, rpg_text.TEXT):
        path = f"Data_arc_pac/{group}.pac"
        members = dict(pac.parse_pac(files[path]))
        for lang in rpg_text.LANGUAGES:
            if group == rpg_text.INDEX:
                idx = f"{scene.stem}_idx_{lang}.bin"
                expect("index entries", len(members[idx]), (scene.first + 1) * 4)
                end = int.from_bytes(members[idx][-4:], "little")
                offsets = bytearray()
                for row in lines.values():
                    end += len(row[lang])
                    offsets.extend(end.to_bytes(4, "little"))
                members[idx] += offsets
            else:
                members[f"{scene.stem}_txt_{lang}.bin"] += b"".join(row[lang] for row in lines.values())
        changed[path] = pac.pack_pac(list(members.items()))
    if rom is not None:
        expect(f"only new {scene.stem} lines and script edit in NitroFS", pac.nitrofs_files(rom) == changed, True)
    return changed


def conditional_reply(scene, files, replacement, rom=None, *, extra=None, append=False):
    """Build the combined example and reject unrelated NitroFS changes."""
    header = b"call,speaker,message,variable,equals,replacement\n"
    site = f"{scene.call:#x},{scene.speaker:#x},{scene.original}"
    if scene.minimum_dp is not None:
        if scene.variable is not None or scene.equals is not None:
            raise ValueError("choose a DP or variable condition")
        fields = b"call,speaker,message,minimum_dp,replacement\n"
        row = f"{site},{scene.minimum_dp},{replacement}\n".encode("ascii")
    else:
        fields = header
        row = f"{site},{scene.variable},{scene.equals},{replacement}\n".encode("ascii")
    table = fields[:-1] + b",mode\n" + row[:-1] + b",append\n" if append else fields + row
    changed, source, script = edit_script(files, rom, "message_if.csv", header, table,
                                          script=f"{scene.stem}.lzws", extra=extra)
    expect("extension", (len(source.code), len(script.code)), (scene.block, scene.block + 32))
    expect("unchanged data and metadata", replace(script, code=source.code) == source, True)
    expect("startup slots", rpg_ws.registrations(script.code), rpg_ws.registrations(source.code))
    listing = rpg_ws.instructions(script.code)
    for pc, ins in rpg_ws.instructions(source.code).items():
        expect("original instruction", listing[pc], replace(ins, value=scene.block) if pc == scene.call else ins)
    return changed


def row_advances(lang, text):
    """Measure occupied rows of a plain caption, including trailing spaces and wide glyphs."""
    widths = []
    previous = 0
    for _, column, _, _, glyph in rpg_text.caption_steps(lang, text):
        if glyph:
            if previous == 0:
                widths.append(0)
            widths[-1] = 6 * (previous + len(glyph))
        previous = column
    return widths


def caption_image(tiles):
    """Unpack the seven bottom rows of sub BG tiles with a high-contrast preview palette."""
    pixels = bytearray()
    for y in range(56):
        for tile in range(32):
            start = (y // 8 * 32 + tile) * 32 + y % 8 * 4
            for pair in tiles[start:start + 4]:
                pixels.extend((pair & 15, pair >> 4))
    page = Image.frombytes("P", (256, 56), bytes(pixels))
    palette = [(21, 54, 83)] + [(245, 249, 255)] * 15
    palette[8] = (2, 12, 24)
    page.putpalette(bytes(channel for color in palette for channel in color))
    return page


def render(branch, scene, lang, text, pages, message):
    """Compare every draw and the first command after the original call returns."""
    widths = row_advances(lang, text)
    tiles = pages[lang] = []
    interval = 3 if message >= scene.first else None
    count = play_caption(branch, lang, text, profile_bit=0, capture=tiles.append, interval=interval,
                         continuation=(scene.call + 3, *scene.continuation))
    expect("rendered pages", count, (len(widths) + 2) // 3)
    expect("captured pages", len(tiles), count)
    print(f"{message} {lang}: {count} page(s), row advances in pixels {widths}")


def preview(scene, replay, description, *, control=None):
    """Run a local table or a packed example, or the original home control."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("link", type=Path)
    edits = parser.add_mutually_exclusive_group()
    edits.add_argument("--new-rom", type=Path, help="check the new localized line from ninja pac")
    if control:
        edits.add_argument("--choice-rom", type=Path, help="check the optional hint at home")
        edits.add_argument("--followup-rom", type=Path, help="check the conditional second line at home")
        edits.add_argument("--reply-rom", type=Path, help="check the combined crs01 and hom01 edits from ninja pac")
    if scene.minimum_dp is not None:
        parser.add_argument("--append", action="store_true", help="keep the original line before the DP reply")
    parser.add_argument("--table", type=Path, help=f"preview a {scene.stem}_extra.csv row without rebuilding the ROM")
    parser.add_argument("--message", type=int, help=f"row to select with --table (default {scene.first})")
    parser.add_argument("--preview", type=Path, help="write the rendered pages to a new directory")
    args = parser.parse_args()
    if args.message is not None and not args.table:
        parser.error("--message requires --table")
    if args.table and getattr(args, "reply_rom", None):
        parser.error("--table cannot be combined with --reply-rom")
    if not (args.table or args.new_rom) and (args.preview or control is None):
        parser.error("select --table or --new-rom for a new line")
    if args.preview and args.preview.exists():
        parser.error(f"choose a new preview directory, {args.preview} already exists")
    files = pac.nitrofs_files((args.link / "yugioh2011_eur.nds").read_bytes())
    if not (args.table or args.new_rom) or (control and (args.choice_rom or args.followup_rom)):
        return control(args, files)
    message = scene.first if args.message is None else args.message
    rom = args.new_rom.read_bytes() if args.new_rom else None
    options = {"append": True} if getattr(args, "append", False) else {}
    edit = partial(conditional_reply, **options)
    try:
        if args.table:
            changed = localized_reply(scene, files, args.table, message, rom, edit=edit)
        else:
            changed = new_reply(scene, files, rom, edit=edit)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    story = replay(args.link, changed, message=message, **options)
    story.story_requests(scene.stem, False)
    save_preview(scene, story, message, args.preview)
    print(f"{args.link} OK: {scene.stem} messages {scene.original} and {message}, seven languages, original return")


def save_preview(scene, story, message, output):
    expect("preview languages", set(story.pages), set(rpg_text.LANGUAGES))
    if output:
        output.mkdir(parents=True)
        for lang, pages in story.pages.items():
            for index, tiles in enumerate(pages, 1):
                caption_image(tiles).save(output / f"{scene.stem}_{message}_{lang}_{index}.png")
