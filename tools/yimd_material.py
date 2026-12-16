"""Editable static BYYP material fields for tools/narc.py export --model-materials."""

import csv
import io
import struct

import yimd
from yima_material import CHANNELS

SUFFIX = ".materials.csv"
STRIDE = 88
FIELDS = ["light0", "light1", "light2", "light3", "faces", "alpha", "wrapS", "wrapT", *CHANNELS[:-1]]
COLUMNS = ["material", "name", *FIELDS]
RANGES = [range(2)] * 4 + [range(2, 4), range(32), range(3), range(3)] + [range(32)] * 12


def decode(data: bytes) -> list[bytes]:
    _, nodes = yimd.table(data)
    if len(data) < 96:
        raise ValueError("truncated YIMD material header")
    header = struct.unpack_from("<24I", data)
    count, start = header[8:10]
    slots, slot_start = header[14:16]
    if (count > 32 or slot_start < 96 or slot_start + slots * 4 != start
            or start + count * STRIDE != nodes):
        raise ValueError("invalid YIMD material table")
    records = []
    for pos in range(start, nodes, STRIDE):
        record = data[pos:pos + STRIDE]
        if b"\0" not in record[:64] or not record.partition(b"\0")[0].isascii():
            raise ValueError("invalid YIMD material name")
        palette, texture = struct.unpack_from("<bb", record, 0x47)
        if (palette, texture) != (-1, -1) and not (0 <= palette < header[20] and 0 <= texture < header[18]):
            raise ValueError("invalid YIMD material reference")
        validate(len(records), record[0x40:0x46] + record[0x49:0x57])
        records.append(record)
    return records


def validate(index, values):
    for field, value, allowed in zip(FIELDS, values, RANGES, strict=True):
        if value not in allowed:
            raise ValueError(f"material {index}: {field} out of range")


def to_csv(data: bytes) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    for index, record in enumerate(decode(data)):
        name = record.partition(b"\0")[0].decode("ascii")
        writer.writerow([index, name, *record[0x40:0x46], *record[0x49:0x57]])
    return stream.getvalue().encode()


def from_csv(source: bytes, template: bytes) -> bytes:
    records = decode(template)
    rows = csv.reader(io.StringIO(source.decode("utf-8-sig"), newline=""))
    if next(rows, None) != COLUMNS:
        raise ValueError("invalid YIMD material columns")
    result = bytearray(template)
    pos = struct.unpack_from("<I", template, 0x24)[0]
    for index, record in enumerate(records):
        row = next(rows, [])
        if len(row) != len(COLUMNS) or row[:2] != [str(index), record.partition(b"\0")[0].decode("ascii")]:
            raise ValueError(f"material {index}: expected original index, name and field count")
        values = list(map(int, row[2:]))
        validate(index, values)
        result[pos + 0x40:pos + 0x46] = bytes(values[:6])
        result[pos + 0x49:pos + 0x57] = bytes(values[6:])
        pos += STRIDE
    if next(rows, None) is not None:
        raise ValueError("extra YIMD material rows")
    return bytes(result)
