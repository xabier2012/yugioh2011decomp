#!/usr/bin/env python3
"""Split and rebuild the single-entry Nitro 3D containers in BYYP PACs.

Usage:
    python tools/nsb.py export extract/eur_pac/Data_arc_pac extract/eur_pac/nsb
    python tools/nsb.py materials extract/eur_pac/nsb
    python tools/nsb.py transforms extract/eur_pac/nsb
    python tools/nsb.py translations extract/eur_pac/nsb
    python tools/nsb.py rotations extract/eur_pac/nsb
    python tools/nsb.py scales extract/eur_pac/nsb
    python tools/nsb.py visibility extract/eur_pac/nsb
    python tools/nsb.py visibility-frames extract/eur_pac/nsb
    python tools/nsb.py patterns extract/eur_pac/nsb
    python tools/nsb.py material-keys extract/eur_pac/nsb
    python tools/nsb.py transform-keys extract/eur_pac/nsb
    python tools/nsb.py joint-translations extract/eur_pac/nsb
    python tools/nsb.py joint-scales extract/eur_pac/nsb
    python tools/nsb.py joint-rotation-keys extract/eur_pac/nsb
    python tools/nsb.py joint-rotation-matrices extract/eur_pac/nsb
    python tools/nsb.py geometry extract/eur_pac/nsb
    python tools/nsb.py vertices extract/eur_pac/nsb
    python tools/nsb.py normals extract/eur_pac/nsb
    python tools/nsb.py palettes extract/eur_pac/nsb
    python tools/nsb.py textures extract/eur_pac/nsb
    python tools/nsb.py blocks extract/eur_pac/nsb
    python tools/nsb.py direct extract/eur_pac/nsb
    python tools/nsb.py preview-blocks edits/model.lznsbmd 0 build/preview.png
    python tools/nsb.py preview-obj edits/model.lznsbmd build/preview.obj
    python tools/nsb.py preview-textured edits/model.lznsbmd build/preview
    python tools/nsb.py preview-textured edits/model.lznsbmd build/transformed --apply-transforms
    python tools/nsb.py preview-textured edits/model.lznsbmd build/scene --apply-scene
    python tools/nsb.py preview-textured edits/model.lznsbmd build/visible --apply-scene --visible-only
    python tools/nsb.py build model.lznsbmd edits/model.lznsbmd build/model.lznsbmd
"""

import argparse
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

import geometry
import jnt0
import mat0
import materials
import nodes
import pat0
import srt0
import tex0
import teximage
import vis0
import visibility
from lz import LZ11, compress, decompress

HEADER = struct.Struct("<4sHHIHH")
BLOCK = struct.Struct("<4sI")
WORD = struct.Struct("<I")
DICTIONARY = struct.Struct("<BBHHH8BHHI16s")
ENTRY = BLOCK.size + DICTIONARY.size

# File signature, primary block and animation record prefix by member suffix.
FORMATS = {
    ".lznsbmd": (b"BMD0", b"MDL0", None),
    ".lznsbca": (b"BCA0", b"JNT0", b"J\0AC"),
    ".lznsbta": (b"BTA0", b"SRT0", b"M\0AT"),
    ".lznsbma": (b"BMA0", b"MAT0", b"M\0AM"),
    ".lznsbtp": (b"BTP0", b"PAT0", b"M\0PT"),
    ".lznsbva": (b"BVA0", b"VIS0", b"V\0AV"),
}


def dictionary(name: str) -> bytes:
    if not 1 <= len(name) <= 16 or not name.isascii() or not name.isprintable():
        raise ValueError(
            "expected 1 to 16 printable ASCII characters for the resource name"
        )
    key = name.encode("ascii")
    # In a one-key dictionary the child tests the highest set bit of that key.
    bit = int.from_bytes(key, "little").bit_length() - 1
    return DICTIONARY.pack(
        0, 1, DICTIONARY.size, 8, 16, 127, 1, 0, 0, bit, 0, 1, 0, 4, 8, ENTRY, key
    )


@dataclass(frozen=True)
class Resource:
    suffix: str
    name: str
    payload: bytes
    texture: bytes | None = None

    @property
    def filename(self) -> str:
        return FORMATS[self.suffix][1].decode("ascii") + ".bin"

    def encode(self) -> bytes:
        magic, tag, prefix = FORMATS[self.suffix]
        size = len(self.payload)
        if size < 4 or size % 4:
            raise ValueError("expected a nonempty word-aligned payload")
        if prefix is None:
            if size < 20:
                raise ValueError("truncated model")
            total, a, b, c, end = struct.unpack_from("<5I", self.payload)
            if (
                total != size
                or end != size
                or not 20 <= a <= b <= c <= end
                or (a | b | c) % 4
            ):
                raise ValueError("invalid model size or section offsets")
        elif not self.payload.startswith(prefix):
            raise ValueError(f"invalid {self.filename} animation prefix")

        primary = BLOCK.pack(tag, ENTRY + size) + dictionary(self.name) + self.payload
        blocks = [primary]
        if self.texture is not None:
            tex = self.texture
            if (
                prefix is not None
                or len(tex) <= BLOCK.size
                or len(tex) % 4
                or BLOCK.unpack_from(tex) != (b"TEX0", len(tex))
            ):
                raise ValueError("invalid or unexpected TEX0 block")
            blocks.append(tex)
        pos = HEADER.size + len(blocks) * WORD.size
        offsets = bytearray()
        for block in blocks:
            offsets.extend(WORD.pack(pos))
            pos += len(block)
        version = 2 if magic == b"BMD0" else 1
        return (
            HEADER.pack(magic, 0xFEFF, version, pos, HEADER.size, len(blocks))
            + offsets
            + b"".join(blocks)
        )


def parse(blob: bytes) -> Resource:
    if not blob or blob[0] != LZ11:
        raise ValueError("expected an LZ11 3D resource")
    data = decompress(blob)
    if len(data) < HEADER.size:
        raise ValueError("truncated 3D header")
    magic, _, _, size, _, count = HEADER.unpack_from(data)
    suffix = next((s for s, fmt in FORMATS.items() if fmt[0] == magic), None)
    if suffix is None or size != len(data) or count not in (1, 2):
        raise ValueError("unsupported 3D header")
    start = HEADER.size + count * WORD.size
    if size < start + ENTRY:
        raise ValueError("truncated resource dictionary")
    end = WORD.unpack_from(data, HEADER.size + WORD.size)[0] if count == 2 else size
    if not start + ENTRY < end <= size:
        raise ValueError("invalid primary block boundary")
    name = data[start + ENTRY - 16 : start + ENTRY].rstrip(b"\0").decode("ascii")
    item = Resource(
        suffix, name, data[start + ENTRY : end], data[end:] if count == 2 else None
    )
    # Check every fixed field, including dictionary nodes and the block table.
    if item.encode() != data:
        raise ValueError("noncanonical 3D header, block table or dictionary")
    return item


def export(source: Path, output: Path) -> None:
    tree = source.is_dir()
    files = {}
    for path in sorted(source.rglob("*.lznsb??")) if tree else [source]:
        if not path.is_file():
            continue
        folder = output / path.relative_to(source) if tree else output
        try:
            item = parse(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        if path.suffix != item.suffix:
            raise ValueError(f"{path}: expected suffix {item.suffix}")
        files[folder / "name.txt"] = (item.name + "\n").encode("ascii")
        files[folder / item.filename] = item.payload
        if item.texture is not None:
            files[folder / "TEX0.bin"] = item.texture
    if not files:
        raise ValueError(f"no Nitro 3D resources in {source}")
    for path in files:
        if path.exists():
            raise ValueError(f"refusing to overwrite {path}")
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)


def edited_blocks(
    folder: Path, filename: str, has_texture: bool
) -> tuple[bytes, bytes | None]:
    """Apply the same split files for the ROM build and the textured preview."""
    expected = {filename}
    if has_texture:
        expected.add("TEX0.bin")
    actual = {p.name for p in folder.glob("*.bin") if p.is_file()}
    if expected != actual:
        raise ValueError(
            f"{folder}: missing or unexpected blocks: {sorted(expected ^ actual)}"
        )
    payload = (folder / filename).read_bytes()
    for kind in ("materials", "transforms"):
        table = folder / f"{kind}.csv"
        if table.exists():
            if filename != "MDL0.bin":
                raise ValueError(f"{table}: {kind} require a model")
            payload = materials.apply(payload, table, transform=kind == "transforms")
    for kind in nodes.FIELDS:
        table = folder / f"{kind}.csv"
        if table.exists():
            if filename != "MDL0.bin":
                raise ValueError(f"{table}: {kind} require a model")
            payload = nodes.apply(payload, table, kind)
    table = folder / "visibility.csv"
    if table.exists():
        if filename != "MDL0.bin":
            raise ValueError(f"{table}: visibility requires a model")
        payload = visibility.apply(payload, table)
    table = folder / vis0.TABLE
    if table.exists():
        if filename != "VIS0.bin":
            raise ValueError(f"{table}: visibility frames require a VIS0 animation")
        payload = vis0.apply(payload, table)
    table = folder / pat0.TABLE
    if table.exists():
        if filename != "PAT0.bin":
            raise ValueError(f"{table}: texture patterns require a PAT0 animation")
        payload = pat0.apply(payload, table)
    table = folder / mat0.TABLE
    if table.exists():
        if filename != "MAT0.bin":
            raise ValueError(f"{table}: material keys require a MAT0 animation")
        payload = mat0.apply(payload, table)
    table = folder / srt0.TABLE
    if table.exists():
        if filename != "SRT0.bin":
            raise ValueError(f"{table}: transform keys require an SRT0 animation")
        payload = srt0.apply(payload, table)
    joint_tables = {}
    for kind, name in jnt0.TABLES.items():
        table = folder / name
        if table.exists():
            if filename != "JNT0.bin":
                label = "matrices" if kind == "matrix" else f"{kind}s"
                raise ValueError(f"{table}: joint {label} require a JNT0 animation")
            joint_tables[kind] = table
    if joint_tables:
        payload = jnt0.apply_tables(payload, joint_tables)
    if filename == "MDL0.bin":
        payload = geometry.apply(payload, folder)
    elif any((folder / name).exists() for name in geometry.TABLES.values()):
        raise ValueError(f"{folder}: geometry tables require a model")
    texture = (folder / "TEX0.bin").read_bytes() if has_texture else None
    palette = folder / "palette.csv"
    if palette.exists():
        if texture is None:
            raise ValueError(f"{palette}: palette requires a TEX0 block")
        texture = tex0.apply_palette(texture, palette)
    for kind in teximage.PATTERNS:
        if (folder / f"{kind}.csv").exists() or teximage.files_in(folder, kind):
            if texture is None:
                raise ValueError(f"{folder}: {kind} files require a TEX0 block")
            texture = teximage.apply(texture, payload, folder, kind=kind)
    return payload, texture


def rebuild(template: bytes, folder: Path) -> bytes:
    original = parse(template)
    payload, texture = edited_blocks(
        folder, original.filename, original.texture is not None
    )
    name = (folder / "name.txt").read_text(encoding="utf-8-sig").removesuffix("\n")
    item = Resource(original.suffix, name, payload, texture)
    try:
        return compress(item.encode(), LZ11)
    except ValueError as error:
        raise ValueError(f"{folder}: {error}") from error


def build(template: Path, folder: Path, output: Path) -> None:
    if output.exists() and any(
        output.samefile(p) for p in (template, *folder.iterdir())
    ):
        raise ValueError("output would overwrite an input")
    data = rebuild(template.read_bytes(), folder)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    dump = commands.add_parser("export", help="split one resource or a directory tree")
    dump.add_argument("source", type=Path)
    dump.add_argument("output", type=Path)
    colors = commands.add_parser(
        "materials", help="export material colors and polygon alpha from split models"
    )
    colors.add_argument("folder", type=Path)
    transforms = commands.add_parser(
        "transforms", help="export stored texture transforms from split models"
    )
    transforms.add_argument("folder", type=Path)
    for kind in nodes.FIELDS:
        command = commands.add_parser(
            kind, help=f"export stored node {kind} from split models"
        )
        command.add_argument("folder", type=Path)
    visible = commands.add_parser(
        "visibility", help="export static scene visibility from split models"
    )
    visible.add_argument("folder", type=Path)
    frames = commands.add_parser(
        "visibility-frames",
        help="export per-node visibility from split VIS0 animations",
    )
    frames.add_argument("folder", type=Path)
    patterns = commands.add_parser(
        "patterns", help="export texture and palette keys from split PAT0 animations"
    )
    patterns.add_argument("folder", type=Path)
    keys = commands.add_parser(
        "material-keys",
        help="export color and alpha samples from split MAT0 animations",
    )
    keys.add_argument("folder", type=Path)
    transform_keys = commands.add_parser(
        "transform-keys", help="export texture transforms from split SRT0 animations"
    )
    transform_keys.add_argument("folder", type=Path)
    joints = commands.add_parser(
        "joint-translations", help="export translation keys from split JNT0 animations"
    )
    joints.add_argument("folder", type=Path)
    joint_scales = commands.add_parser(
        "joint-scales", help="export scales and inverses from split JNT0 animations"
    )
    joint_scales.add_argument("folder", type=Path)
    joint_rotations = commands.add_parser(
        "joint-rotation-keys",
        help="export rotation references from split JNT0 animations",
    )
    joint_rotations.add_argument("folder", type=Path)
    joint_matrices = commands.add_parser(
        "joint-rotation-matrices",
        help="export stored matrices and pivots from split JNT0 animations",
    )
    joint_matrices.add_argument("folder", type=Path)
    shapes = commands.add_parser(
        "geometry",
        help="export vertex colors and texture coordinates from split models",
    )
    shapes.add_argument("folder", type=Path)
    vertices = commands.add_parser(
        "vertices", help="export stored vertex coordinates from split models"
    )
    vertices.add_argument("folder", type=Path)
    normals = commands.add_parser(
        "normals", help="export stored normal vectors from split models"
    )
    normals.add_argument("folder", type=Path)
    palettes = commands.add_parser(
        "palettes", help="add palette CSVs to one split model or a directory tree"
    )
    palettes.add_argument("folder", type=Path)
    textures = commands.add_parser(
        "textures", help="export indexed textures from split models to PNG"
    )
    textures.add_argument("folder", type=Path)
    blocks = commands.add_parser(
        "blocks", help="export 4x4 textures as indexed PNGs and descriptor CSVs"
    )
    blocks.add_argument("folder", type=Path)
    direct = commands.add_parser(
        "direct", help="export direct-color textures as RGBA PNGs"
    )
    direct.add_argument("folder", type=Path)
    preview = commands.add_parser(
        "preview-blocks", help="render one edited 4x4 texture in color"
    )
    preview.add_argument("folder", type=Path)
    preview.add_argument("slot", type=int)
    preview.add_argument("output", type=Path)
    obj = commands.add_parser(
        "preview-obj", help="write edited shapes in local coordinates to a new OBJ file"
    )
    obj.add_argument("folder", type=Path)
    obj.add_argument("output", type=Path)
    textured = commands.add_parser(
        "preview-textured", help="write OBJ, MTL and RGBA textures to a new directory"
    )
    textured.add_argument("folder", type=Path)
    textured.add_argument("output", type=Path)
    textured.add_argument(
        "--apply-transforms",
        action="store_true",
        help="apply static material texture matrices to OBJ UVs",
    )
    textured.add_argument(
        "--apply-scene",
        action="store_true",
        help="assemble shapes with static node and display list matrices",
    )
    textured.add_argument(
        "--visible-only",
        action="store_true",
        help="omit shapes hidden by static scene commands",
    )
    textured.add_argument(
        "--visibility-animation",
        type=Path,
        metavar="FOLDER",
        help="use a split VIS0 animation instead of static visibility",
    )
    textured.add_argument(
        "--pattern-animation",
        type=Path,
        metavar="FOLDER",
        help="use texture and palette keys from a split PAT0 animation",
    )
    textured.add_argument(
        "--material-animation",
        type=Path,
        metavar="FOLDER",
        help="use colors and alpha from a split MAT0 animation",
    )
    textured.add_argument(
        "--transform-animation",
        type=Path,
        metavar="FOLDER",
        help="apply a split SRT0 animation to UVs (implies --apply-transforms)",
    )
    textured.add_argument(
        "--frame",
        type=int,
        help="zero-based frame for all selected animations (default 0)",
    )
    writer = commands.add_parser(
        "build", help="rebuild one compressed model or animation"
    )
    writer.add_argument("template", type=Path)
    writer.add_argument("folder", type=Path)
    writer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "export":
        export(args.source, args.output)
    elif args.command in ("materials", "transforms"):
        materials.export(args.folder, transform=args.command == "transforms")
    elif args.command in nodes.FIELDS:
        nodes.export(args.folder, args.command)
    elif args.command == "visibility":
        visibility.export(args.folder)
    elif args.command == "visibility-frames":
        vis0.export(args.folder)
    elif args.command == "patterns":
        pat0.export(args.folder)
    elif args.command == "material-keys":
        mat0.export(args.folder)
    elif args.command == "transform-keys":
        srt0.export(args.folder)
    elif args.command == "joint-translations":
        jnt0.export(args.folder)
    elif args.command == "joint-scales":
        jnt0.export(args.folder, "scale")
    elif args.command == "joint-rotation-keys":
        jnt0.export(args.folder, "rotation")
    elif args.command == "joint-rotation-matrices":
        jnt0.export(args.folder, "matrix")
    elif args.command in geometry.EXPORTS:
        geometry.export(args.folder, kind=args.command)
    elif args.command == "palettes":
        tex0.export_palettes(args.folder)
    elif args.command in teximage.PATTERNS:
        teximage.export(args.folder, kind=args.command)
    elif args.command == "preview-blocks":
        teximage.preview_blocks(args.folder, args.slot, args.output)
    elif args.command == "preview-obj":
        from mesh import preview_obj

        preview_obj(args.folder, args.output)
    elif args.command == "preview-textured":
        from mesh import preview_textured

        index = args.frame if args.frame is not None else 0
        frame = pattern = material = transform = None
        if args.visibility_animation is not None:
            data, _ = edited_blocks(args.visibility_animation, "VIS0.bin", False)
            frame = vis0.frame(data, index)
        if args.pattern_animation is not None:
            data, _ = edited_blocks(args.pattern_animation, "PAT0.bin", False)
            pattern = pat0.frame(data, index)
        if args.material_animation is not None:
            data, _ = edited_blocks(args.material_animation, "MAT0.bin", False)
            material = mat0.frame(data, index)
        if args.transform_animation is not None:
            data, _ = edited_blocks(args.transform_animation, "SRT0.bin", False)
            transform = srt0.frame(data, index)
        if args.frame is not None and not any((frame, pattern, material, transform)):
            parser.error("--frame requires an animation option")
        model, texture = edited_blocks(
            args.folder, "MDL0.bin", (args.folder / "TEX0.bin").is_file()
        )
        preview_textured(
            model,
            texture,
            args.output,
            apply_transforms=args.apply_transforms,
            apply_scene=args.apply_scene,
            visible_only=args.visible_only,
            visibility_frame=frame,
            pattern_frame=pattern,
            material_frame=material,
            transform_frame=transform,
        )
    else:
        build(args.template, args.folder, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f"nsb: {error}")
