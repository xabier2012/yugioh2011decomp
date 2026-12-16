#!/usr/bin/env python3
"""Extract and rebuild the flat NARC archives in BYYP effect and monmodel PACs.

    python tools/narc.py export extract/eur_pac/Data_arc_pac extract/eur_pac/narcs --visibility --textures --patterns --materials --transforms --static-transforms --node-visibility --model-materials --model-palettes
    python tools/narc.py export model.narc.lz members
    python tools/narc.py build model.narc.lz members build/model.narc.lz

See docs/formats/narc.md. The compressed template supplies names and order.
"""

import argparse
import re
import struct
import sys
from pathlib import Path

import yica
import yima_material
import yima_pattern
import yimd
import yimd_material
import yimd_texture
import yita
import yiva
from lz import compress, decompress

HEADER = struct.Struct("<4sHHIHH")
BLOCK = struct.Struct("<4sI")
COUNT = struct.Struct("<I")
ENTRY = struct.Struct("<II")
ROOT = struct.pack("<IHH", 8, 0, 1)
ANIMATIONS = (yiva, yita, yima_pattern, yima_material, yica)
CODECS = (*ANIMATIONS, yimd)
COMPANIONS = (yimd_material, yimd_texture)
EDITABLE_SUFFIXES = tuple(codec.SUFFIX for codec in CODECS)

# The suffix and both leading words distinguish the six BYYP resource types.
RESOURCE_TYPES = {
    yimd.SUFFIX: (b"YIMD", 0x610B0000),
    yica.SUFFIX: (b"YICA", 0x9F660000),
    yima_material.SUFFIX: (b"YIMA", 0x9F670000),
    yima_pattern.SUFFIX: (b"YIMA", 0x9F680000),
    yita.SUFFIX: (b"YITA", 0x9F670000),
    yiva.SUFFIX: (b"YIVA", 0x60CC0000),
}


def check_resource(name: str, data: bytes) -> None:
    """Audit the original model and animation headers during PAC inventory."""
    suffix = next((key for key in RESOURCE_TYPES if name.endswith(key)), None)
    if not suffix:
        raise ValueError(f"{name}: unknown BYYP resource")
    if suffix == yimd.SUFFIX:
        source = yimd.to_csv(data, static_transforms=True, node_visibility=True)
        if yimd.from_csv(source, data) != data:
            raise ValueError(f"{name}: model node CSV round trip differs")
        for codec in COMPANIONS:
            if codec.from_csv(codec.to_csv(data), data) != data:
                raise ValueError(f"{name}: {codec.SUFFIX} round trip differs")
        return
    words = (len(data), 0x10010)
    if not data.startswith(
        struct.pack("<4sIII4sI", *RESOURCE_TYPES[suffix], *words, b"2211", 0)
    ):
        raise ValueError(f"{name}: unexpected BYYP resource header")
    for codec in ANIMATIONS:
        if suffix == codec.SUFFIX and codec.from_csv(codec.to_csv(data)) != data:
            raise ValueError(f"{name}: animation CSV round trip differs")


def check_name(name: str, seen: set[str]) -> None:
    # Restrict extraction to the flat ASCII names used by these archives.
    if (
        len(name) > 127
        or not re.fullmatch(r"[a-zA-Z0-9_]+\.bin", name)
        or re.fullmatch(
            r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])\.bin", name, re.IGNORECASE
        )
    ):
        raise ValueError(f"invalid NARC filename {name!r}")
    key = name.lower()
    if key in seen:
        raise ValueError(f"duplicate NARC filename {name!r}")
    seen.add(key)


def parse(data: bytes) -> list[tuple[str, bytes]]:
    if len(data) < HEADER.size:
        raise ValueError("truncated NARC header")
    magic, bom, version, size, pos, count = HEADER.unpack_from(data)
    if (magic, bom, version) != (b"NARC", 0xFFFE, 0x100):
        raise ValueError("unsupported NARC header")
    if size != len(data) or pos != HEADER.size or count != 3:
        raise ValueError("invalid NARC size or block layout")
    blocks = []
    for expected in (b"BTAF", b"BTNF", b"GMIF"):
        if pos + BLOCK.size > size:
            raise ValueError("truncated NARC block")
        tag, length = BLOCK.unpack_from(data, pos)
        if tag != expected or length < BLOCK.size or length % 4 or pos + length > size:
            raise ValueError(f"invalid {expected!r} block at {pos:#x}")
        blocks.append(data[pos + BLOCK.size : pos + length])
        pos += length
    if pos != size:
        raise ValueError("trailing bytes after GMIF")
    fat, names, payload = blocks
    if len(fat) < COUNT.size:
        raise ValueError("missing BTAF count")
    entries = COUNT.unpack_from(fat)[0]
    if not entries or len(fat) != COUNT.size + entries * ENTRY.size:
        raise ValueError("invalid BTAF count")
    if not names.startswith(ROOT):
        raise ValueError("expected a single BTNF root directory")
    pos = len(ROOT)
    last = 0
    files = []
    seen = set()
    for start, end in ENTRY.iter_unpack(fat[COUNT.size :]):
        if start != last or end <= start or end > len(payload) or end % 4:
            raise ValueError(f"invalid BTAF range for file {len(files)}")
        if pos >= len(names) or not 1 <= names[pos] <= 127:
            raise ValueError("missing name or unsupported BTNF subdirectory")
        length = names[pos]
        pos += 1
        if pos + length > len(names):
            raise ValueError("truncated BTNF filename")
        name = names[pos : pos + length].decode("ascii")
        check_name(name, seen)
        files.append((name, payload[start:end]))
        pos += length
        last = end
    if names[pos:] != b"\0" + b"\xff" * (-(pos + 1) % 4):
        raise ValueError("invalid BTNF terminator or padding")
    if last != len(payload):
        raise ValueError("unreferenced data in GMIF")
    return files


def pack(files: list[tuple[str, bytes]]) -> bytes:
    if not files:
        raise ValueError("empty NARC")
    fat = bytearray(COUNT.pack(len(files)))
    names = bytearray(ROOT)
    payload = bytearray()
    seen = set()
    for name, blob in files:
        check_name(name, seen)
        if not blob or len(blob) % 4:
            raise ValueError(f"{name}: expected a nonempty multiple of four bytes")
        names.append(len(name))
        names.extend(name.encode("ascii"))
        fat.extend(ENTRY.pack(len(payload), len(payload) + len(blob)))
        payload.extend(blob)
    names.append(0)
    names.extend(b"\xff" * (-len(names) % 4))
    body = bytearray()
    for tag, block in ((b"BTAF", fat), (b"BTNF", names), (b"GMIF", payload)):
        body.extend(BLOCK.pack(tag, BLOCK.size + len(block)))
        body.extend(block)
    return (
        HEADER.pack(b"NARC", 0xFFFE, 0x100, HEADER.size + len(body), HEADER.size, 3)
        + body
    )


def export(source: Path, output: Path, *, visibility: bool = False, textures: bool = False,
           patterns: bool = False, materials: bool = False, transforms: bool = False,
           hierarchy: bool = False, static_transforms: bool = False, node_visibility: bool = False,
           model_materials: bool = False, model_palettes: bool = False) -> None:
    tree = source.is_dir()
    companions = {yimd_material: model_materials, yimd_texture: model_palettes}
    model_csv = hierarchy or static_transforms or node_visibility or any(companions.values())
    files = {}
    for path in source.rglob("*.narc.lz") if tree else [source]:
        if tree and not path.is_file():
            continue
        folder = output / path.relative_to(source) if tree else output
        try:
            entries = parse(decompress(path.read_bytes()))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        for name, blob in entries:
            dest = folder / name
            for codec, enabled in ((yiva, visibility), (yita, textures), (yima_pattern, patterns),
                                   (yima_material, materials), (yica, transforms),
                                   (yimd, model_csv)):
                if not name.endswith(codec.SUFFIX):
                    continue
                if dest.with_suffix(".csv").exists() or dest.exists():
                    raise ValueError(f"refusing to overwrite source for {dest}")
                if codec is yimd:
                    for editor, requested in companions.items():
                        companion = dest.with_suffix(editor.SUFFIX)
                        if companion.exists():
                            raise ValueError(f"refusing to overwrite source for {companion}")
                        if requested:
                            files[companion] = editor.to_csv(blob)
                if enabled:
                    dest = dest.with_suffix(".csv")
                    if codec is yimd:
                        blob = yimd.to_csv(blob, static_transforms=static_transforms, node_visibility=node_visibility)
                    else:
                        blob = codec.to_csv(blob)
            if dest.exists():
                raise ValueError(f"refusing to overwrite {dest}")
            files[dest] = blob
    if not files:
        raise ValueError(f"no NARC archives in {source}")
    for dest, blob in files.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(blob)


def build(template: Path, directory: Path, output: Path) -> None:
    original = template.read_bytes()
    members = dict(parse(decompress(original)))
    paths = {path.name: path for path in directory.glob("*.bin") if path.is_file()}
    for codec in CODECS:
        for path in directory.glob("*" + codec.CSV_SUFFIX):
            name = path.with_suffix(".bin").name
            if name in paths:
                raise ValueError(f"{directory}: conflicting sources for {name}")
            paths[name] = path
    if paths.keys() != members.keys():
        diff = sorted(paths.keys() ^ members.keys())
        raise ValueError(
            f"{directory}: unexpected or missing members: {', '.join(diff)}"
        )
    companions = {}
    for editor in COMPANIONS:
        for path in directory.glob("*_mdl" + editor.SUFFIX):
            name = path.name.removesuffix(editor.SUFFIX) + ".bin"
            if name not in paths or paths[name].suffix != ".csv":
                raise ValueError(f"{path}: missing model node CSV")
            companions[name, editor] = path
    if output.exists() and any(
        output.samefile(path) for path in [template, *paths.values(), *companions.values()]
    ):
        raise ValueError("output would overwrite an input")
    files = []
    for name, template_blob in members.items():
        path = paths[name]
        blob = path.read_bytes()
        if path.suffix.lower() == ".csv":
            if name.endswith(yimd.SUFFIX):
                blob = yimd.from_csv(blob, template_blob)
                for editor in COMPANIONS:
                    companion = companions.get((name, editor))
                    if companion is not None:
                        try:
                            blob = editor.from_csv(companion.read_bytes(), blob)
                        except ValueError as error:
                            raise ValueError(f"{companion}: {error}") from error
            elif name.endswith(yica.SUFFIX):
                blob = yica.from_csv(blob, template_blob)
            elif name.endswith(yima_material.SUFFIX):
                blob = yima_material.from_csv(blob, template_blob)
            elif name.endswith(yima_pattern.SUFFIX):
                blob = yima_pattern.from_csv(blob, template_blob)
            elif name.endswith(yita.SUFFIX):
                blob = yita.from_csv(blob)
                if len(yita.decode(blob)) != len(yita.decode(template_blob)):
                    raise ValueError(f"{name}: texture track count changed")
            else:
                blob = yiva.from_csv(blob)
        files.append((name, blob))
    check_node_counts(files)
    raw = pack(files)
    data = compress(raw, original[0])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def check_node_counts(files: list[tuple[str, bytes]]) -> None:
    """Keep model and animation indices compatible even with mixed CSV/binary inputs."""
    members = dict(files)
    for name, model in files:
        if name.endswith(yimd.SUFFIX):
            animation = members.get(name.removesuffix(yimd.SUFFIX) + yica.SUFFIX)
            if animation is not None:
                count, _ = yimd.table(model)
                if len(animation) < yica.HEADER.size or yica.HEADER.unpack_from(animation)[-2] != count:
                    raise ValueError(f"{name}: animation node count differs from model")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser(
        "export", help="extract one compressed NARC or a directory tree"
    )
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    dump.add_argument(
        "--visibility",
        action="store_true",
        help="export YIVA tracks as CSV instead of binary",
    )
    dump.add_argument(
        "--textures", action="store_true", help="export YITA texture animation keys as CSV"
    )
    dump.add_argument(
        "--patterns", action="store_true", help="export YIMA texture pattern keys as CSV"
    )
    dump.add_argument(
        "--materials", action="store_true", help="export YIMA material colors and alpha as CSV"
    )
    dump.add_argument(
        "--transforms", action="store_true", help="export YICA model transforms as CSV"
    )
    dump.add_argument(
        "--hierarchy", action="store_true", help="export YIMD model node links as CSV"
    )
    dump.add_argument(
        "--static-transforms", action="store_true", help="export YIMD node links and static transforms as CSV"
    )
    dump.add_argument(
        "--node-visibility", action="store_true", help="include YIMD node links and initial visibility in CSV"
    )
    dump.add_argument(
        "--model-materials", action="store_true", help="export YIMD node links and separate static material CSVs"
    )
    dump.add_argument(
        "--model-palettes", action="store_true", help="export YIMD node links and separate palette color CSVs"
    )
    rebuild = commands.add_parser("build", help="rebuild one compressed NARC")
    rebuild.add_argument("template", type=Path)
    rebuild.add_argument("directory", type=Path)
    rebuild.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output, visibility=args.visibility, textures=args.textures,
               patterns=args.patterns, materials=args.materials, transforms=args.transforms,
               hierarchy=args.hierarchy, static_transforms=args.static_transforms, node_visibility=args.node_visibility,
               model_materials=args.model_materials, model_palettes=args.model_palettes)
    else:
        build(args.template, args.directory, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"narc: {error}")
