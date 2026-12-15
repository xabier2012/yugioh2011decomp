"""JNT0 rotation bank packing, independent of the key arrays."""

import csv
import struct
from io import StringIO

import jnt0
import pytest


def animation():
    # One pivot reference. Matrix 0 is present even though no key selects it.
    return (
        struct.pack("<4sHHIIIHxx", b"J\0AC", 1, 1, 0, 32, 40, 24)
        + struct.pack("<II", 0x302, 0x8000)
        + struct.pack("<Hhhxx", 0x20, 4096, 0)
        + struct.pack("<5hxx", -32768, 32760, 0, 0, 1)
    )


def rows():
    return list(csv.reader(StringIO(jnt0.export_csv(animation(), "matrix"))))


def rebuild(table):
    stream = StringIO()
    csv.writer(stream).writerows(table)
    stream.seek(0)
    return jnt0.build(animation(), stream, "matrix")


def test_matrix_and_pivot_values():
    header, matrix, pivot = rows()
    assert header == ["bank", "index", "source_sha256", "layout", *jnt0.nodes.MATRIX]
    assert matrix[:2] == ["matrix", "0"]
    assert matrix[3:] == [
        "rows",
        "-1",
        "0.999755859375",
        "0",
        "0",
        "0",
        "-1",
        "",
        "",
        "",
    ]
    assert pivot[:2] == ["pivot", "0"]
    assert pivot[3:] == ["m00/-B/A", "1", "0", "0", "0", "1", "0", "0", "0", "1"]
    assert rebuild([header, pivot, matrix]) == animation()
    matrix[4:10] = ["0", "-1", "0", "0", "0", "-1"]
    pivot[3:] = ["m11/B/-A", "0.5", "0", "-1", "0", "-1", "0", "-1", "0", "-0.5"]
    want = bytearray(animation())
    struct.pack_into("<Hhh", want, 32, 0x54, 2048, -4096)
    struct.pack_into("<5h", want, 40, 0, -32768, 0, 0, 1)
    assert rebuild([header, matrix, pivot]) == want


@pytest.mark.parametrize("negative", [True, False])
def test_sixth_value_bit_order_and_unused_bits(negative):
    # Groups 1, 2, 3, 4 in order. Only bit 0 of word 4 supplies the sign.
    raw = struct.pack("<5h", 1, 2, 3, 4, 6 + negative)
    layout, values = jnt0.decode_rotation(raw, "matrix", 0)
    assert values == (0, 0, 0, 0, 0, 0o1234 - 4096 * negative)
    data = bytearray(raw)
    cells = [str(v / 4096) for v in values] + [""] * 3
    jnt0.encode_rotation(data, "matrix", 0, layout, cells)
    assert data == raw


@pytest.mark.parametrize("pivot", range(9))
@pytest.mark.parametrize("signs", range(8))
def test_pivot_positions_and_signs(pivot, signs):
    raw = struct.pack("<Hhh", pivot | (signs << 4), -32768, 32767)
    layout, values = jnt0.decode_rotation(raw, "pivot", 0)
    assert values[pivot] == (-4096 if signs & 1 else 4096)
    data = bytearray(6)
    jnt0.encode_rotation(data, "pivot", 0, layout, [str(v / 4096) for v in values])
    assert data == raw


@pytest.mark.parametrize(
    "row,column,value,message",
    [
        (1, 0, "other", "unknown"),
        (1, 1, "1", "unknown"),
        (2, 2, "stale", "stale"),
        (1, 3, "m00/-B/A", "rows layout"),
        (1, 4, "1", "13-bit"),
        (1, 9, "-1.001", "13-bit"),
        (1, 10, "0", "empty third row"),
        (2, 3, "m33/B/A", "pivot layout"),
        (2, 3, "m00/A/B", "pivot layout"),
        (2, 4, "0", "does not fit"),
        (2, 8, "8", "16-bit"),
        (2, 12, "0", "does not fit"),
        (2, 9, "nan", "decimal"),
    ],
)
def test_invalid_cell(row, column, value, message):
    table = rows()
    table[row][column] = value
    with pytest.raises(ValueError, match=message):
        rebuild(table)


def test_matrix_csv_integrity(tmp_path):
    header, matrix, pivot = rows()
    for table, message in (
        ([header, matrix], "missing"),
        ([header, matrix, pivot, matrix], "duplicate"),
        ([header, matrix, pivot[:-1]], "columns"),
        ([header[1:], matrix, pivot], "header"),
    ):
        with pytest.raises(ValueError, match=message):
            rebuild(table)
    (tmp_path / "JNT0.bin").write_bytes(animation())
    jnt0.export(tmp_path, "matrix")
    with pytest.raises(ValueError, match="overwrite"):
        jnt0.export(tmp_path, "matrix")
