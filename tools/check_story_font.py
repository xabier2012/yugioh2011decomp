"""Preview a Latin LCFont edit in Klaus's original English dialogue and check it in game."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import lcfont
import lz
import pac
from check_display_cells import expect
from check_story_home import Home
from check_story_lines import caption_image
from check_story_text import LATIN


def edit_font(files, sheet=None, export=None):
    """Rebuild only the Latin height-12 sheet, using the W example by default."""
    members = pac.parse_pac(files[lcfont.ARCHIVE])
    with TemporaryDirectory() as temp:
        template = Path(temp) / LATIN
        template.write_bytes(dict(members)[LATIN])
        font, raw, _ = lcfont.decode(template)
        expected = None
        if sheet is None:
            # Extend both lower tips of W by one pixel on row ten.
            offset = ord("W") * font.height + 10
            expect("original W", raw[offset - 1:offset + 1], b"\x28\x00")
            expected = raw[:offset] + b"\x28" + raw[offset + 1:]
            sheet = Path(temp) / (LATIN + ".png")
            lcfont.sheet(font, expected).save(sheet)
        output = Path(temp) / "edited" / LATIN
        lcfont.rebuild(template, sheet, output)
        changed = output.read_bytes()
        if expected is not None:
            expect("only W row ten", lz.decompress(changed) == expected, True)
        if export:
            export.mkdir(parents=True, exist_ok=False)
            (export / sheet.name).write_bytes(sheet.read_bytes())
        archive = pac.pack_pac([(name, changed if name == LATIN else data) for name, data in members])
        return {**files, lcfont.ARCHIVE: archive}


def text_page(link, files):
    story = Home(link, files, original_language="e")
    story.story_requests("hom01", False)
    page, = story.pages["e"]
    return caption_image(page)


def changes(before, after):
    return {(i % 256, 136 + i // 256): (a, b)
            for i, (a, b) in enumerate(zip(before.tobytes(), after.tobytes())) if a != b}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument("--export", type=Path, help="write the example PNG in a new directory")
    inputs.add_argument("--sheet", type=Path, help="try a custom Latin height-12 PNG instead")
    parser.add_argument("--preview", type=Path, help="save both caption previews in a new directory")
    parser.add_argument("--rom", type=Path, help="verify the output of ninja pac")
    parser.add_argument("--emulator", type=Path, help="compare both ROMs in Windows melonDS 1.1")
    args = parser.parse_args()
    if args.emulator and not args.rom:
        parser.error("--emulator requires --rom")
    if args.preview and args.export and args.preview.resolve() == args.export.resolve():
        parser.error("choose separate directories for the font and previews")
    for path in (args.preview, args.export):
        if path and path.exists():
            parser.error(f"choose a new directory, {path} already exists")
    base = args.link / "yugioh2011_eur.nds"
    files = pac.nitrofs_files(base.read_bytes())
    edited = edit_font(files, args.sheet, args.export)
    if args.rom:
        actual = pac.nitrofs_files(args.rom.read_bytes())
        expect("only the chosen font edit in NitroFS", actual == edited, True)
        edited = actual
    before = text_page(args.link, files)
    after = text_page(args.link, edited)
    diff = changes(before, after)
    if not diff:
        parser.error("the sheet edit does not change this caption")
    if args.sheet is None:
        expect("only W and its shadow", diff, {
            (10, 147): (0, 15), (12, 147): (0, 15),
            (11, 148): (0, 8), (13, 148): (0, 8),
        })
    if args.preview:
        args.preview.mkdir(parents=True)
        before.save(args.preview / "original.png")
        after.save(args.preview / "edited.png")
    print(f"{args.link} ARM OK: {len(diff)} changed caption pixels, original hom01 line 52")
    if args.emulator:
        from check_melonds_race import check

        for rom, page in ((base, before), (args.rom, after)):
            check(args.emulator, args.link, rom, 1, home_value=0, confirm_caption="button", caption=page)


if __name__ == "__main__":
    main()
