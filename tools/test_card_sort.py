"""Synthetic BYYP card order permutations and editable CSV checks."""

import struct
from io import StringIO

import card_sort as sort
import pac_inventory
import pytest
from card_prop import CID_END, CID_FIRST, RECORD_COUNT, cids_by_index


@pytest.fixture
def ids(tmp_path):
    data = bytearray((CID_END - CID_FIRST) * 2)
    for i in range(1, RECORD_COUNT):
        struct.pack_into("<H", data, (i - 1) * 2, i | 0xC000)
    path = tmp_path / "card_intid.bin"
    path.write_bytes(data)
    return path


def tables():
    # A cycle longer than two distinguishes the forward table from its inverse.
    index = list(range(RECORD_COUNT))
    ranks = [0, RECORD_COUNT - 1, *index[1:-1]]
    order = [0, *index[2:], 1]
    return sort.TABLE.pack(*ranks), sort.TABLE.pack(*order)


def test_move_whole_rows(tmp_path, ids):
    source = tmp_path / "csv"
    output = tmp_path / "generated"
    names = sort.filenames("s")
    for name, blob in zip(names, tables()):
        (tmp_path / name).write_bytes(blob)
    sort.export(tmp_path, source, "s")
    csv = source / "card_sort_s.csv"
    with pytest.raises(FileExistsError):
        sort.export(tmp_path, source, "s")
    sort.build("s", csv, ids, output)
    for name, blob in zip(names, tables()):
        assert (output / name).read_bytes() == blob
    lines = csv.read_text().splitlines()
    assert len(lines) == RECORD_COUNT
    assert lines[1] == f"2,{CID_FIRST + 1}"
    assert lines[-1] == f"1,{CID_FIRST}"
    lines[1], lines[-1] = lines[-1], lines[1]
    csv.write_bytes(("\ufeff" + "\r\n".join(lines)).encode())
    sort.build("s", csv, ids, output)
    ranks, inverse = [(output / name).read_bytes() for name in names]
    assert sort.unpack(ranks, inverse) == (1, *range(3, RECORD_COUNT), 2)
    assert sort.TABLE.unpack(ranks)[0:3] == (0, 1, RECORD_COUNT - 1)


@pytest.mark.parametrize("suffix", sort.LANGUAGES)
def test_inventory(suffix):
    for name in sort.filenames(suffix):
        assert pac_inventory.editor("bin2", name, ".bin", b"") == "card-sort"
        assert pac_inventory.editor("bin", name, ".bin", b"") != "card-sort"


@pytest.mark.parametrize(
    "change,error",
    [
        ("cid,internal_id\n", "header"),
        ("internal_id,cid\n", "missing internal ID 1"),
        ("internal_id,cid\n1,0\n", "expected CID"),
        (f"internal_id,cid\n1,{CID_FIRST}\n1,{CID_FIRST}\n", "duplicate internal ID"),
        ("internal_id,cid\n0,0\n", "out of range"),
        (f"internal_id,cid\n{RECORD_COUNT},1\n", "out of range"),
        ("internal_id,cid\n-1,2\n", "expected an internal ID"),
        ("internal_id,cid\n1,2,3\n", "expected an internal ID"),
        ("internal_id,cid\n\n", "expected an internal ID"),
    ],
)
def test_invalid_rows(ids, change, error):
    with pytest.raises(ValueError, match=error):
        sort.pack(StringIO(change), cids_by_index(ids.read_bytes()))


@pytest.mark.parametrize("side", [0, 1])
@pytest.mark.parametrize("damage", ["short", "extra", "zero", "duplicate", "range"])
def test_invalid_pair(side, damage):
    blobs = list(map(bytearray, tables()))
    data = blobs[side]
    if damage == "short":
        del data[-1:]
    elif damage == "extra":
        data.extend(b"\0\0")
    elif damage == "zero":
        data[0] = 1
    elif damage == "duplicate":
        data[2:4] = data[4:6]
    else:
        struct.pack_into("<H", data, 2, RECORD_COUNT)
    with pytest.raises(ValueError):
        sort.unpack(*blobs)


def test_bad_last_pair_creates_no_csv(tmp_path, ids):
    for lang in sort.LANGUAGES:
        for name, blob in zip(sort.filenames(lang), tables()):
            (tmp_path / name).write_bytes(blob)
    (tmp_path / sort.filenames(sort.LANGUAGES[-1])[1]).write_bytes(b"")
    with pytest.raises(ValueError, match="sort tables"):
        sort.export(tmp_path, tmp_path / "csv")
    assert not (tmp_path / "csv").exists()


def test_input_and_output_aliases(tmp_path, ids):
    source = tmp_path / "csv"
    ranks, order = [tmp_path / name for name in sort.filenames("s")]
    ranks.write_bytes(tables()[0])
    order.write_bytes(tables()[1])
    sort.export(tmp_path, source, "s")
    csv = source / "card_sort_s.csv"
    backup = csv.read_bytes()
    ranks.write_bytes(backup)
    with pytest.raises(ValueError, match="overwrite"):
        sort.build("s", ranks, ids, tmp_path)
    assert ranks.read_bytes() == backup
    order.unlink()
    order.hardlink_to(ranks)
    with pytest.raises(ValueError, match="same file"):
        sort.build("s", csv, ids, tmp_path)
    assert ranks.read_bytes() == backup
