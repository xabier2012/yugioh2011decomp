"""Preview edited BYYP display lists as untextured, local-space Wavefront OBJ."""

import re
import struct
import sys
from collections.abc import Iterator
from pathlib import Path

import geometry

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


def wavefront(model: bytes) -> str:
    """Keep the original vertex stream, with one OBJ object per shape."""
    if len(model) < 44 or geometry.WORD.unpack_from(model, 4)[0] < 44:
        raise ValueError("missing model face counts")
    lines = ["# Local coordinates only. No scene transforms, materials or animation."]
    shape = None
    vertices = normals = triangles = quads = 0
    matrix = False
    current_normal = 0
    position = [0, 0, 0]
    corners = []
    mode = 0
    for op, index, name, _, at in geometry.parameters(model, CODES):
        if index != shape:
            shape = index
            current_normal = 0
            safe_name = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
            lines.append(f"o shape_{index:03d}_{safe_name}")
        if op == geometry.BEGIN:
            mode = geometry.WORD.unpack_from(model, at)[0]
            corners = []
        elif op == geometry.END:
            for face in faces(mode, len(corners)):
                points = [corners[i] for i in face]
                # OBJ requires consistent attribute references within each face.
                if all(n for _, n in points):
                    refs = [f"{v}//{n}" for v, n in points]
                else:
                    refs = [str(v) for v, _ in points]
                lines.append("f " + " ".join(refs))
                if len(face) == 3:
                    triangles += 1
                else:
                    quads += 1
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
            corners.append((vertices, current_normal))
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
