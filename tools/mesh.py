"""Preview edited BYYP display lists as local-space Wavefront OBJ."""

import re
import struct
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import geometry
import materials
import teximage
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


# Command sizes include the opcode. Only forms found in the BYYP models.
SBC_SIZES = {
    0x02: 3,
    0x03: 2,
    0x04: 2,
    0x24: 2,
    0x44: 2,
    0x05: 2,
    0x06: 4,
    0x26: 5,
    0x46: 5,
    0x66: 6,
    0x07: 2,
    0x0B: 1,
    0x2B: 1,
}


def shape_materials(model: bytes) -> dict[int, int]:
    """Resolve each shape's material in scene command order."""
    if len(model) < 44:
        raise ValueError("truncated model")
    start, end = struct.unpack_from("<II", model, 4)
    if not 44 <= start < end <= len(model) or (start | end) % 4:
        raise ValueError("invalid scene command range")
    scene = model[start:end]
    result = {}
    material = None
    pos = 0
    while pos < len(scene):
        op = scene[pos]
        if op == 1:
            padding = scene[pos + 1 :]
            if len(padding) > 3 or any(padding):
                raise ValueError("invalid scene padding")
            if len(result) != model[0x19]:
                raise ValueError("incomplete shape assignments")
            return result
        if op not in SBC_SIZES or pos + SBC_SIZES[op] > len(scene):
            raise ValueError(f"unknown or truncated scene command at {pos}")
        if op in (4, 0x24, 0x44):
            material = scene[pos + 1]
            if material >= model[0x18]:
                raise ValueError("invalid scene material index")
        elif op == 5:
            shape = scene[pos + 1]
            if material is None or shape >= model[0x19] or shape in result:
                raise ValueError("invalid or duplicate shape assignment")
            result[shape] = material
        pos += SBC_SIZES[op]
    raise ValueError("missing scene terminator")


@dataclass(frozen=True)
class Surface:
    name: str
    size: tuple[int, int] | None


def material_library(
    model: bytes, texture: bytes | None
) -> tuple[dict[int, Surface], str, dict[str, Image.Image]]:
    """Build the material library and render only images used by the model."""
    assignments = shape_materials(model)
    records = materials.records(model)
    users, _ = teximage.material_users(model)
    images = {}
    if texture is not None:
        for kind in teximage.PATTERNS:
            for item in teximage.images(texture, model, kind):
                images[item.texture.name] = item
    lines = []
    files = {}
    surfaces = {}
    for index, record in records.items():
        name = f"material_{index:03d}_" + re.sub(r"[^A-Za-z0-9_.-]", "_", record.name)
        lines.append(f"newmtl {name}")
        for key, word in zip(("Kd", "Ka", "Ks", "Ke"), record.colors):
            lines.append(
                key
                + " "
                + " ".join(f"{((word >> b) & 31) / 31:.8g}" for b in (0, 5, 10))
            )
        lines.append(f"d {record.alpha / 31:.8g}")
        size = struct.unpack_from("<HH", model, record.offset + 0x20)
        if index in users:
            item = images.get(users[index])
            if item is None or texture is None or size != item.texture.size:
                raise ValueError(f"missing texture or wrong dimensions for {name}")
            filename = f"texture_{item.texture.slot:03d}.png"
            if filename not in files:
                files[filename] = teximage.render_rgba(item, texture)
            lines.append(f"map_Kd {filename}")
            surfaces[index] = Surface(name, size)
        else:
            if size != (0, 0):
                raise ValueError(f"dimensions without texture for {name}")
            surfaces[index] = Surface(name, None)
        lines.append("")
    return (
        {shape: surfaces[m] for shape, m in assignments.items()},
        "\n".join(lines),
        files,
    )


def preview_textured(model: bytes, texture: bytes | None, output: Path) -> None:
    surfaces, library, images = material_library(model, texture)
    text = wavefront(model, surfaces)
    output.mkdir(parents=True, exist_ok=False)
    for name, image in images.items():
        with (output / name).open("xb") as stream:
            image.save(stream, format="PNG")
    for filename, content in (("model.mtl", library), ("model.obj", text)):
        with (output / filename).open("x", encoding="ascii", newline="") as out:
            out.write(content)
    if MATRIX_WARNING in text:
        print(f"nsb: {MATRIX_WARNING}", file=sys.stderr)


def wavefront(model: bytes, surfaces: dict[int, Surface] | None = None) -> str:
    """Keep the original vertex stream, with one OBJ object per shape."""
    if len(model) < 44 or geometry.WORD.unpack_from(model, 4)[0] < 44:
        raise ValueError("missing model face counts")
    lines = ["# Local coordinates only. No scene transforms or animation."]
    codes = CODES
    if surfaces is not None:
        lines.extend(["# UVs before texture matrix transforms.", "mtllib model.mtl"])
        codes += (geometry.TEXCOORD,)
    size = None
    coords = current_uv = 0
    shape = None
    vertices = normals = triangles = quads = 0
    matrix = False
    current_normal = 0
    position = [0, 0, 0]
    corners = []
    mode = 0
    for op, index, name, _, at in geometry.parameters(model, codes):
        if index != shape:
            shape = index
            current_normal = 0
            safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
            lines.append(f"o shape_{index:03d}_{safe_name}")
            if surfaces is not None:
                surface = surfaces[index]
                size = surface.size
                current_uv = 0
                lines.append(f"usemtl {surface.name}")
        if op == geometry.BEGIN:
            mode = geometry.WORD.unpack_from(model, at)[0]
            corners = []
        elif op == geometry.END:
            for face in faces(mode, len(corners)):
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
                if len(face) == 3:
                    triangles += 1
                else:
                    quads += 1
        elif op == geometry.TEXCOORD:
            if size is None:
                raise ValueError(
                    f"texture coordinates without texture at shape {index}"
                )
            s, t = geometry.UV.unpack_from(model, at)
            lines.append(f"vt {s / (16 * size[0]):.16g} {1 - t / (16 * size[1]):.16g}")
            coords += 1
            current_uv = coords
        elif op == geometry.NORMAL:
            vector = geometry.packed_components(model, at)
            if any(vector):
                lines.append("vn " + " ".join(f"{v / 512:.13g}" for v in vector))
                normals += 1
                current_normal = normals
            else:
                current_normal = 0
        elif op in geometry.VERTEX_OPS:
            # Partial coordinates and deltas carry across BEGIN/END within a shape.
            for axis, value in enumerate(geometry.vertex_components(model, at, op)):
                if value is not None:
                    position[axis] = position[axis] + value if op == 0x28 else value
            if any(not -32768 <= v <= 32767 for v in position):
                raise ValueError(
                    f"vertex position overflow at shape {index}, offset {at}"
                )
            lines.append("v " + " ".join(f"{v / 4096:.13g}" for v in position))
            vertices += 1
            if size is not None and not current_uv:
                raise ValueError(f"missing texture coordinates at shape {index}")
            corners.append((vertices, current_uv, current_normal))
        elif op in (0x14, 0x1B):
            matrix = True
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
