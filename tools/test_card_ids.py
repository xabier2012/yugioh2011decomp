"""Exercise the full BYYP CID range with synthetic words and property records."""

from io import StringIO

import card_ids as ids
import pac_inventory
import pytest
from card_prop import CID_END, CID_FIRST, PROPERTIES, RECORD_COUNT, build_table, export_csv


@pytest.fixture
def tables():
    words = [0] * (CID_END - CID_FIRST)
    props = bytearray(RECORD_COUNT * 8)
    for index in range(1, RECORD_COUNT):
        # Descending CIDs leave gaps at the beginning and exercise the last slot.
        cid = CID_END - index
        words[cid - CID_FIRST] = index | 0x8000
        PROPERTIES.record.pack_into(props, index * 8, cid)
    words[-1] = 1 | 0x4000
    words[-2] = 2
    PROPERTIES.record.pack_into(props, 8, CID_END - 1 | 13 << 33 | 2 << 46)
    PROPERTIES.record.pack_into(props, 16, CID_END - 2 | 14 << 33)
    return ids.TABLE.pack(*words), bytes(props)


def test_keys_and_flags(tmp_path, tables):
    words, props = tables
    binary = tmp_path / "card_intid.bin"
    binary.write_bytes(words)
    source = tmp_path / "ids.csv"
    ids.export(binary, source)
    with pytest.raises(FileExistsError):
        ids.export(binary, source)
    lines = source.read_text().splitlines()
    assert lines[1] == "0x0D48,0,0,0"
    assert lines[-1] == "0x24E8,1,1,0"
    assert lines[-2] == "0x24E7,2,0,0"
    assert lines[-3] == "0x24E6,3,0,1"
    assert ids.flag_differences(words, props) == []
    lines[1:] = reversed(lines[1:])
    source.write_bytes(("\ufeff" + "\r\n".join(lines)).encode())
    properties = tmp_path / "card_prop.bin"
    properties.write_bytes(props)
    out = tmp_path / "generated/card_intid.bin"
    ids.build(source, out, properties)
    assert out.read_bytes() == words
    for alias in (source, properties):
        with pytest.raises(ValueError, match="separate"):
            ids.build(source, alias, properties)
    lines[1] = "0x24E8,1,0,1"
    source.write_text("\n".join(lines))
    ids.build(source, out, properties)
    assert ids.TABLE.unpack(out.read_bytes())[-1] == 0x8001
    assert ids.flag_differences(out.read_bytes(), props) == ["0x24E8"]
    assert out.read_bytes()[:-2] == words[:-2]


def test_coordinated_remap(tables):
    words, props = tables
    values = list(ids.TABLE.unpack(words))
    values[-1], values[-2] = 2 | 0x4000, 1
    edited = ids.TABLE.pack(*values)
    with pytest.raises(ValueError, match="disagrees"):
        ids.validate(edited, props)
    stream = StringIO()
    export_csv(props, stream)
    lines = stream.getvalue().splitlines()
    with pytest.raises(ValueError, match="does not map"):
        build_table(StringIO(stream.getvalue()), edited)
    lines[1] = "2," + lines[1].split(",", 1)[1]
    lines[2] = "1," + lines[2].split(",", 1)[1]
    remapped = build_table(StringIO("\n".join(lines)), edited)
    assert ids.flag_differences(edited, remapped) == []
    assert remapped[8:24] == props[16:24] + props[8:16]


@pytest.mark.parametrize("line,reason", [
    ("0x0D47,0,0,0", "invalid or duplicate CID"),
    ("0x24E9,0,0,0", "invalid or duplicate CID"),
    ("0x0D49,0,0,0", "duplicate CID"),
    ("0x0D48,4306,0,0", "invalid internal ID"),
    ("0x0D48,-1,0,0", "invalid internal ID"),
    ("0x0D48,1,0,0", "duplicate ID"),
    ("0x0D48,0,1,0", "empty slot"),
    ("0x0D48,0,0,2", "flags must"),
    ("0x0D48,0,x,0", "flags must"),
    ("0x0D48,0,0", "four columns"),
])
def test_bad_row(tmp_path, tables, line, reason):
    binary = tmp_path / "input.bin"
    binary.write_bytes(tables[0])
    source = tmp_path / "ids.csv"
    ids.export(binary, source)
    source.write_text(source.read_text().replace("0x0D48,0,0,0", line))
    output = tmp_path / "output.bin"
    output.write_bytes(b"keep")
    with pytest.raises(ValueError, match=reason):
        ids.build(source, output)
    assert output.read_bytes() == b"keep"


def test_invalid_tables(tables):
    words, props = tables
    with pytest.raises(ValueError, match="size"):
        ids.validate(words[:-2])
    with pytest.raises(ValueError, match="card_prop.bin"):
        ids.validate(words, props[1:])
    with pytest.raises(ValueError, match="missing internal ID"):
        ids.validate(words[:-2] + bytes(2))
    with pytest.raises(ValueError, match="header"):
        ids.build_table(StringIO("cid,internal_id\n"))
    with pytest.raises(ValueError, match="6049 CIDs"):
        ids.build_table(StringIO(",".join(ids.COLUMNS) + "\n"))
    assert pac_inventory.editor("bin2", "card_intid.bin", ".bin", words) == "card-ids"
    assert pac_inventory.editor("bin", "card_intid.bin", ".bin", words) != "card-ids"
