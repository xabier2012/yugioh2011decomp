"""Synthetic tests for compressed RPG script layouts and operand edits."""

import csv
import io
import struct

import lz
import pac
import pytest
import rpg_ws as ws

CODE = bytes.fromhex("b81234 83c0ff e80000 75fe e2fe c3")
SCRIPT = ws.Script(b"src\\test.ws", 0xDEADBEEF, CODE, b"abc")
ROWS = [
    ["0x0000", "mov ax, imm16", "0x3412"],
    ["0x0003", "add ax, imm8", "0xff"],
    ["0x0006", "call target16", "0x9"],
    ["0x0009", "jne target8", "0x9"],
    ["0x000b", "loop target8", "0xb"],
    ["0x000d", "ret", ""],
]


def listing(rows):
    stream = io.StringIO()
    csv.writer(stream).writerows([["offset", "instruction", "value"], *rows])
    stream.seek(0)
    return stream


def test_read_write_operand_rows():
    assert [ins.row() for ins in ws.instructions(CODE).values()] == ROWS
    assert ws.build_code(CODE, listing(reversed(ROWS))) == CODE
    edited = [row.copy() for row in ROWS]
    for row, value in zip(edited, ["65535", "0", "0x0", "13", "3"]):
        row[2] = value
    assert ws.build_code(CODE, listing(edited)) == bytes.fromhex(
        "b8ffff 83c000 e8f7ff 7502 e2f6 c3"
    )


@pytest.mark.parametrize(
    "index, column, value",
    [
        (0, 0, "0x1"),
        (0, 0, "3"),
        (0, 1, "mov bx, imm16"),
        (0, 2, "65536"),
        (0, 2, "-1"),
        (1, 2, "0x100"),
        (2, 2, "0x1"),
        (3, 2, "0xe"),
        (4, 2, ""),
        (5, 2, "1"),
    ],
)
def test_bad_row(index, column, value):
    rows = [row.copy() for row in ROWS]
    rows[index][column] = value
    with pytest.raises(ValueError, match=f"line {index + 2}:"):
        ws.build_code(CODE, listing(rows))


def test_missing_or_malformed_rows():
    with pytest.raises(ValueError, match="missing instruction"):
        ws.build_code(CODE, listing(ROWS[:-1]))
    with pytest.raises(ValueError, match="three columns"):
        ws.build_code(CODE, listing([["0"]]))
    with pytest.raises(ValueError, match="CSV header"):
        ws.build_code(CODE, io.StringIO("invalid\n"))


def test_short_target_range_and_near_wrap():
    code = b"\xeb\x00" + b"\x90" * 128 + b"\xc3"
    rows = [ins.row() for ins in ws.instructions(code).values()]
    rows[0][2] = "129"
    assert ws.build_code(code, listing(rows))[1] == 127
    rows[0][2] = "130"
    with pytest.raises(ValueError, match="out of range"):
        ws.build_code(code, listing(rows))
    # A 16-bit relative offset can reach the upper half of the segment.
    code = b"\xe8\x00\x80" + b"\xb8\0\0" * 10922 + b"\x90\x90\xc3"
    rows = [ins.row() for ins in ws.instructions(code).values()]
    assert rows[0][2] == "0x8003"
    assert ws.build_code(code, listing(rows)) == code


@pytest.mark.parametrize("code", [b"\xe8", b"\xc3\xb8", b"\xeb\xff", b"\xe2\x01\xc3"])
def test_bad_instruction_stream(code):
    with pytest.raises(ValueError):
        ws.instructions(code)


@pytest.mark.parametrize(
    "code_size,data_size,pad", [(1, 62, 64), (2, 61, 1), (3, 1, 59)]
)
def test_header_padding_and_roundtrip(code_size, data_size, pad):
    script = ws.Script(
        SCRIPT.source, SCRIPT.unk_34, b"\xc3" * code_size, b"a" * data_size
    )
    blob = script.pack()
    raw = lz.decompress(blob)
    assert blob[0] == 0x10
    offset = (code_size + 1) & ~1
    assert struct.unpack_from("<6I", raw, 32) == (
        0,
        offset,
        code_size,
        data_size,
        512 + offset + data_size + pad,
        0xDEADBEEF,
    )
    assert raw[56:512] == script.source.ljust(456, b"\0")
    assert raw[512:] == script.code.ljust(offset, b"\0") + script.data + bytes(pad)
    assert ws.parse(blob) == script


@pytest.mark.parametrize("pos", [0, 32, 36, 40, 44, 48, 56, 511, 513, -1])
def test_reject_invalid_header_or_padding(pos):
    script = ws.Script(SCRIPT.source, 0, b"\xc3", b"abc")
    raw = bytearray(lz.decompress(script.pack()))
    raw[pos] ^= 1
    with pytest.raises(ValueError):
        ws.parse(lz.compress(bytes(raw), lz.LZ10))


@pytest.mark.parametrize("blob", [b"", b"\x11\0\0\0", b"\x10\0\0\0"])
def test_empty_or_wrong_compression(blob):
    with pytest.raises(ValueError):
        ws.parse(blob)


def test_directory_and_pac_rebuild(tmp_path):
    root = tmp_path / "extract"
    source = root / "RPG_SCRIPT_J" / "test.lzws"
    source.parent.mkdir(parents=True)
    source.write_bytes(SCRIPT.pack())
    edits = tmp_path / "edits"
    ws.export(root, edits)
    folder = edits / source.relative_to(root)
    table = folder / "code.csv"
    data = folder / "data.bin"
    assert data.read_bytes() == SCRIPT.data
    with table.open(encoding="utf-8") as stream:
        assert list(csv.reader(stream))[1:] == ROWS
    output = tmp_path / "build" / source.name
    ws.build(source, folder, output)
    assert output.read_bytes() == source.read_bytes()
    data.write_bytes(b"xyz")
    with pytest.raises(ValueError, match="overwrite"):
        ws.export(root, edits)
    for path in (source, table, data):
        with pytest.raises(ValueError, match="overwrite"):
            ws.build(source, folder, path)
    ws.build(source, folder, output)
    template = tmp_path / "source.pac"
    template.write_bytes(pac.pack_pac([(source.name, source.read_bytes())]))
    archive = tmp_path / "out.pac"
    pac.pack_directory(template, source.parent, archive, raw_members=(output,))
    [(name, blob)] = pac.parse_pac(archive.read_bytes())
    assert name == source.name and ws.parse(blob) == ws.Script(
        SCRIPT.source, SCRIPT.unk_34, CODE, b"xyz"
    )
    with pytest.raises(ValueError, match="conflicting inputs"):
        pac.group_sources([folder, tmp_path / "test.lzws.raw"])
    data.write_bytes(b"too long")
    with pytest.raises(ValueError, match="expected 3 bytes"):
        ws.build(source, folder, output)
    assert output.read_bytes() == blob
