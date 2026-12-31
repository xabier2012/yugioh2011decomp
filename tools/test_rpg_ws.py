"""Synthetic tests for compressed RPG script layouts and operand edits."""

import csv
import io
import struct

import card_prop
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


def startup_code():
    # Near calls wrap backwards from the registration block to the wrapper at 0xE7.
    code = bytearray(b"\x90" * 0x110)
    code[:5] = bytes.fromhex("33c0 e80b01")
    code[0xF9:0x105] = bytes.fromhex("c70604000400 c70606000000")
    code.extend(bytes.fromhex("33c0 bb0500 e8cfff b81b00 bb0600 e8c6ff 33c0c3"))
    return bytes(code)


def test_registration_listing_and_edit(tmp_path):
    code = startup_code()
    script = ws.Script(SCRIPT.source, 0, code, SCRIPT.data)
    source = tmp_path / "test.lzws"
    source.write_bytes(script.pack())
    stream = io.StringIO()
    ws.list_registrations(source, stream)
    assert stream.getvalue().splitlines() == [
        "slot,code_csv_offset,target", "0,0x0112,0x0005", "27,0x011b,0x0006",
    ]
    rows = {pc: ins.row() for pc, ins in ws.instructions(code).items()}
    rows[0x112][2] = "0x6"
    edited = ws.build_code(code, listing(rows.values()))
    assert ws.registrations(edited) == [ws.Registration(0, 0x112, 6), ws.Registration(27, 0x11B, 6)]


@pytest.mark.parametrize("offset, value, error", [
    (2, 0, "startup call"), (3, 0, "registration entry"),
    (0xFD, 5, "command 4 stores"), (0x101, 2, "command 4 stores"),
    (0x112, 0xBA, "registration call"), (0x116, 0xCE, "registration call"),
    (0x113, 1, "invalid registration target"), (0x114, 2, "invalid registration target"),
    (0x118, 0, "expected a slot"), (0x119, 0, "duplicate"), (0x119, 28, "unsupported"),
    (0x121, 0, "end of registrations"),
])
def test_bad_registrations(offset, value, error):
    code = bytearray(startup_code())
    code[offset] = value
    with pytest.raises(ValueError, match=error):
        ws.registrations(bytes(code))


def test_short_registration_block():
    with pytest.raises(ValueError, match="truncated registration"):
        ws.registrations(startup_code()[:0x11E])


def variable_code(start=0x100):
    code = bytearray(b"\x90" * (start + 0x84))
    # Three real-mode wrappers with a four-byte data prefix. Keep the fixture
    # independent of the signature builder and include forward and wrapped calls.
    code[0x40:0x64] = bytes.fromhex(
        "5299 a30800 89160a00 8bc399 a30c00 89160e00 c70604000009 c70606000000 a10801 5ac3"
    )
    code[0x64:0x7E] = bytes.fromhex("5299 a30800 89160a00 c70604000109 c70606000000 a10801 5ac3")
    code[0x7E:0xA2] = bytes.fromhex(
        "5299 a30800 89160a00 8bc399 a30c00 89160e00 c70604000209 c70606000000 a10801 5ac3"
    )
    code[0:5] = bytes.fromhex("33c0 e85f00")
    code[start:start + 6] = bytes.fromhex("b8b928 bbffff")
    struct.pack_into("<BH", code, start + 6, 0xE8, (0x40 - start - 9) & 0xFFFF)
    code[start + 9:start + 14] = bytes.fromhex("b8204e 33db")
    struct.pack_into("<BH", code, start + 14, 0xE8, (0x40 - start - 17) & 0xFFFF)
    code[start + 17:start + 23] = bytes.fromhex("b8e027 bb0100")
    struct.pack_into("<BH", code, start + 23, 0xE8, (0x7E - start - 26) & 0xFFFF)
    return code


@pytest.mark.parametrize("start", [0x100, 0x8100])
def test_variable_calls(start):
    assert ws.variable_calls(bytes(variable_code(start))) == [
        ws.VariableCall(2, False, 0, None),
        ws.VariableCall(start + 6, True, 0x28B9, start, -1, start + 3),
        ws.VariableCall(start + 14, True, 20000, start + 9, 0, None),
        ws.VariableCall(start + 23, True, 0x27E0, start + 17, 1, start + 20, milestone=True),
    ]


def test_variable_listing_and_edit(tmp_path):
    source = tmp_path / "test.lzws"
    source.write_bytes(ws.Script(SCRIPT.source, 0, bytes(variable_code()), SCRIPT.data).pack())
    stream = io.StringIO()
    ws.list_variables(tmp_path, stream)
    assert stream.getvalue().splitlines() == [
        "script,call_offset,access,id,group,id_offset,value,value_offset",
        "test,0x0002,read,0x0,variable,,,",
        "test,0x0106,write,0x28b9,story_flag,0x0100,-1,0x0103",
        "test,0x010e,write,0x4e20,profile_flag,0x0109,0,",
        "test,0x0117,milestone,0x27e0,story_flag,0x0111,1,0x0114",
    ]
    code = ws.parse(source.read_bytes()).code
    instructions = ws.instructions(code)
    rows = [ins.row() for ins in instructions.values()]
    for row in rows:
        if row[0] == "0x0103":
            row[2] = "0x1"
    changed = ws.build_code(code, listing(rows))
    assert ws.variable_calls(changed)[1].value == 1
    assert changed[:0x104] == code[:0x104] and changed[0x106:] == code[0x106:]


def test_computed_variable_write(tmp_path):
    code = variable_code()
    # Push destination 78, read variable 3, increment the result in BX and write back.
    code[0x120:0x131] = bytes.fromhex("b84e00 50 b80300 e83aff 8bd8 43 58 e80fff")
    # The same sequence for milestone 46 reads its own previous value.
    code[0x140:0x151] = bytes.fromhex("b82e00 50 b82e00 e81aff 8bd8 43 58 e82dff")
    source = tmp_path / "test.lzws"
    source.write_bytes(ws.Script(SCRIPT.source, 0, bytes(code), SCRIPT.data).pack())
    stream = io.StringIO()
    ws.list_variables(source, stream)
    assert stream.getvalue().splitlines()[-4:] == [
        "test,0x0127,read,0x3,variable,0x0124,,",
        "test,0x012e,write,0x4e,variable,0x0120,computed,",
        "test,0x0147,read,0x2e,variable,0x0144,,",
        "test,0x014e,milestone,0x2e,variable,0x0140,computed,",
    ]


@pytest.mark.parametrize("pos,byte,error", [
    (0x54, 1, "wrappers"), (0x70, 1, "wrappers"), (0x100, 0xB9, "unknown variable ID"),
    (0x92, 0, "wrappers"), (0x88, 0xC2, "wrappers"), (0x111, 0xB9, "unknown variable ID"),
    (0x183, 0xE8, "boundaries"), (0x3F, 0xB8, "boundaries"),
])
def test_bad_variable_calls(pos, byte, error):
    code = variable_code()
    code[pos] = byte
    with pytest.raises(ValueError, match=error):
        ws.variable_calls(bytes(code))


def test_duplicate_variable_wrappers():
    code = variable_code()
    code[0x181:0x181] = code[0x40:0xA2] + bytes(14)
    with pytest.raises(ValueError, match="wrappers"):
        ws.variable_calls(bytes(code))


def test_variable_range_edges():
    for key, group in ((-1, "out_of_range"), (79, "variable"), (80, "out_of_range"),
                       (10000, "story_flag"), (11279, "story_flag"), (11280, "out_of_range"),
                       (20000, "profile_flag"), (20249, "profile_flag"), (20250, "out_of_range")):
        assert ws.VariableCall(0, False, key, None).group == group


def release_code():
    code = bytearray(b"\x90" * 0x204)
    code[0x1C4:0x1DE] = bytes.fromhex("5299 a30800 89160a00 c70604008100 c70606000000 a10801 5ac3")
    code[0x1F0:0x1FB] = bytes.fromhex("33c0 e8cfff b81800 e8c9ff")
    return code


def test_map_release_listing(tmp_path):
    source = tmp_path / "test.lzws"
    source.write_bytes(ws.Script(SCRIPT.source, 0, bytes(release_code()), SCRIPT.data).pack())
    stream = io.StringIO()
    ws.list_map_releases(source, stream)
    assert stream.getvalue().splitlines() == [
        "slot,setup_offset,call_offset", "0,0x01f0,0x01f2", "24,0x01f5,0x01f8",
    ]


@pytest.mark.parametrize("offset, value, error", [
    (0x1CF, 6, "wrapper"), (0x1D1, 0x80, "wrapper"), (0x1F5, 0xBB, "unknown map slot"),
    (0x1F6, 25, "invalid map slot"), (0x203, 0xE8, "incomplete instruction"),
])
def test_bad_map_release(offset, value, error):
    code = release_code()
    code[offset] = value
    with pytest.raises(ValueError, match=error):
        ws.map_releases(bytes(code))


def test_map_release_ignores_operand_bytes():
    code = release_code()
    # 0xE8 at 0x1F8 belongs to the preceding MOV immediate.
    code[0x1F7] = 0xB9
    code[0x1F5:0x1F7] = b"\x90\x90"
    assert ws.map_releases(bytes(code)) == [ws.MapRelease(0x1F0, 0x1F2, 0)]


def label_script(prologue=b"\x51\x52", data=b"abc\0abc\0next"):
    code = bytearray(startup_code())
    prefix = (len(code) + 1) & 14
    pos = 5 + len(prologue)
    code[5:pos] = prologue
    struct.pack_into("<BHBH", code, pos, 0xB8, prefix + 4, 0xE8, 0xCE - pos - 6)
    code[0xCE:0xDD] = bytes.fromhex("33db a30800 891e0a00 c70604000300")
    return ws.Script(SCRIPT.source, 0, bytes(code), data)


def map_code(target=0x200):
    # Preserve the data prefix of four bytes when moving the registration block.
    code = bytearray(label_script().code)
    code[0x110:0x110] = b"\x90" * target
    struct.pack_into("<H", code, 3, 0x110 + target - 5)
    struct.pack_into("<H", code, target + 0x113, target)
    for pos in (target + 0x116, target + 0x11F):
        struct.pack_into("<H", code, pos, (0xE7 - pos - 2) & 0xFFFF)
    code[0x1B1:0x1BD] = bytes.fromhex("c70604008000 c70606000000")
    entry = bytearray.fromhex("5152 b80800 e80000")
    struct.pack_into("<H", entry, 6, (0xCE - target - 8) & 0xFFFF)
    for slot, dx in enumerate(("33d2", "ba0a00")):
        entry.extend(bytes.fromhex("33c050 " * 4 + "b8220050 " + "33c050 " * 2))
        entry.extend(struct.pack("<BH", 0xB8, slot))
        entry.extend(bytes.fromhex(f"bb0000 b90c00 {dx} e8"))
        entry.extend(struct.pack("<H", (0x132 - target - len(entry) - 2) & 0xFFFF))
        entry.extend(bytes.fromhex("83c40e"))
    code[target:target + len(entry)] = entry
    return code


def test_map_load_listing(tmp_path):
    source = tmp_path / "test.lzws"
    code = bytes(map_code())
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, b"abc\0abc\0data/a.nsbmd\0").pack())
    stream = io.StringIO()
    ws.list_map_loads(source, stream)
    assert stream.getvalue().splitlines() == [
        "slot,setup_offset,call_offset,model_offset,model",
        "0,0x0208,0x0229,0x0008,data/a.nsbmd", "1,0x022f,0x0251,0x0008,data/a.nsbmd",
    ]


@pytest.mark.parametrize("target", [0x200, 0x8100])
def test_map_load_arguments(target):
    rows = ws.map_loads(bytes(map_code(target)), target)
    assert [row.arguments for row in rows] == [(12, dx, 0, 0, 34, 0, 0, 0, 0) for dx in (0, 10)]
    assert [row.call for row in rows] == [target + 0x29, target + 0x51]


@pytest.mark.parametrize("offset, value, error", [
    (0x1B5, 0x81, "stores"), (0x21F, 25, "slot"), (0x222, 1, "slot"), (0x22E, 12, "cleanup"),
])
def test_invalid_map_load(offset, value, error):
    code = map_code()
    code[offset] = value
    with pytest.raises(ValueError, match=error):
        ws.map_loads(bytes(code), 0x200)


@pytest.mark.parametrize("offset, count", [(0x200, 0), (0x22A, 0), (0x22F, 1), (0x252, 1)])
def test_map_load_stops_at_other_code(offset, count):
    code = map_code()
    code[offset] ^= 1
    assert len(ws.map_loads(bytes(code), 0x200)) == count


@pytest.mark.parametrize("prologue", ["5152", "515256", "5152565733f633ff"])
def test_label_export_and_edit(tmp_path, prologue):
    source, folder, output = (tmp_path / name for name in ("test.lzws", "edit", "out"))
    source.write_bytes(label_script(bytes.fromhex(prologue)).pack())
    ws.export(source, folder)
    label = folder / "label.csv"
    text = label.read_text(encoding="utf-8")
    assert text == "offset,capacity,original,replacement\n0x0004,3,abc,\n"
    ws.build(source, folder, output)
    assert output.read_bytes() == source.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, label)
    with pytest.raises(ValueError, match="overwrite"):
        ws.export(source, folder, labels_only=True)
    label.unlink()
    (folder / "data.bin").write_bytes(b"abc\0abc\0edit")
    ws.export(source, folder, labels_only=True)
    assert label.read_text(encoding="utf-8") == text
    label.write_text(text.rstrip() + "\u3042\n", encoding="utf-8-sig")
    ws.build(source, folder, output)
    assert ws.parse(output.read_bytes()).data == b"abc\0\x82\xa0\0\0edit"
    (folder / "data.bin").write_bytes(b"abc\0bad\0edit")
    with pytest.raises(ValueError, match="conflicting"):
        ws.build(source, folder, output)


@pytest.mark.parametrize("row", [
    "", "0,3,abc,x", "4,2,abc,x", "4,3,xyz,x", "4,3,abc,x\n4,3,abc,x",
    "4,3,abc,\u3042\u3042", "4,3,abc,\u00a5", "4,3,abc,\u2603",
    "4,3,abc,x\0y", '4,3,abc,"x\ny"',
])
def test_bad_label_edit(row):
    script = label_script()
    with pytest.raises(ValueError):
        ws.build_label(script, script.data, io.StringIO(",".join(ws.PATH_FIELDS) + "\n" + row))


@pytest.mark.parametrize("data", [
    b"abcd", b"abc\0\0", b"abc\0no", b"abc\0\x81\0", b"abc\0" + b"x" * 256 + b"\0",
])
def test_invalid_label_data(data):
    with pytest.raises(ValueError):
        ws.startup_label(label_script(data=data))


def test_label_requires_matching_entry_and_helper():
    script = label_script()
    assert ws.entry_label(script, 6) is None
    assert ws.startup_label(SCRIPT) is None
    for pos, byte, error in ((8, 3, "pointer"), (0xDB, 4, "helper")):
        code = bytearray(script.code)
        code[pos] = byte
        with pytest.raises(ValueError, match=error):
            ws.startup_label(ws.Script(script.source, 0, bytes(code), script.data))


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


def race_script():
    code = bytearray(b"\x90" * 0x7C)
    code[0:9] = bytes.fromhex("b80e00 bb2000 e81700")
    code[0x20:0x47] = bytes.fromhex(
        "5299 a31000 89161200 33c0 891e1400 a31600 c7060c00820a c7060e000000 a11001 8b1e1201 5ac3"
    )
    return ws.Script(SCRIPT.source, 0, bytes(code), b"xy" + struct.pack("<4I", 0, 3, 13, 180) + b"abtest\0")


def timed_script():
    script = race_script()
    return ws.Script(script.source, 0, script.code, b"xy" + struct.pack("<4I", 0, 0, 0, 180) + b"abtest\0")


def test_race_limits(tmp_path):
    source, edits, out = tmp_path / "source.lzws", tmp_path / "edit", tmp_path / "output"
    script = timed_script()
    source.write_bytes(script.pack())
    ws.export(source, edits)
    limits = edits / "race_limits.csv"
    header = b"call,record,original,seconds\n"
    original = limits.read_bytes()
    assert original == header + b"0x0006,0x0002,180,180\n"
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, edits, limits)
    courses = edits / "race_courses.csv"
    for course in (1, 4, 5, 6):
        courses.write_bytes(f"call,record,original,course\n6,2,1,{course}\n".encode())
        for seconds in (1, 7, 180, 3599):
            limits.write_bytes(header + f"6,2,180,{seconds}\n".encode())
            if course > 4 and seconds != 180:
                with pytest.raises(ValueError, match="conflicting"):
                    ws.build(source, edits, out)
                continue
            ws.build(source, edits, out)
            assert ws.parse(out.read_bytes()).data == (
                b"xy" + struct.pack("<4I", course - 1, 0, 0, seconds) + b"abtest\0"
            )
    limits.unlink()
    courses.unlink()
    ws.build(source, edits, out)
    assert out.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("row, error", [
    ("6,2,180,0", "seconds"), ("6,2,180,3600", "seconds"), ("6,2,180,-1", "seconds"),
    ("6,2,180,1.5", "invalid literal"), ("", "missing"), ("6,2,180,1\n6,2,180,2", "duplicate"),
    ("6,2,179,1", "changed"), ("6,3,180,1", "changed"), ("5,2,180,1", "unknown"),
])
def test_bad_limit_row(row, error):
    script = timed_script()
    stream = io.StringIO("call,record,original,seconds\n" + row)
    with pytest.raises(ValueError, match=error):
        ws.build_race_table(script, script.code, script.data, stream, limits=True)


@pytest.mark.parametrize("index, value", [(0, 4), (0, 5), (1, 3), (2, 13), (3, 60)])
def test_conflicting_limit_edits(index, value):
    script = timed_script()
    data = bytearray(script.data)
    struct.pack_into("<I", data, 2 + 4 * index, value)
    if index != 3:
        assert not ws.race_limits(data, ws.race_calls(script.code, data))
    stream = io.StringIO("call,record,original,seconds\n6,2,180,7\n")
    with pytest.raises(ValueError, match="conflicting"):
        ws.build_race_table(script, script.code, data, stream, limits=True)


def test_race_course_files(tmp_path):
    source = tmp_path / "source.lzws"
    script = race_script()
    source.write_bytes(script.pack())
    edits, out = tmp_path / "edit", tmp_path / "edited.lzws"
    ws.export(source, edits)
    assert not (edits / "race_limits.csv").exists()
    courses = edits / "race_courses.csv"
    header = b"call,record,original,course\n"
    original = courses.read_bytes()
    assert original == header + b"0x0006,0x0002,1,1\n"
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, edits, courses)
    courses.write_bytes(header + b"6,2,1,6\n")
    ws.build(source, edits, out)
    changed = ws.parse(out.read_bytes())
    assert changed.code == script.code
    assert changed.data == b"xy\x05" + script.data[3:]
    courses.write_bytes(original)
    ws.build(source, edits, out)
    assert out.read_bytes() == source.read_bytes()
    courses.unlink()
    ws.build(source, edits, out)
    assert out.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("row, error", [
    ("6,2,1,7", "course 1..6"), ("6,2,1,0", "course 1..6"), ("", "missing"),
    ("6,2,1,2\n6,2,1,3", "duplicate"), ("6,2,2,3", "changed"), ("6,1,1,2", "changed"),
    ("5,2,1,2", "unknown"), ("6,2,1", "four columns"),
])
def test_bad_race_row(row, error):
    script = race_script()
    with pytest.raises(ValueError, match=error):
        ws.build_courses(script, script.code, script.data, io.StringIO("call,record,original,course\n" + row))


def test_conflicting_race_edits():
    script = race_script()

    def table():
        return io.StringIO("call,record,original,course\n6,2,1,2\n")

    with pytest.raises(ValueError, match="conflicting"):
        ws.build_courses(script, script.code, b"xy\x03" + script.data[3:], table())
    with pytest.raises(ValueError, match="differ"):
        ws.build_courses(script, script.code[:7] + b"\x18" + script.code[8:], script.data, table())
    with pytest.raises(ValueError, match="race record"):
        ws.race_calls(script.code, script.data[:17])
    with pytest.raises(ValueError, match="header"):
        ws.build_courses(script, script.code, script.data, io.StringIO("course\n"))


def wait_code():
    code = variable_code()
    code[0xC0:0xDA] = ws.ax_wrapper(4, 0xA01)
    code[0x140:0x14C] = bytes.fromhex("b83c00 e87aff b81400 e874ff")
    code[-1] = 0xC3
    return bytes(code)


def writes(rows):
    return io.StringIO("call,variable,value\n" + rows)


def test_insert_before_two_waits():
    code = wait_code()
    assert ws.wait_sites(code) == (0x40, 0xC0, {0x143, 0x149})
    # An independent duration change in code.csv should survive both insertions.
    edited = code[:0x141] + b"\x01" + code[0x142:]
    result = ws.insert_writes(code, edited, writes("0x149,79,32767\n0x143,0,-32767\n"))
    assert len(result) == len(code) + 32
    assert (len(result) + 1) & 14 == 4
    listing = ws.instructions(result)
    assert listing[0x140].value == 1
    for call, start, key, value in ((0x149, 0x184, 79, 32767), (0x143, 0x194, 0, -32767)):
        assert listing[call].value == start
        assert result[start:start + 2] == b"\x50\x53"
        assert listing[start + 2].value == key
        assert listing[start + 5].value == value & 0xFFFF
        assert listing[start + 8].value == 0x40
        assert result[start + 11:start + 14] == b"\x5b\x58\xe9"
        assert listing[start + 13].value == 0xC0


@pytest.mark.parametrize("row, error", [
    ("0x143,1", "three columns"), ("0x143,1,2,3", "three columns"),
    ("0x143,1,2\n323,1,3", "duplicate"), ("0x144,1,2", "wait call"),
    ("0x106,1,2", "wait call"), ("0x143,-1,0", "variable"), ("0x143,80,0", "variable"),
    ("0x143,79,-32768", "value"), ("0x143,79,32768", "value"),
])
def test_bad_before_wait_rows(row, error):
    code = wait_code()
    with pytest.raises(ValueError, match=error):
        ws.insert_writes(code, code, writes(row))


def test_wait_conflicts_and_bounds():
    code = wait_code()
    changed = code[:0x144] + b"\xfa" + code[0x145:]  # Retarget the wait to the setter.
    for original, updated in ((code, changed), (changed, code)):
        with pytest.raises(ValueError, match="unchanged"):
            ws.insert_writes(original, updated, writes("0x143,1,1"))
    for pos in (0x40, 0xC0):
        with pytest.raises(ValueError, match="wrapper"):
            ws.insert_writes(code, code[:pos] + b"\x53" + code[pos + 1:], writes("0x143,1,1"))
    with pytest.raises(ValueError, match="fall through"):
        ws.wait_sites(code[:-1] + b"\x90")
    with pytest.raises(ValueError, match="header"):
        ws.insert_writes(code, code, io.StringIO("variable,value,call\n"))
    with pytest.raises(ValueError, match="16-bit"):
        ws.insert_writes(code, code, writes("0x143,1,1\n" * 4096))


def dialogue_code():
    code = bytearray(startup_code())
    code[0x40:0x64] = ws.ax_wrapper(4, 0x900, bx=True)
    code[0x70:0xD3] = bytes.fromhex(
        "558bec52568bf2 99a3080089160a00 8bc399a30c0089160e00 8bc199a3100089161200 "
        "8bc699a3140089161600 8b460499a3180089161a00 c70604008208 c70606000000 "
        "a108015e5a5dc3 5152568bf152b9ffff8bd6e8a7ff83c402a108015e5a59c3"
    )
    code[0x10:0x1E] = bytes.fromhex("b8db00 bb6700 33c9 ba0100 e89d00")
    code[0x20:0x2D] = bytes.fromhex("b8ca00 bb6800 33c9 33d2 e88e00")
    code.extend(ws.ax_wrapper(4, 0xA01) + b"\x90" * 5 + b"\xc3")
    code[0x30:0x36] = bytes.fromhex("b81000 e8ee00")
    return bytes(code)


def messages(rows):
    return io.StringIO("call,speaker,message,variable,value\n" + rows)


def test_combined_dialogue_and_wait(tmp_path):
    code = dialogue_code()
    assert ws.write_sites(code, messages=True) == (0x40, 0xBB, {0x1B: (219, 103), 0x2A: (202, 104)})
    source, folder, output = tmp_path / "test.lzws", tmp_path / "edit", tmp_path / "out"
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, SCRIPT.data).pack())
    ws.export(source, folder)
    table = folder / "before_message.csv"
    header = table.read_bytes()
    assert header == b"call,speaker,message,variable,value\n"
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, table)
    table.write_bytes(header + b"0x1b,0xdb,103,79,32767\n0x2a,202,104,0,-1\n")
    wait = folder / "before_wait.csv"
    wait.write_bytes(wait.read_bytes() + b"0x33,1,123\n")
    ws.build(source, folder, output)
    edited = ws.parse(output.read_bytes()).code
    assert len(edited) == len(code) + 48
    listing = ws.instructions(edited)
    for i, (pc, target) in enumerate(((0x33, 0x124), (0x1B, 0xBB), (0x2A, 0xBB))):
        start = len(code) + 16 * i
        assert listing[pc].value == start
        assert listing[start + 8].value == 0x40
        assert listing[start + 13].value == target
    table.unlink()
    wait.unlink()
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()


@pytest.mark.parametrize("row, error", [
    ("0x1b,79,1", "five columns"), ("0x1b,219,103,79,1\n27,219,103,79,2", "duplicate"),
    ("0x1b,219,105,79,1", "message call"), ("0x1b,218,103,79,1", "message call"),
    ("0x33,219,103,79,1", "message call"), ("0x1b,219,103,80,1", "variable"),
    ("0x1b,219,103,79,-32768", "value"),
])
def test_bad_before_message_rows(row, error):
    code = dialogue_code()
    with pytest.raises(ValueError, match=error):
        ws.insert_writes(code, code, messages(row), messages=True)


@pytest.mark.parametrize("pos, change, error", [
    (0x14, "68", "unchanged"), (0x1C, "b500", "unchanged"),
    (0x0C, "eb05", "unchanged"), (0x113, "1b00", "unchanged"),
    (0xAC, "83", "wrapper"), (0xC2, "00", "wrapper"),
])
def test_dialogue_conflicts(pos, change, error):
    code = dialogue_code()
    edited = bytearray(code)
    data = bytes.fromhex(change)
    edited[pos:pos + len(data)] = data
    with pytest.raises(ValueError, match=error):
        ws.insert_writes(code, bytes(edited), messages("0x1b,219,103,79,1"), messages=True)


def condition_code():
    code = bytearray(dialogue_code())
    code[0x21:0x23] = b"\xdb\x00"  # Same speaker for both calls.
    code.extend(ws.ax_wrapper(4, 0x901) + b"\x90" * 5 + b"\xc3")
    return bytes(code)


def conditions(rows):
    return io.StringIO("call,speaker,message,variable,equals,replacement\n" + rows)


def balances(rows):
    return io.StringIO("call,speaker,message,minimum_dp,replacement\n" + rows)


@pytest.mark.parametrize("minimum", [1, 65535, 65536, 9999999])
def test_balance_condition(minimum):
    code = condition_code() + ws.balance_wrapper(4)
    assert ws.insert_conditions(code, code, balances("")) == code
    table = balances(f"27,219,103,{minimum},104\n42,219,104,100,45\n")
    edited = ws.insert_conditions(code, code, table, added={45})
    listing = ws.instructions(edited)
    assert len(edited) == len(code) + 64
    for i, (call, amount, replacement) in enumerate(((27, minimum, 104), (42, 100, 45))):
        start = len(code) + i * 32
        assert listing[call].value == start
        assert listing[start + 4].value == amount & 0xFFFF
        assert listing[start + 7].value == amount >> 16
        assert listing[start + 10].value == len(condition_code())
        assert listing[start + 17].value == start + 27
        assert listing[start + 21].value == replacement
        assert listing[start + 24].value == listing[start + 29].value == 0xBB


@pytest.mark.parametrize("row, error", [
    ("27,219,103,100", "five columns"), ("27,219,103,100,104,append", "five columns"),
    ("27,219,103,0,104", "minimum_dp"), ("27,219,103,10000000,104", "minimum_dp"),
    ("27,219,103,-1,104", "minimum_dp"), ("27,219,103,100,45", "same speaker"),
    ("27,219,103,100,104\n27,219,103,200,104", "duplicate"), ("27,218,103,100,104", "message call"),
])
def test_invalid_balance_condition(row, error):
    code = condition_code() + ws.balance_wrapper(4)
    with pytest.raises(ValueError, match=error):
        ws.insert_conditions(code, code, balances(row))


def test_balance_followup_and_replacement_share_a_script():
    code = condition_code() + ws.balance_wrapper(4)
    header = "call,speaker,message,minimum_dp,replacement,mode\n"
    table = io.StringIO(header + "27,219,103,65538,45,append\n42,219,104,100,103,replace\n")
    edited = ws.insert_conditions(code, code, table, added={45})
    start = len(code)
    listing = ws.instructions(edited)
    assert len(edited) == start + 64
    assert ws.registrations(edited) == ws.registrations(code)
    assert listing[27].value == start
    assert listing[42].value == start + 32
    assert listing[start + 2].value == 2
    assert listing[start + 5].value == 1
    assert listing[start + 8].value == len(condition_code())
    assert listing[start + 15].value == start + 29
    assert listing[start + 20].text == "call target16"
    assert listing[start + 20].value == listing[start + 29].value == 0xBB
    assert listing[start + 26].value == 45
    legacy = ws.insert_conditions(code, code, balances("27,219,103,65538,104\n42,219,104,100,103"))
    assert edited[start + 32:] == legacy[start + 32:]


@pytest.mark.parametrize("row, error", [
    ("27,219,103,100,104", "six columns"),
    ("27,219,103,100,104,after", "mode"),
    ("27,219,103,100,45,append", "same speaker"),
    ("27,219,103,0,104,append", "minimum_dp"),
    ("27,219,103,100,104,append\n27,219,103,200,104,replace", "duplicate"),
    ("27,219,103,100,104,append\n" * 2048, "16-bit"),
])
def test_bad_balance_followup(row, error):
    code = condition_code() + ws.balance_wrapper(4)
    table = io.StringIO("call,speaker,message,minimum_dp,replacement,mode\n" + row)
    with pytest.raises(ValueError, match=error):
        ws.insert_conditions(code, code, table)


def test_balance_requires_unique_unchanged_wrapper():
    wrapper = ws.balance_wrapper(4)
    code = condition_code() + wrapper
    for candidate in (condition_code(), code + wrapper, code[:-48] + b"\x53" + wrapper[1:]):
        with pytest.raises(ValueError, match="0x603"):
            ws.insert_conditions(code, candidate, balances("27,219,103,100,104"))


def test_conditional_dialogue(tmp_path):
    code = condition_code()
    source, folder, output = tmp_path / "test.lzws", tmp_path / "edit", tmp_path / "out"
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, SCRIPT.data).pack())
    ws.export(source, folder)
    table = folder / "message_if.csv"
    header = table.read_bytes()
    assert header == conditions("").getvalue().encode()
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, table)
    table.write_bytes(header + b"0x1b,219,103,79,-32767,104\n0x2a,219,104,0,32767,103\n")
    ws.build(source, folder, output)
    edited = ws.parse(output.read_bytes()).code
    listing = ws.instructions(edited)
    assert len(edited) == len(code) + 64
    assert ws.registrations(edited) == ws.registrations(code)
    for i, (call, key, value, replacement) in enumerate(((0x1B, 79, -32767, 104), (0x2A, 0, 32767, 103))):
        start = len(code) + i * 32
        assert listing[call].value == start
        assert listing[start + 4].value == key
        assert listing[start + 7].value == len(code) - 32
        assert listing[start + 10].value == value & 0xFFFF
        assert listing[start + 13].value == start + 25
        assert listing[start + 19].value == replacement
        assert listing[start + 22].value == listing[start + 29].value == 0xBB
    table.unlink()
    ws.build(source, folder, output)
    assert output.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("row, error", [
    ("0x1b,219,103,79,1", "six columns"), ("27,219,103,0,1,104\n27,219,103,1,2,104", "duplicate"),
    ("27,219,103,80,0,104", "variable"), ("27,219,103,79,-32768,104", "value"),
    ("27,219,103,79,32768,104", "value"), ("27,219,103,0,1,103", "another listed"),
    ("27,219,103,0,1,105", "another listed"), ("27,202,103,0,1,104", "message call"),
])
def test_bad_condition_rows(row, error):
    code = condition_code()
    with pytest.raises(ValueError, match=error):
        ws.insert_conditions(code, code, conditions(row))


def test_followup_and_replacement_share_a_script():
    code = condition_code()
    table = io.StringIO("call,speaker,message,variable,equals,replacement,mode\n"
                        "27,219,103,79,-32767,104,append\n42,219,104,0,32767,103,replace\n")
    edited = ws.insert_conditions(code, code, table)
    start = len(code)
    listing = ws.instructions(edited)
    assert len(edited) == start + 64
    assert ws.registrations(edited) == ws.registrations(code)
    assert listing[27].value == start
    assert listing[42].value == start + 32
    assert listing[start + 1].value == 79
    assert listing[start + 4].value == start - 32
    assert listing[start + 7].value == 0x8001
    assert listing[start + 10].value == start + 28
    assert listing[start + 16].text == "call target16"
    assert listing[start + 22].value == 104
    for offset in (16, 25, 29):
        assert listing[start + offset].value == 0xBB
    legacy = ws.insert_conditions(code, code, conditions("27,219,103,79,-32767,104\n42,219,104,0,32767,103"))
    assert edited[start + 32:] == legacy[start + 32:]


@pytest.mark.parametrize("row, error", [
    ("27,219,103,79,1,104", "seven columns"),
    ("27,219,103,79,1,104,after", "mode"),
    ("27,219,103,79,1,105,append", "same speaker"),
    ("27,219,103,79,1,104,append\n27,219,103,79,1,104,replace", "duplicate"),
])
def test_bad_followup(row, error):
    code = condition_code()
    table = io.StringIO("call,speaker,message,variable,equals,replacement,mode\n" + row)
    with pytest.raises(ValueError, match=error):
        ws.insert_conditions(code, code, table)


def choice_code():
    wrapper = ws.dialog_wrapper(4, 0x886, 4)
    return condition_code() + wrapper + b"\xc3" * (-len(wrapper) % 16)


def choices(rows):
    return io.StringIO("call,speaker,message,prompt,yes\n" + rows)


def test_dialogue_choices(tmp_path):
    code = choice_code()
    source, folder, output = tmp_path / "test.lzws", tmp_path / "edit", tmp_path / "out"
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, SCRIPT.data).pack())
    ws.export(source, folder)
    table = folder / "message_choice.csv"
    header = table.read_bytes()
    assert header == choices("").getvalue().encode()
    table.write_bytes(header + b"27,219,103,317,104\n42,219,104,313,103\n")
    ws.build(source, folder, output)
    edited = ws.parse(output.read_bytes()).code
    listing = ws.instructions(edited)
    assert len(edited) == len(code) + 96
    assert ws.registrations(edited) == ws.registrations(code)
    for i, (call, prompt, original, yes) in enumerate(((27, 317, 103, 104), (42, 313, 104, 103))):
        start = len(code) + i * 48
        assert listing[call].value == start
        assert [listing[start + n].value for n in (13, 16, 19, 22)] == [0, prompt, 350, 351]
        assert listing[start + 25].value == len(condition_code())
        assert listing[start + 33].value == original
        assert listing[start + 39].value == start + 44
        assert listing[start + 41].value == yes
        assert listing[start + 45].value == 0xBB
    table.write_bytes(header)
    ws.build(source, folder, output)
    assert output.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("row, error", [
    ("27,219,103,317", "five columns"), ("27,219,103,302,104", "prompt"),
    ("27,219,103,317,103", "another listed"), ("27,219,103,317,105", "same speaker"),
    ("27,219,103,317,104\n27,219,103,313,104", "duplicate"), ("28,219,103,317,104", "message call"),
])
def test_bad_choice(row, error):
    code = choice_code()
    with pytest.raises(ValueError, match=error):
        ws.insert_choices(code, code, choices(row))


def test_choice_conflicts():
    code = choice_code()
    row = "27,219,103,317,104\n"
    changed = ws.insert_conditions(code, code, conditions("27,219,103,79,1,104"))
    with pytest.raises(ValueError, match="message call"):
        ws.insert_choices(code, changed, choices(row))
    with pytest.raises(ValueError, match="0x886"):
        ws.insert_choices(condition_code(), condition_code(), choices(row))
    with pytest.raises(ValueError, match="16-bit"):
        ws.insert_choices(code, code, choices(row * 1366))
    with pytest.raises(ValueError, match="header"):
        ws.insert_choices(code, code, conditions(row))
    added = ws.insert_choices(code, code, choices("27,219,103,317,149"), added={149})
    assert ws.instructions(added)[len(code) + 41].value == 149


def test_condition_conflicts():
    code = condition_code()
    row = "27,219,103,79,1,104"
    conflict = ws.insert_writes(code, code, messages("27,219,103,79,1"), messages=True)
    with pytest.raises(ValueError, match="message call"):
        ws.insert_conditions(code, conflict, conditions(row))
    with pytest.raises(ValueError, match="same speaker"):
        ws.insert_conditions(code, code[:0x21] + b"\xca" + code[0x22:], conditions(row))
    with pytest.raises(ValueError, match="0x901"):
        ws.insert_conditions(code, code[:-32] + b"\x53" + code[-31:], conditions(row))
    with pytest.raises(ValueError, match="16-bit"):
        ws.insert_conditions(code, code, conditions((row + "\n") * 2048))
    with pytest.raises(ValueError, match="header"):
        ws.insert_conditions(code, code, messages(row))


@pytest.mark.parametrize("speaker", [1, 0x80C9])
def test_new_line_rejects_special_speakers(speaker):
    code = bytearray(condition_code())
    struct.pack_into("<H", code, 0x11, speaker)
    with pytest.raises(ValueError, match="same speaker"):
        ws.insert_conditions(bytes(code), bytes(code), conditions(f"27,{speaker},103,0,1,149"), added={149})


@pytest.mark.parametrize("group,first", [("hom01", 149), ("crs01", 278), ("bik01", 45)])
def test_condition_on_new_line(tmp_path, group, first):
    code = condition_code()
    source = tmp_path / f"{group}.lzws"
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, SCRIPT.data).pack())
    folder, output = tmp_path / "edit", tmp_path / "out"
    ws.export(source, folder)
    table = folder / "message_if.csv"
    extra = tmp_path / f"{group}_extra.csv"
    extra.write_text(f"id,j,e,g,f,i,s,k\n{first},A,B,C,D,E,F,G\n", encoding="utf-8")
    table.write_text(conditions(f"27,219,103,79,1,{first}").getvalue(), encoding="utf-8")
    with pytest.raises(ValueError, match="same speaker"):
        ws.build(source, folder, output)
    ws.build(source, folder, output, extra=extra)
    assert ws.instructions(ws.parse(output.read_bytes()).code)[len(code) + 19].value == first
    table.write_text(conditions(f"27,219,103,79,1,{first + 1}").getvalue(), encoding="utf-8")
    with pytest.raises(ValueError, match="same speaker"):
        ws.build(source, folder, output, extra=extra)
    other = "crs01" if group == "hom01" else "hom01"
    with pytest.raises(ValueError, match="does not match dialogue group"):
        ws.build(source, folder, output, extra=tmp_path / f"{other}_extra.csv")
    with pytest.raises(ValueError, match="requires hom01"):
        ws.build(source.rename(tmp_path / "other.lzws"), folder, output, extra=extra)


def campaign_template():
    code = bytearray(b"\xc3" * 0x3A48)
    data = bytearray(0x2300)
    for ip, address, path, key, row in ((0x3A34, 0x2284, 0x3FD2, 3, 85), (0x3A3D, 0x22C0, 0x3FE0, 4, 86)):
        struct.pack_into("<BHBHBh", code, ip, 0xB8, address, 0xBB, path, 0xE9, 0x203C - ip - 9)
        struct.pack_into("<3H", data, address - 8, key, 0, row)
    return ws.Script(b"src\\duel01.ws", 0, bytes(code), bytes(data))


def bike_template():
    base = campaign_template()
    code = bytearray(base.code.ljust(0x3C38, b"\xc3"))
    data = bytearray(base.data.ljust(0x2B30, b"\0"))
    for i, row in enumerate((47, 27, 28)):
        ip, address = 0x3C1A + 9 * i, 0x2A7C + 60 * i
        struct.pack_into("<BHBHBh", code, ip, 0xB8, address, 0xBB, 0x42D8 + 14 * i, 0xE9, 0x203C - ip - 9)
        struct.pack_into("<3H", data, address - 8, 37 + i, 0, row)
        struct.pack_into("<7H", data, address - 8 + 0x2E, 12 + i, *range(4010, 4016))
    return ws.Script(base.source, 0, bytes(code), bytes(data))


def test_bike_and_campaign_opponents_are_independent(tmp_path):
    script = bike_template()
    source, folder, output = tmp_path / "duel01.lzws", tmp_path / "edit", tmp_path / "out"
    source.write_bytes(script.pack())
    ws.export(source, folder)
    table = folder / "bik01_duels.csv"
    header = "event,opponent\n"
    assert table.read_text() == "event,opponent,after_win\n780,Richard,memory\n790,Globe,memory\n800,Lagoon Noula,memory\n"
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, table)
    # Older two-column tables still edit only the opponent.
    table.write_text(header + "800,Globe\n780,Lagoon Noula\n790,Richard\n")
    (folder / "campaign_duels.csv").write_text(header + "10,Nico\n20,Nico\n")
    ws.build(source, folder, output)
    expected = bytearray(script.data)
    expected[0x2280] = 86
    expected[0x2A78], expected[0x2AB4], expected[0x2AF0] = 28, 47, 27
    assert ws.parse(output.read_bytes()).data == expected
    table.unlink()
    ws.build(source, folder, output)
    assert ws.parse(output.read_bytes()).data == script.data[:0x2280] + b"\x56" + script.data[0x2281:]


@pytest.mark.parametrize("rows", ["780,Globe\n790,Globe\n", "780,Richard\n780,Globe\n",
                                  "780,West\n", "10,Globe\n", "780,47\n"])
def test_bike_rejects_bad_rows(rows):
    script = bike_template()
    with pytest.raises(ValueError, match="bik01_duels.csv"):
        ws.build_campaign_duels(script, script.code, script.data, io.StringIO("event,opponent\n" + rows), ws.BIK01)


@pytest.mark.parametrize("event, selector", [(780, 0x2AA2), (790, 0x2ADE), (800, 0x2B1A)])
def test_bike_route_belongs_to_the_invitation(event, selector):
    script = bike_template()
    rows = ["event,opponent,after_win"]
    for key in (780, 790, 800):
        rows.append(f"{key},Globe,{'shop' if key == event else 'memory'}")
    edited = ws.build_campaign_duels(script, script.code, script.data, io.StringIO("\n".join(rows)), ws.BIK01)
    expected = bytearray(script.data)
    expected[0x2A78] = expected[0x2AF0] = 27
    expected[selector] = 0
    assert edited == expected


def test_bike_rejects_invalid_routes():
    script = bike_template()
    header = "event,opponent,after_win\n"
    for row in ("780,Richard", "780,Richard,other", "780,Richard,memory,shop"):
        with pytest.raises(ValueError, match="bik01_duels.csv line 2"):
            ws.build_campaign_duels(script, script.code, script.data, io.StringIO(header + row), ws.BIK01)
    with pytest.raises(ValueError, match="header"):
        ws.build_campaign_duels(script, script.code, script.data, io.StringIO(header))
    rows = "780,Richard\n790,Globe\n800,Lagoon Noula\n"
    for offset, error in ((0x2AA2, "conflicting memory"), (0x2AA4, "disabled memory")):
        data = bytearray(script.data)
        struct.pack_into("<H", data, offset, 0xFFFF)
        table = io.StringIO(header + "780,Richard,memory\n")
        with pytest.raises(ValueError, match=error):
            ws.build_campaign_duels(script, script.code, data, table, ws.BIK01)
        legacy = io.StringIO("event,opponent\n" + rows)
        assert ws.build_campaign_duels(script, script.code, data, legacy, ws.BIK01) == data


def test_bike_reexport_preserves_nonstandard_selectors(tmp_path):
    script = bike_template()
    source, folder, output = tmp_path / "duel01.lzws", tmp_path / "edit", tmp_path / "out"
    data = bytearray(script.data)
    data[0x2AA2] = 0
    source.write_bytes(ws.Script(script.source, 0, script.code, bytes(data)).pack())
    ws.export(source, folder)
    table = folder / "bik01_duels.csv"
    assert table.read_text().splitlines()[0] == "event,opponent"
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    table.write_text("event,opponent,after_win\n780,Richard,memory\n")
    with pytest.raises(ValueError, match="unexpected memory"):
        ws.build(source, folder, output)


def test_bike_rejects_conflicting_inputs():
    script = bike_template()
    table = io.StringIO("event,opponent\n780,Globe\n790,Globe\n800,Lagoon Noula\n")
    code, data = bytearray(script.code), bytearray(script.data)
    code[0x3C1E] ^= 1
    data[0x2A78] = 27
    with pytest.raises(ValueError, match="calls differ"):
        ws.build_campaign_duels(script, code, script.data, table, ws.BIK01)
    with pytest.raises(ValueError, match="conflicting campaign"):
        ws.build_campaign_duels(script, script.code, data, table, ws.BIK01)


def test_campaign_edits_only_the_chosen_opponent(tmp_path):
    script = campaign_template()
    source, folder, output = tmp_path / "duel01.lzws", tmp_path / "edit", tmp_path / "out"
    source.write_bytes(script.pack())
    ws.export(source, folder)
    table = folder / "campaign_duels.csv"
    header = "event,opponent\n"
    assert table.read_text() == header + "10,West\n20,Nico\n"
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    for name, pos, row in (("Nico", 0x2280, 86), ("West", 0x22BC, 85)):
        table.write_text(header + f"20,{name}\n10,{name}\n")
        ws.build(source, folder, output)
        expected = bytearray(script.data)
        struct.pack_into("<H", expected, pos, row)
        assert ws.parse(output.read_bytes()).data == expected
    table.unlink()
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()


@pytest.mark.parametrize("rows", ["10,Nico\n", "10,West\n10,Nico\n", "30,Nico\n", "10,220\n", "20,West,10\n"])
def test_campaign_rejects_bad_rows(rows):
    script = campaign_template()
    with pytest.raises(ValueError, match="campaign_duels.csv"):
        ws.build_campaign_duels(script, script.code, script.data, io.StringIO("event,opponent\n" + rows))


def test_campaign_rejects_conflicting_inputs():
    script = campaign_template()
    stream = io.StringIO("event,opponent\n10,Nico\n20,Nico\n")
    code, data = bytearray(script.code), bytearray(script.data)
    code[0x3A35] ^= 1
    data[0x2280] = 86
    with pytest.raises(ValueError, match="calls differ"):
        ws.build_campaign_duels(script, code, script.data, stream)
    with pytest.raises(ValueError, match="conflicting campaign"):
        ws.build_campaign_duels(script, script.code, data, stream)


def shop_template():
    code = bytearray(b"\xc3" * 0x3C28)
    data = bytearray(0x2A90)
    for ip, address, selector in ((0x3C08, 0x2A04, 10), (0x3C11, 0x2A40, 11)):
        struct.pack_into("<BH", code, ip, 0xB8, address)
        struct.pack_into("<7H", data, address - 8 + 0x2E, selector, *range(4010, 4016))
    return ws.Script(b"src\\duel01.ws", 0, bytes(code), bytes(data))


def test_shop_routes_export_and_rebuild(tmp_path):
    source = tmp_path / "duel01.lzws"
    source.write_bytes(shop_template().pack())
    folder = tmp_path / "script"
    output = tmp_path / "output" / source.name
    ws.export(source, folder)
    table = folder / "shop_duels.csv"
    header, narumi, salida = table.read_text().splitlines()
    assert header == "event,opponent,after_win,first_turn,shuffle_seed"
    assert narumi == "760,Narumi,memory,default,0"
    assert salida == "770,Salida Noula,memory,default,0"
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    # Existing three-column exports remain valid.
    header = "event,opponent,after_win"
    for first, second in (("shop", "memory"), ("memory", "shop"), ("shop", "shop")):
        table.write_text(f"{header}\n770,Salida Noula,{second}\n760,Narumi,{first}\n")
        ws.build(source, folder, output)
        expected = bytearray(shop_template().data)
        if first == "shop":
            expected[0x2A2A] = 0
        if second == "shop":
            expected[0x2A66] = 0
        assert ws.parse(output.read_bytes()).data == expected
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, table)
    table.unlink()
    ws.build(source, folder, output)
    assert output.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("rows", [
    "760,Narumi,shop",
    "760,Narumi,shop\n760,Narumi,memory",
    "760,Narumi,memory\n770,Salida Noula,off",
    "760,Narumi,memory\n770,Narumi,shop",
    "760,Narumi,memory\n771,Salida Noula,shop",
])
def test_shop_rejects_bad_rows(rows):
    script = shop_template()
    with pytest.raises(ValueError, match="shop"):
        ws.build_shop_duels(script, script.code, script.data, io.StringIO("event,opponent,after_win\n" + rows))


def test_shop_opening_preserves_the_other_opponent_and_legacy_edits():
    script = shop_template()
    data = bytearray(script.data)
    struct.pack_into("<3H", data, 0x29FC + 0x12, 7, 42, 0)
    struct.pack_into("<3H", data, 0x2A38 + 0x12, 5, 43, 0)
    script = ws.Script(script.source, 0, script.code, bytes(data))
    header = ",".join(ws.SHOP_FIELDS) + "\n"
    rows = "760,Narumi,memory,opponent,48\n770,Salida Noula,memory,default,0\n"
    edited = ws.build_shop_duels(script, script.code, data, io.StringIO(header + rows))
    expected = data.copy()
    struct.pack_into("<3H", expected, 0x29FC + 0x12, 1, 42, 48)
    assert edited == expected
    rows = "770,Salida Noula,shop,player,65535\n760,Narumi,memory,default,0\n"
    expected = data.copy()
    struct.pack_into("<3H", expected, 0x2A38 + 0x12, 0, 43, 65535)
    expected[0x2A66] = 0
    assert ws.build_shop_duels(script, script.code, data, io.StringIO(header + rows)) == expected
    legacy = "event,opponent,after_win\n760,Narumi,memory\n770,Salida Noula,memory\n"
    assert ws.build_shop_duels(script, script.code, edited, io.StringIO(legacy)) == edited
    with pytest.raises(ValueError, match="conflicting opening"):
        ws.build_shop_duels(script, script.code, edited, io.StringIO(header + rows))


@pytest.mark.parametrize("opening", ["", "opponent", "other,1", "player,-1", "player,65536", "default,1.5"])
def test_shop_rejects_bad_opening(opening):
    script = shop_template()
    rows = ",".join(ws.SHOP_FIELDS) + f"\n760,Narumi,memory,{opening}\n770,Salida Noula,memory,default,0\n"
    with pytest.raises(ValueError, match="shop_duels.csv line 2"):
        ws.build_shop_duels(script, script.code, script.data, io.StringIO(rows))


def test_shop_rejects_conflicting_edits():
    script = shop_template()
    rows = "event,opponent,after_win\n760,Narumi,memory\n770,Salida Noula,shop\n"
    code = bytearray(script.code)
    code[0x3C12] ^= 1
    with pytest.raises(ValueError, match="calls"):
        ws.build_shop_duels(script, code, script.data, io.StringIO(rows))
    for offset, value, reason in ((0x2A2C, 0xFFFF, "key"), (0x2A66, 10, "selector")):
        data = bytearray(script.data)
        struct.pack_into("<H", data, offset, value)
        with pytest.raises(ValueError, match=reason):
            ws.build_shop_duels(script, script.code, data, io.StringIO(rows))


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
    writes_csv = folder / "before_wait.csv"
    assert writes_csv.read_bytes() == b"call,variable,value\n"
    for path in (source, table, data, writes_csv):
        with pytest.raises(ValueError, match="overwrite"):
            ws.build(source, folder, path)
    writes_csv.unlink()  # Existing exports have no insertion table.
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


PATH_DATA = b"\xffdata/Foo_1.ws\0data/Foo_1.ws\0\x01data/UI\0\xfe"
PATH_ROWS = [
    ["0x0001", "13", "data/Foo_1.ws", ""],
    ["0x000f", "13", "data/Foo_1.ws", ""],
    ["0x001e", "7", "data/UI", ""],
]


def path_table(rows):
    stream = io.StringIO()
    csv.writer(stream).writerows(
        [["offset", "capacity", "original", "replacement"], *rows]
    )
    stream.seek(0)
    return stream


def background_script(pointers=(10, 16, 10), data=b"bg00\0\0bg73\0"):
    code = bytearray(b"\x90" * 0x16AA)
    code[0x1686:0x16A0] = bytes.fromhex("5299a30e0089161000 c7060a000004 c7060c000000 a10e015ac3")
    for pos, pointer in enumerate(pointers):
        start = pos * 6
        struct.pack_into("<BHBH", code, start, 0xB8, pointer, 0xE8, 0x1686 - start - 6)
    return ws.Script(SCRIPT.source, 0, bytes(code), data)


def test_literal_background_sources(tmp_path):
    source = tmp_path / "input.lzws"
    script = background_script()
    source.write_bytes(script.pack())
    assert ws.background_calls(script) == [
        ws.BackgroundCall(3, 0, b"bg00"),
        ws.BackgroundCall(9, 6, b"bg73"),
        ws.BackgroundCall(15, 0, b"bg00"),
    ]
    folder = tmp_path / "edits"
    ws.export(source, folder)
    table = folder / "backgrounds.csv"
    output = tmp_path / "out.lzws"
    original = table.read_bytes()
    assert original == b"offset,capacity,original,replacement\n0x0000,4,bg00,\n0x0006,4,bg73,\n"
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    table.write_bytes(original.replace(b"bg73,", b"bg73,bg2"))
    ws.build(source, folder, output)
    edited = ws.parse(output.read_bytes())
    assert edited.code == script.code
    assert edited.data == b"bg00\0\0bg2\0\0"
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, table)
    with pytest.raises(ValueError, match="overwrite"):
        ws.export(source, folder, backgrounds_only=True)
    table.unlink()
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    ws.export(source, folder, backgrounds_only=True)
    assert table.read_bytes() == original


@pytest.mark.parametrize("pointer", [0, 9, 21, 0x8000, 0xFFFF])
def test_invalid_background_pointer(pointer):
    with pytest.raises(ValueError, match="background pointer"):
        ws.background_calls(background_script((pointer,)))


def test_only_literal_calls_with_the_right_wrapper():
    script = background_script()
    for change in (0x1686, 0x1694):
        code = bytearray(script.code)
        code[change] ^= 1
        assert ws.background_calls(ws.Script(SCRIPT.source, 0, bytes(code), script.data)) == []
    # The table lookup in std04 has a different instruction before the call.
    indexed = b"\x8b\x07\x90" + script.code[3:]
    assert len(ws.background_calls(ws.Script(SCRIPT.source, 0, indexed, script.data))) == 2
    with pytest.raises(ValueError, match="overlapping"):
        ws.background_stems(background_script((10, 11)))
    with pytest.raises(ValueError, match="invalid background stem"):
        ws.background_calls(background_script((10,), b"bg73"))


@pytest.mark.parametrize("replacement", ["bg000", "bg.1", "a/b", "b g", "B\0", "é", "../a"])
def test_invalid_background_name(replacement):
    script = background_script((10,))
    rows = [["0x0", 4, "bg00", replacement]]
    with pytest.raises(ValueError, match="backgrounds.csv line"):
        ws.build_paths(script.data, script.data, path_table(rows), backgrounds=script)


def test_background_conflicts():
    script = background_script((10,))
    rows = [["0x0", 4, "bg00", "bg73"]]
    with pytest.raises(ValueError, match="conflicting data.bin"):
        ws.build_paths(script.data, b"bg72" + script.data[4:], path_table(rows), backgrounds=script)
    with pytest.raises(ValueError, match="duplicate"):
        ws.build_paths(script.data, script.data, path_table(rows * 2), backgrounds=script)
    with pytest.raises(ValueError, match="missing path"):
        ws.build_paths(script.data, script.data, path_table([]), backgrounds=script)


def test_resource_paths_include_duplicates_and_binary_neighbors():
    stream = io.StringIO()
    ws.export_paths(PATH_DATA, stream)
    assert stream.getvalue() == path_table(PATH_ROWS).getvalue().replace("\r\n", "\n")
    assert ws.resource_paths(b"data/A\0data/a.nsbmd\0data/no_nul") == {
        0: b"data/A",
        7: b"data/a.nsbmd",
    }
    assert (
        ws.build_paths(PATH_DATA, PATH_DATA, path_table(reversed(PATH_ROWS)))
        == PATH_DATA
    )


def test_shorter_path_preserves_offsets_and_unrelated_binary_edits():
    rows = [r.copy() for r in PATH_ROWS]
    rows[1][3] = "data/B.ws"
    rows[2][3] = "data/XY"
    binary = b"\x99" + PATH_DATA[1:]
    expected = b"\x99data/Foo_1.ws\0data/B.ws" + bytes(5) + b"\x01data/XY\0\xfe"
    assert ws.build_paths(PATH_DATA, binary, path_table(reversed(rows))) == expected
    assert ws.build_paths(PATH_DATA, expected, path_table(rows)) == expected
    assert ws.build_paths(PATH_DATA, expected, path_table(PATH_ROWS)) == expected


@pytest.mark.parametrize(
    "column,value",
    [
        (0, "0x2"),
        (0, "0xf"),
        (0, "-1"),
        (1, "14"),
        (2, "data/foo_1.ws"),
        (3, "data/longer.ws"),
        (3, "data/a"),
        (3, "data/a.WS"),
        (3, "data/a.txt"),
        (3, "data/.ws"),
        (3, "data/../a.ws"),
        (3, "data/a/b.ws"),
        (3, "Data/a.ws"),
        (3, "data/ä.ws"),
        (3, "data/a\0.ws"),
        (3, "data/a\n.ws"),
    ],
)
def test_bad_path_edits(column, value):
    rows = [r.copy() for r in PATH_ROWS]
    rows[0][column] = value
    with pytest.raises(ValueError, match="paths.csv line"):
        ws.build_paths(PATH_DATA, PATH_DATA, path_table(rows))


def test_check_paths_csv_structure():
    with pytest.raises(ValueError, match="CSV header"):
        ws.build_paths(PATH_DATA, PATH_DATA, io.StringIO("invalid\n"))
    with pytest.raises(ValueError, match="four columns"):
        ws.build_paths(PATH_DATA, PATH_DATA, path_table([["0"]]))
    with pytest.raises(ValueError, match="missing path"):
        ws.build_paths(PATH_DATA, PATH_DATA, path_table(PATH_ROWS[1:]))
    with pytest.raises(ValueError, match="expected .* bytes"):
        ws.build_paths(PATH_DATA, b"", path_table(PATH_ROWS))
    assert ws.build_paths(b"abc", b"xyz", path_table([])) == b"xyz"


@pytest.mark.parametrize("offset", [1, 14])
def test_conflicting_binary_change_including_terminator(offset):
    data = bytearray(PATH_DATA)
    data[offset] ^= 1
    rows = [r.copy() for r in PATH_ROWS]
    rows[0][3] = "data/ABC.ws"
    with pytest.raises(ValueError, match="conflicting data.bin"):
        ws.build_paths(PATH_DATA, bytes(data), path_table(rows))


def test_add_paths_to_existing_subset_and_rebuild(tmp_path):
    root = tmp_path / "original"
    root.mkdir()
    source = root / "test.lzws"
    script = ws.Script(SCRIPT.source, 0, CODE, PATH_DATA)
    source.write_bytes(script.pack())
    (root / "other.lzws").write_bytes(script.pack())
    edits = tmp_path / "edits"
    folder = edits / source.name
    folder.mkdir(parents=True)
    with pytest.raises(ValueError, match="missing code.csv or data.bin"):
        ws.export(root, edits, paths_only=True)
    code_path = folder / "code.csv"
    data = folder / "data.bin"
    paths = folder / "paths.csv"
    rows = [r.copy() for r in ROWS]
    rows[0][2] = "0x7777"
    listing_text = listing(rows).getvalue()
    code_path.write_text(listing_text, encoding="utf-8", newline="")
    binary = b"\x99" + PATH_DATA[1:]
    data.write_bytes(binary)
    output = tmp_path / "result.lzws"
    ws.build(source, folder, output)
    assert ws.parse(output.read_bytes()).data == binary
    ws.export(root, edits, paths_only=True)
    assert not (edits / "other.lzws").exists()
    assert paths.is_file()
    changes = [r.copy() for r in PATH_ROWS]
    changes[2][3] = "data/B"
    paths.write_text(path_table(changes).getvalue(), encoding="utf-8-sig", newline="")
    with pytest.raises(ValueError, match="overwrite"):
        ws.export(root, edits, paths_only=True)
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, paths)
    ws.build(source, folder, output)
    result = ws.parse(output.read_bytes())
    assert result.code[1:3] == b"\x77\x77"
    assert result.data == binary.replace(b"data/UI", b"data/B\0")
    assert (
        data.read_bytes() == binary and code_path.read_bytes() == listing_text.encode()
    )


@pytest.fixture
def prize_ids(tmp_path):
    ids = tmp_path / "card_intid.bin"
    table = bytearray((card_prop.CID_END - card_prop.CID_FIRST) * 2)
    for index in range(1, card_prop.RECORD_COUNT):
        struct.pack_into("<H", table, 2 * (index - 1), index)
    ids.write_bytes(table)
    return ids


def all_boards():
    bikes = bike_template()
    shop = shop_template()
    code, data = bytearray(bikes.code), bytearray(bikes.data)
    code[0x3C08:0x3C1A] = shop.code[0x3C08:0x3C1A]
    data[0x29FC:0x2A74] = shop.data[0x29FC:0x2A74]
    return ws.Script(bikes.source, 0, bytes(code), bytes(data))


def test_bike_prizes_and_legacy_tables(tmp_path, prize_ids):
    script = all_boards()
    source, folder, output = tmp_path / "duel01.lzws", tmp_path / "script", tmp_path / "out"
    source.write_bytes(script.pack())
    ws.export(source, folder)
    table = folder / "memory_prizes.csv"
    header, *rows = table.read_text().splitlines()
    assert [row.split(",")[:2] for row in rows] == [
        ["760", "Narumi"], ["770", "Salida Noula"], ["780", "Richard"], ["790", "Globe"], ["800", "Lagoon Noula"],
    ]
    ws.build(source, folder, output, card_ids=prize_ids)
    assert source.read_bytes() == output.read_bytes()
    table.write_text("\n".join([header, *rows[:2]]))
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()

    # Prizes still belong to Richard's invitation when Globe takes his place.
    routes = folder / "bik01_duels.csv"
    routes.write_text(routes.read_text().replace("780,Richard", "780,Globe"))
    rows[2] = rows[2].replace("4013", "4007")
    table.write_text("\n".join([header, *reversed(rows)]))
    with pytest.raises(ValueError, match="require --card-ids"):
        ws.build(source, folder, output)
    ws.build(source, folder, output, card_ids=prize_ids)
    expected = bytearray(script.data)
    expected[0x2A78] = 27
    struct.pack_into("<H", expected, 0x2AAA, 4007)
    assert ws.parse(output.read_bytes()).data == expected

    for bad, reason in ((rows[:-1], "missing"), (rows + rows[2:3], "duplicate"),
                        ([row.replace("Richard", "Globe") for row in rows], "changed shop"),
                        ([row.replace("4007", "4010") for row in rows], "distinct")):
        table.write_text("\n".join([header, *bad]))
        with pytest.raises(ValueError, match=reason):
            ws.build(source, folder, output, card_ids=prize_ids)


def test_bike_prize_conflicts(prize_ids):
    script = all_boards()
    text = ",".join(ws.PRIZE_FIELDS) + "\n780,Richard,4010,4011,4012,4007,4014,4015\n"
    code, data = bytearray(script.code), bytearray(script.data)
    code[0x3C1B] ^= 1
    data[0x2AAA] ^= 1
    with pytest.raises(ValueError, match="calls differ"):
        ws.build_memory_prizes(script, code, script.data, io.StringIO(text), prize_ids)
    with pytest.raises(ValueError, match="conflicting"):
        ws.build_memory_prizes(script, script.code, data, io.StringIO(text), prize_ids)


def test_memory_prizes_edit_and_roundtrip(tmp_path, prize_ids):
    source = tmp_path / "duel01.lzws"
    source.write_bytes(shop_template().pack())
    folder = tmp_path / "script"
    output = tmp_path / "output" / source.name
    ws.export(source, folder)
    table = folder / "memory_prizes.csv"
    header, narumi, salida = table.read_text().splitlines()
    assert header == "event,opponent,first,middle_1,middle_2,pool_1,pool_2,pool_3"
    assert narumi == "760,Narumi,4010,4011,4012,4013,4014,4015"
    assert salida == "770,Salida Noula,4010,4011,4012,4013,4014,4015"
    ws.build(source, folder, output, card_ids=prize_ids)
    assert source.read_bytes() == output.read_bytes()
    table.write_text(f"{header}\n{salida.replace('4013', '4007')}\n{narumi}\n")
    with pytest.raises(ValueError, match="require --card-ids"):
        ws.build(source, folder, output)
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, prize_ids, card_ids=prize_ids)
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, table, card_ids=prize_ids)
    routes = folder / "shop_duels.csv"
    routes.write_text(routes.read_text().replace("Narumi,memory", "Narumi,shop"))
    ws.build(source, folder, output, card_ids=prize_ids)
    expected = bytearray(shop_template().data)
    struct.pack_into("<H", expected, 0x2A6E, 4007)
    expected[0x2A2A] = 0
    assert ws.parse(output.read_bytes()).data == expected
    table.unlink()
    routes.unlink()
    ws.build(source, folder, output)
    assert output.read_bytes() == source.read_bytes()


@pytest.mark.parametrize("bad", [0, -1, 65535, 65536, 0xD48, 0xDAC, 0xF40, 0xF87, 8100, 4012, "card"])
def test_bad_prize_cid(prize_ids, bad):
    script = shop_template()
    rows = f"760,Narumi,4010,4011,4012,{bad},4014,4015\n"
    with pytest.raises(ValueError, match="memory_prizes.csv line 2"):
        ws.build_memory_prizes(script, script.code, script.data,
                               io.StringIO(",".join(ws.PRIZE_FIELDS) + "\n" + rows), prize_ids)


def test_prize_conflicts(prize_ids):
    script = shop_template()
    header = ",".join(ws.PRIZE_FIELDS) + "\n"
    row = "760,Narumi,4010,4011,4012,4013,4014,4015\n"
    for text, reason in (("bad", "header"), (header + row, "missing"), (header + row * 2, "duplicate"),
                         (header + row.replace("Narumi", "other"), "opponent"),
                         (header + row.replace(",4012", ""), "six distinct")):
        with pytest.raises(ValueError, match=reason):
            ws.build_memory_prizes(script, script.code, script.data, io.StringIO(text), prize_ids)
    data = bytearray(script.data)
    data[0x2A2C] ^= 1
    with pytest.raises(ValueError, match="conflicting"):
        ws.build_memory_prizes(script, script.code, data, io.StringIO(header + row), prize_ids)
    code = bytearray(script.code)
    code[0x3C12] ^= 1
    with pytest.raises(ValueError, match="calls"):
        ws.build_memory_prizes(script, code, script.data, io.StringIO(header + row), prize_ids)


def unlock_template():
    """Seven calls share a wait, a variable test and a conditional write."""
    code = bytearray(b"\x90" * 0x48BB)

    def call(pos, target):
        struct.pack_into("<Bh", code, pos, 0xE8, target - pos - 3)

    code[0x34E3:0x34E5] = b"\x51\x52"
    for pos, value in ((0x34E5, 90), (0x34EB, 0x2C0F), (0x34F5, 0x29E8), (0x34FE, 0x27D8)):
        struct.pack_into("<BH", code, pos, 0xB8, value)
    call(0x34E8, 0x1F39)
    call(0x34EE, 0x1D65)
    code[0x34F1:0x34F5] = b"\x85\xc0\x74\x09"
    struct.pack_into("<BH", code, 0x34F8, 0xBB, 1)
    call(0x34FB, 0x1D41)
    call(0x3501, 0x1D65)
    for pos in (0x4821, 0x483B, 0x4854, 0x486D, 0x4886, 0x489F, 0x48B8):
        call(pos, 0x34E3)
    return bytes(code)


def test_pickup_unlock_roundtrip(tmp_path):
    source, folder, output = tmp_path / "test.lzws", tmp_path / "edit", tmp_path / "out"
    code = unlock_template()
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, b"").pack())
    ws.export(source, folder)
    table = folder / "pickup_unlock.csv"
    header = "require_flag,set_flag\n"
    assert table.read_text() == header + "flag_2c0f,flag_29e8\n"
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    table.write_text(header + "flag_27e0,flag_29e8\n")
    ws.build(source, folder, output)
    assert ws.parse(output.read_bytes()).code == code[:0x34EC] + b"\xe0\x27" + code[0x34EE:]
    with pytest.raises(ValueError, match="overwrite"):
        ws.build(source, folder, table)
    table.unlink()
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()


@pytest.mark.parametrize("row", [
    "", "flag_29e8,flag_29e8", "flag_27e0,flag_2c0f", "flag_2c0f", "flag_27e0,flag_29e8,extra",
    "flag_2c0f,flag_29e8\nflag_27e0,flag_29e8",
])
def test_bad_pickup_unlock(row):
    with pytest.raises(ValueError, match="pickup_unlock.csv"):
        ws.pickup_requirement(io.StringIO("require_flag,set_flag\n" + row))
    with pytest.raises(ValueError, match="pickup_unlock.csv"):
        ws.pickup_requirement(io.StringIO("wrong,set_flag\n" + row))


def test_pickup_unlock_guards_and_conflict(tmp_path):
    code = unlock_template()
    original = ws.instructions(code)
    for pos in (0x34F3, 0x34FB, 0x48B8):
        changed = original.copy()
        del changed[pos]
        assert not ws.has_pickup_unlock(changed)
    rows = [ins.row() for ins in original.values()]
    next(row for row in rows if row[0] == "0x34eb")[2] = "0x27e0"
    with pytest.raises(ValueError, match="conflicting DP unlock"):
        ws.build_code(code, listing(rows), unlock=tmp_path / "pickup_unlock.csv")
    with pytest.raises(ValueError, match="no recognized DP update"):
        ws.build_code(CODE, listing(ROWS), unlock=tmp_path / "pickup_unlock.csv")


def pickup_template():
    """Only the operands and branch sites needed by the pickup editor."""
    code = bytearray(b"\x90" * 0x3500)

    def call(pos, target):
        struct.pack_into("<Bh", code, pos, 0xE8, target - pos - 3)

    call(0x3500 - 4, 0x33E6)
    struct.pack_into("<BH", code, 0x3486, 0xB8, 0x29E8)
    call(0x3489, 0x1D65)
    code[0x348E:0x3490] = b"\x75\x1f"
    code[0x34AD:0x34AF] = b"\xeb\x1d"
    for pos, low, span in ((0x3490, 30, 21), (0x34AF, 50, 51)):
        struct.pack_into("<BH", code, pos, 0xB8, span)
        call(pos + 3, 0x33DA)
        struct.pack_into("<BH", code, pos + 12, 0x05, low)
        call(pos + 18, 0x18CF)
        struct.pack_into("<BBB", code, pos + 21, 0x83, 0xC1, low)
        call(pos + 26, 0x1B15)
    return bytes(code)


def test_pickup_dp_roundtrip_and_two_ranges(tmp_path):
    source, folder, output = tmp_path / "test.lzws", tmp_path / "edit", tmp_path / "out"
    code = pickup_template()
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, b"").pack())
    ws.export(source, folder)
    table = folder / "pickup_dp.csv"
    header = "flag_29e8,minimum_dp,maximum_dp\n"
    assert table.read_text() == header + "0,30,50\n1,50,100\n"
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()
    table.write_text(header + "1,127,9999\n0,1,1\n")
    ws.build(source, folder, output)
    expected = bytearray(code)
    for pos, low, span in ((0x3490, 1, 1), (0x34AF, 127, 9873)):
        struct.pack_into("<H", expected, pos + 1, span)
        struct.pack_into("<H", expected, pos + 13, low)
        expected[pos + 23] = low
    assert ws.parse(output.read_bytes()).code == expected
    table.unlink()
    ws.build(source, folder, output)
    assert source.read_bytes() == output.read_bytes()


@pytest.mark.parametrize("rows", [
    "0,128,200\n1,50,100", "0,30,29\n1,50,100", "0,0,20\n1,50,100", "0,30,50\n1,50,10000",
    "0,30,50\n0,50,100", "2,30,50\n1,50,100", "0,30,50", "0,30,50\n1,abc,100",
])
def test_bad_pickup_dp(rows):
    code = pickup_template()
    with pytest.raises(ValueError, match="pickup_dp.csv"):
        ws.build_pickup_dp(code, io.StringIO("flag_29e8,minimum_dp,maximum_dp\n" + rows))


def test_pickup_dp_milestone(tmp_path):
    source, folder, output = tmp_path / "test.lzws", tmp_path / "edit", tmp_path / "out"
    code = pickup_template()
    source.write_bytes(ws.Script(SCRIPT.source, 0, code, b"").pack())
    ws.export(source, folder)
    table = folder / "pickup_dp.csv"
    table.write_text(table.read_text().replace("flag_29e8", "flag_27e0"))
    ws.build(source, folder, output)
    assert ws.parse(output.read_bytes()).code == code[:0x3487] + b"\xe0\x27" + code[0x3489:]
    for header in ("flag_4f18", "flag_2c0f", ""):
        table.write_text(f"{header},minimum_dp,maximum_dp\n0,30,50\n1,50,100\n")
        with pytest.raises(ValueError, match="pickup_dp.csv"):
            ws.build(source, folder, output)


def test_pickup_dp_guard_and_conflict(tmp_path):
    code = pickup_template()
    changed = bytearray(code)
    changed[0x34A7] = 60
    assert not ws.has_pickup_dp(ws.instructions(changed))
    rows = [ins.row() for ins in ws.instructions(changed).values()]
    with pytest.raises(ValueError, match="conflicting"):
        ws.build_code(code, listing(rows), pickup=tmp_path / "pickup_dp.csv")
    assert not ws.has_pickup_dp(ws.instructions(code[:-4]))
