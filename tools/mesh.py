"""Preview edited BYYP display lists as local or assembled Wavefront OBJ."""

import re
import struct
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import geometry
import mat0
import materials
import pat0
import scene
import srt0
import teximage
import vis0
import visibility
from materials import signed_word
from PIL import Image

CODES = (
    geometry.BEGIN,
    geometry.END,
    geometry.NORMAL,
    0x14,
    0x1B,
    *geometry.VERTEX_OPS,
)
MATRIX_WARNING = "Display list matrix commands are ignored. Parts may be displaced."


def faces(mode: int, count: int) -> Iterator[tuple[int, ...]]:
    """Expand a single primitive into zero-based indices in winding order."""
    if mode in (0, 1):
        size = 3 + mode
        if not count or count % size:
            raise ValueError(f"incomplete group of {size} vertices")
        for i in range(0, count, size):
            yield tuple(range(i, i + size))
    elif mode == 2:
        if count < 3:
            raise ValueError("incomplete triangle strip")
        for i in range(count - 2):
            yield (i + 1, i, i + 2) if i % 2 else (i, i + 1, i + 2)
    elif mode == 3:
        if count < 4 or count % 2:
            raise ValueError("incomplete quad strip")
        for i in range(0, count - 2, 2):
            yield i, i + 1, i + 3, i + 2
    else:
        raise ValueError("unsupported primitive mode")


def shape_materials(model: bytes) -> dict[int, int]:
    """Resolve each shape's material in scene command order."""
    result = {}
    material = None
    for cmd in scene.commands(model):
        if cmd[0] in (4, 0x24, 0x44):
            material = cmd[1]
            if material >= model[0x18]:
                raise ValueError("invalid scene material index")
        elif cmd[0] == 5:
            shape = cmd[1]
            if material is None or shape >= model[0x19] or shape in result:
                raise ValueError("invalid or duplicate shape assignment")
            result[shape] = material
    if len(result) != model[0x19]:
        raise ValueError("incomplete shape assignments")
    return result


@dataclass(frozen=True)
class TextureMatrix:
    ss: int
    st: int
    ts: int
    tt: int
    offset_s: int
    offset_t: int

    def apply(self, s: int, t: int) -> tuple[float, float]:
        """Transform signed 1/16-texel coordinates, retaining subpixel precision."""
        return (
            (s * self.ss + t * self.ts + self.offset_s) / 4096,
            (s * self.st + t * self.tt + self.offset_t) / 4096,
        )


def texture_matrix(
    model: bytes,
    record: materials.Material,
    transform: materials.Transform | srt0.Transform | None,
    pattern_size: tuple[int, int] | None = None,
) -> TextureMatrix | None:
    """Combine the mode-zero matrix cases dispatched by ARM9 at 0x0204E074."""
    if isinstance(transform, srt0.Transform):
        # The animation reader selects mode 1 even on a static mode-0 material.
        sx, sy = transform.scale
        sin, cos = transform.rotation
        tx, ty = transform.translation
    else:
        mode = geometry.WORD.unpack_from(model, record.offset + 0x14)[0] >> 30
        if mode == 0:
            return None
        if mode != 1 or transform is None:
            raise ValueError(f"unsupported texture generation for {record.name}")
        pairs = [(4096, 4096), (0, 4096), (0, 0)]
        pos = 0
        for i, (flag, pair) in enumerate(materials.PAIRS):
            if not transform.flags & flag:
                pairs[i] = pair.unpack_from(transform.tail, pos)
                pos += pair.size
        (sx, sy), (sin, cos), (tx, ty) = pairs
    width, height, mag_s, mag_t = struct.unpack_from(
        "<HHii", model, record.offset + 0x20
    )
    if pattern_size is not None:
        # 0x0204D6B0 replaces both dimensions and resets magnification.
        width, height = pattern_size
        mag_s = mag_t = 4096
    if not width or not height:
        raise ValueError("missing texture dimensions")
    # The long multiplies shift before truncation. Aspect correction uses
    # a single-word multiply instead. BYYP texture sizes are powers of two.
    ss = signed_word(sx * cos >> 12)
    tt = signed_word(sy * cos >> 12)
    xs = signed_word(sx * sin >> 12)
    ys = signed_word(sy * sin >> 12)
    st = signed_word(-ys * (height * 4096 // width)) >> 12
    ts = signed_word(xs * (width * 4096 // height)) >> 12
    # Rotation pivots about the center. T scale is anchored at the bottom.
    os = signed_word(width * (8 * (sx - xs - ss) - (sx * tx >> 8)))
    ot = signed_word(height * (8 * (ys - tt - sy + 8192) + (sy * ty >> 8)))
    return TextureMatrix(
        signed_word(ss * mag_s >> 12),
        signed_word(st * mag_s >> 12),
        signed_word(ts * mag_t >> 12),
        signed_word(tt * mag_t >> 12),
        signed_word(os * mag_s >> 12),
        signed_word(ot * mag_t >> 12),
    )


@dataclass(frozen=True)
class Surface:
    name: str
    size: tuple[int, int] | None
    transform: TextureMatrix | None = None


def pattern_images(
    frame: pat0.Frame,
    records: dict[int, materials.Material],
    texture: bytes | None,
    images: dict[bytes, teximage.Indexed | teximage.Direct],
) -> dict[int, teximage.Indexed]:
    indices = {record.name: i for i, record in records.items()}
    if texture is None:
        raise ValueError("pattern animation requires model textures")
    palettes = teximage.palette_ranges(texture)
    selected = {}
    for material, key in frame.keys.items():
        if material not in indices:
            raise ValueError(f"unknown pattern material {material!r}")
        item = images.get(key.texture.encode("ascii"))
        if item is None or item.texture.mode == 7:
            raise ValueError(f"missing or unsupported pattern texture {key.texture!r}")
        name = key.palette.encode("ascii")
        palette = palettes.get(name)
        if palette is None:
            raise ValueError(f"missing pattern palette {key.palette!r}")
        if palette.small != (item.texture.mode == 2):
            raise ValueError(f"incompatible palette addressing for {material!r}")
        selected[indices[material]] = palette.bind(item.texture, name, "pattern")
    return selected


def material_library(
    model: bytes,
    texture: bytes | None,
    *,
    apply_transforms: bool = False,
    pattern_frame: pat0.Frame | None = None,
    material_frame: mat0.Frame | None = None,
    transform_frame: srt0.Frame | None = None,
) -> tuple[dict[int, Surface], str, dict[str, Image.Image]]:
    """Build the material library and render only images used by the model."""
    assignments = shape_materials(model)
    records = materials.records(model)
    names = {record.name for record in records.values()}
    animated = material_frame.values if material_frame is not None else {}
    missing = animated.keys() - names
    if missing:
        raise ValueError(f"unknown animated material {min(missing)!r}")
    overrides = transform_frame.transforms if transform_frame is not None else {}
    missing = overrides.keys() - names
    if missing:
        raise ValueError(f"unknown transform material {min(missing)!r}")
    apply_transforms = apply_transforms or transform_frame is not None
    transforms = materials.transforms(model) if apply_transforms else {}
    users, _ = teximage.material_users(model)
    images = {}
    if texture is not None:
        for kind in teximage.PATTERNS:
            for item in teximage.images(texture, model, kind):
                images[item.texture.name] = item
    selected = (
        pattern_images(pattern_frame, records, texture, images)
        if pattern_frame is not None
        else {}
    )
    lines = []
    files = {}
    surfaces = {}
    for index, record in records.items():
        name = f"material_{index:03d}_" + re.sub(r"[^A-Za-z0-9_.-]", "_", record.name)
        lines.append(f"newmtl {name}")
        values = animated.get(record.name, record)
        for key, word in zip(("Kd", "Ka", "Ks", "Ke"), values.colors):
            lines.append(
                key
                + " "
                + " ".join(f"{((word >> b) & 31) / 31:.8g}" for b in (0, 5, 10))
            )
        lines.append(f"d {values.alpha / 31:.8g}")
        size = struct.unpack_from("<HH", model, record.offset + 0x20)
        if index in users or index in selected:
            pattern = selected.get(index)
            if pattern is not None:
                item = pattern
                size = pattern.texture.size
            else:
                item = images.get(users[index])
            if item is None or texture is None or size != item.texture.size:
                raise ValueError(f"missing texture or wrong dimensions for {name}")
            # Two tracks can select the same texture with different palettes.
            suffix = f"_palette_{pattern.first}" if pattern is not None else ""
            filename = f"texture_{item.texture.slot:03d}{suffix}.png"
            if filename not in files:
                files[filename] = teximage.render_rgba(item, texture)
            lines.append(f"map_Kd {filename}")
            matrix = (
                texture_matrix(
                    model,
                    record,
                    overrides.get(record.name, transforms.get(index)),
                    size if pattern is not None else None,
                )
                if apply_transforms
                else None
            )
            surfaces[index] = Surface(name, size, matrix)
        else:
            if record.name in overrides:
                raise ValueError(f"transform requires a texture for {name}")
            if size != (0, 0):
                raise ValueError(f"dimensions without texture for {name}")
            surfaces[index] = Surface(name, None)
        lines.append("")
    return (
        {shape: surfaces[m] for shape, m in assignments.items()},
        "\n".join(lines),
        files,
    )


def preview_textured(
    model: bytes,
    texture: bytes | None,
    output: Path,
    *,
    apply_transforms: bool = False,
    apply_scene: bool = False,
    visible_only: bool = False,
    visibility_frame: vis0.Frame | None = None,
    pattern_frame: pat0.Frame | None = None,
    material_frame: mat0.Frame | None = None,
    transform_frame: srt0.Frame | None = None,
) -> None:
    surfaces, library, images = material_library(
        model,
        texture,
        apply_transforms=apply_transforms,
        pattern_frame=pattern_frame,
        material_frame=material_frame,
        transform_frame=transform_frame,
    )
    text = wavefront(
        model,
        surfaces,
        apply_scene=apply_scene,
        visible_only=visible_only,
        visibility_frame=visibility_frame,
        pattern_frame=pattern_frame,
        material_frame=material_frame,
        transform_frame=transform_frame,
    )
    output.mkdir(parents=True, exist_ok=False)
    for name, image in images.items():
        with (output / name).open("xb") as stream:
            image.save(stream, format="PNG")
    for filename, content in (("model.mtl", library), ("model.obj", text)):
        with (output / filename).open("x", encoding="ascii", newline="") as out:
            out.write(content)
    if MATRIX_WARNING in text:
        print(f"nsb: {MATRIX_WARNING}", file=sys.stderr)


def wavefront(
    model: bytes,
    surfaces: dict[int, Surface] | None = None,
    *,
    apply_scene: bool = False,
    visible_only: bool = False,
    visibility_frame: vis0.Frame | None = None,
    pattern_frame: pat0.Frame | None = None,
    material_frame: mat0.Frame | None = None,
    transform_frame: srt0.Frame | None = None,
) -> str:
    """Keep dictionary order and emit one OBJ object per selected shape."""
    if len(model) < 44 or geometry.WORD.unpack_from(model, 4)[0] < 44:
        raise ValueError("missing model face counts")
    placement = scene.placements(model) if apply_scene else None
    hidden = set()
    if visibility_frame is not None and len(visibility_frame.values) != model[0x17]:
        raise ValueError("visibility animation and model node counts differ")
    if visible_only or visibility_frame is not None:
        for group in visibility.groups(model).values():
            visible = (
                group.visible
                if visibility_frame is None
                else visibility_frame.values[group.node]
            )
            if not visible:
                hidden.update(group.shapes)
    current = None
    if any((visibility_frame, pattern_frame, material_frame, transform_frame)):
        lines = [
            "# Static scene matrices." if apply_scene else "# Local coordinates only."
        ]
    elif placement is None:
        lines = ["# Local coordinates only. No scene transforms or animation."]
    else:
        lines = ["# Static scene. No animation."]
    if placement is not None and placement.billboards:
        lines.append("# Billboards use a fixed axis-aligned camera.")
    if pattern_frame is not None:
        lines.append(f"# Texture pattern frame {pattern_frame.index}.")
    if material_frame is not None:
        lines.append(f"# Material frame {material_frame.index}.")
    if visibility_frame is not None:
        lines.append(
            f"# Visibility frame {visibility_frame.index}. Hidden shapes omitted: {len(hidden)}."
        )
    elif visible_only:
        lines.append(
            f"# Static visibility applied. Hidden shapes omitted: {len(hidden)}."
        )
    codes = CODES
    if surfaces is not None:
        if transform_frame is not None:
            lines.append(
                f"# Texture transform frame {transform_frame.index} applied to UVs."
            )
        elif any(s.transform is not None for s in surfaces.values()):
            lines.append("# Static texture matrices applied to UVs.")
        else:
            lines.append("# UVs before texture matrix transforms.")
        lines.append("mtllib model.mtl")
        codes += (geometry.TEXCOORD,)
    size = None
    transform = None
    coords = current_uv = 0
    shape = None
    vertices = normals = triangles = quads = 0
    matrix = False
    current_normal = 0
    position = [0, 0, 0]
    corners = []
    primitive_size = 0
    mode = 0
    for op, index, name, _, at in geometry.parameters(model, codes):
        if index != shape:
            shape = index
            if placement is not None:
                current = placement.starts[index]
            current_normal = 0
            if index not in hidden:
                safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
                lines.append(f"o shape_{index:03d}_{safe_name}")
            if surfaces is not None and index not in hidden:
                surface = surfaces[index]
                size = surface.size
                transform = surface.transform
                current_uv = 0
                lines.append(f"usemtl {surface.name}")
        if op == geometry.BEGIN:
            mode = geometry.WORD.unpack_from(model, at)[0]
            corners = []
            primitive_size = 0
        elif op == geometry.END:
            # Validate the original face counts even when omitting whole shapes.
            for face in faces(mode, primitive_size):
                if len(face) == 3:
                    triangles += 1
                else:
                    quads += 1
                if index in hidden:
                    continue
                points = [corners[i] for i in face]
                # OBJ requires consistent attribute references within each face.
                has_normals = all(n for _, _, n in points)
                refs = []
                for v, uv, n in points:
                    ref = str(v)
                    if uv or has_normals:
                        ref += "/" + (str(uv) if uv else "")
                    if has_normals:
                        ref += f"/{n}"
                    refs.append(ref)
                lines.append("f " + " ".join(refs))
        elif index in hidden:
            if op in geometry.VERTEX_OPS:
                primitive_size += 1
        elif op == geometry.TEXCOORD:
            if size is None:
                raise ValueError(
                    f"texture coordinates without texture at shape {index}"
                )
            s, t = geometry.UV.unpack_from(model, at)
            if transform is not None:
                s, t = transform.apply(s, t)
            lines.append(f"vt {s / (16 * size[0]):.16g} {1 - t / (16 * size[1]):.16g}")
            coords += 1
            current_uv = coords
        elif op == geometry.NORMAL:
            vector = geometry.packed_components(model, at)
            if current is not None:
                vector = scene.multiply(vector, current.directions)
            if any(vector):
                lines.append("vn " + " ".join(f"{v / 512:.13g}" for v in vector))
                normals += 1
                current_normal = normals
            else:
                current_normal = 0
        elif op in geometry.VERTEX_OPS:
            primitive_size += 1
            # Partial coordinates and deltas carry across BEGIN/END within a shape.
            for axis, value in enumerate(geometry.vertex_components(model, at, op)):
                if value is not None:
                    position[axis] = position[axis] + value if op == 0x28 else value
            if any(not -32768 <= v <= 32767 for v in position):
                raise ValueError(
                    f"vertex position overflow at shape {index}, offset {at}"
                )
            point = current.point(position) if current is not None else position
            lines.append("v " + " ".join(f"{v / 4096:.13g}" for v in point))
            vertices += 1
            if size is not None and not current_uv:
                raise ValueError(f"missing texture coordinates at shape {index}")
            corners.append((vertices, current_uv, current_normal))
        elif op in (0x14, 0x1B):
            if placement is None:
                matrix = True
            else:
                current = placement.changes[at]
    if (triangles + quads, triangles, quads) != struct.unpack_from("<3H", model, 0x26):
        raise ValueError("model face counts disagree with display lists")
    if matrix:
        lines.insert(1, "# " + MATRIX_WARNING)
    return "\n".join(lines) + "\n"


def preview_obj(folder: Path, output: Path) -> None:
    """Validate the geometry tables before creating a new preview file."""
    if output.suffix.lower() != ".obj":
        raise ValueError("expected an .obj output file")
    model = geometry.apply((folder / "MDL0.bin").read_bytes(), folder)
    text = wavefront(model)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="ascii", newline="") as stream:
        stream.write(text)
    if MATRIX_WARNING in text:
        print(f"nsb: {MATRIX_WARNING}", file=sys.stderr)
