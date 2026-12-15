"""Synthetic single-entry 3D model and animation containers."""

import struct

import lz
import nsb
import pac
import pytest


def model(size=32):
    return struct.pack("<5I", size, 20, 24, 28, size) + bytes(size - 20)


TEX = b"TEX0\x0c\0\0\0test"
MODEL = nsb.Resource(".lznsbmd", "Test", model(), TEX)


def compressed(resource):
    return lz.compress(resource.encode(), lz.LZ11)


@pytest.mark.parametrize(
    "suffix,magic,tag,payload",
    [
        (".lznsbmd", b"BMD0", b"MDL0", model()),
        (".lznsbca", b"BCA0", b"JNT0", b"J\0AC"),
        (".lznsbta", b"BTA0", b"SRT0", b"M\0AT"),
        (".lznsbma", b"BMA0", b"MAT0", b"M\0AM"),
        (".lznsbtp", b"BTP0", b"PAT0", b"M\0PT"),
        (".lznsbva", b"BVA0", b"VIS0", b"V\0AV"),
    ],
)
def test_single_block_layout(suffix, magic, tag, payload):
    resource = nsb.Resource(suffix, "A", payload)
    size = 68 + len(payload)
    version = 2 if magic == b"BMD0" else 1
    header = struct.pack("<4sHHIHHI", magic, 0xFEFF, version, size, 16, 1, 20)
    block = struct.pack("<4sI", tag, size - 20)
    dictionary = (
        bytes.fromhex(
            "00 01 28 00 08 00 10 00 7f 01 00 00 06 00 01 00 04 00 08 00 30 00 00 00"
        )
        + b"A"
        + bytes(15)
    )
    assert resource.encode() == header + block + dictionary + payload
    assert nsb.parse(compressed(resource)) == resource


@pytest.mark.parametrize("name,bit", [("0", 5), ("A0", 13), ("0123456789ABCDEF", 126)])
def test_name_tree_and_zero_fill(name, bit):
    raw = nsb.dictionary(name)
    assert raw[12] == bit
    assert raw[24:] == name.encode().ljust(16, b"\0")


@pytest.mark.parametrize("bad", ["", "a" * 17, "a\0b", "a\n", "界", "\x7f"])
def test_name_must_fit_ascii_field(bad):
    with pytest.raises(ValueError, match="ASCII"):
        nsb.dictionary(bad)


def test_second_block_tracks_primary_size():
    for length in (32, 72):
        item = nsb.Resource(".lznsbmd", "Name", model(length), TEX)
        raw = item.encode()
        assert struct.unpack_from("<II", raw, 16) == (24, 72 + length)
        assert raw[72:] == item.payload + TEX
        assert nsb.parse(compressed(item)) == item


@pytest.mark.parametrize(
    "pos",
    [
        0,
        4,
        6,
        8,
        12,
        14,
        16,
        20,
        24,
        28,
        32,
        33,
        36,
        39,
        44,
        48,
        52,
        72,
        76,
        88,
        104,
        108,
    ],
)
def test_reject_corrupt_header_dictionary_or_sizes(pos):
    data = bytearray(MODEL.encode())
    data[pos] ^= 1
    with pytest.raises(ValueError):
        nsb.parse(lz.compress(bytes(data), lz.LZ11))


@pytest.mark.parametrize("data", [b"", b"\x10\0\0\0", b"\x11\0\0\0", b"\x11\x04\0\0"])
def test_bad_stream(data):
    with pytest.raises(ValueError):
        nsb.parse(data)


@pytest.mark.parametrize(
    "resource",
    [
        nsb.Resource(".lznsbca", "A", b"J\0AC", TEX),
        nsb.Resource(".lznsbca", "A", b"M\0PT"),
        nsb.Resource(".lznsbca", "A", b"J\0AC1"),
        nsb.Resource(".lznsbmd", "A", b"abcx"),
        nsb.Resource(".lznsbmd", "A", model(), TEX[:-1]),
        nsb.Resource(".lznsbmd", "A", model(), TEX + b"more"),
        nsb.Resource(".lznsbmd", "A", struct.pack("<5I", 20, 24, 20, 20, 20)),
    ],
)
def test_bad_payload(resource):
    with pytest.raises(ValueError):
        resource.encode()


def test_export_edit_and_pack_directory(tmp_path):
    root = tmp_path / "source"
    source = root / "archive" / "item.lznsbmd"
    source.parent.mkdir(parents=True)
    source.write_bytes(compressed(MODEL))
    edits = tmp_path / "edits"
    nsb.export(root, edits)
    folder = edits / source.relative_to(root)
    name = folder / "name.txt"
    payload = folder / "MDL0.bin"
    tex = folder / "TEX0.bin"
    assert name.read_bytes() == b"Test\n"
    assert payload.read_bytes() == MODEL.payload and tex.read_bytes() == TEX
    output = tmp_path / "build" / source.name
    nsb.build(source, folder, output)
    assert output.read_bytes() == source.read_bytes()
    name.write_bytes(b"\xef\xbb\xbfEdited\r\n")
    payload.write_bytes(model(40))
    tex.write_bytes(TEX[:-4] + b"data")
    with pytest.raises(ValueError, match="overwrite"):
        nsb.export(source, folder)
    for path in (source, name, payload, tex):
        with pytest.raises(ValueError, match="overwrite"):
            nsb.build(source, folder, path)
    expected = nsb.Resource(".lznsbmd", "Edited", model(40), TEX[:-4] + b"data")
    nsb.build(source, folder, output)
    assert nsb.parse(output.read_bytes()) == expected
    template = tmp_path / "archive.pac"
    template.write_bytes(pac.pack_pac([(source.name, source.read_bytes())]))
    archive = tmp_path / "edited.pac"
    pac.pack_directory(template, source.parent, archive, raw_members=(folder,))
    assert pac.parse_pac(archive.read_bytes()) == [(source.name, compressed(expected))]
    with pytest.raises(ValueError, match="overwrite"):
        pac.pack_directory(template, source.parent, name, raw_members=(folder,))
    with pytest.raises(ValueError, match="conflicting inputs"):
        pac.group_sources([folder, tmp_path / "item.lznsbmd.raw"])
    tex.unlink()
    with pytest.raises(ValueError, match="TEX0"):
        nsb.build(source, folder, output)
    assert output.read_bytes() == compressed(expected)


def test_reject_wrong_suffix_and_unexpected_block(tmp_path):
    path = tmp_path / "sample.lznsbca"
    path.write_bytes(compressed(MODEL))
    folder = tmp_path / "edits"
    with pytest.raises(ValueError, match="suffix"):
        nsb.export(path, folder)
    path.write_bytes(compressed(nsb.Resource(".lznsbca", "A", b"J\0AC")))
    nsb.export(path, folder)
    (folder / "TEX0.bin").write_bytes(TEX)
    with pytest.raises(ValueError, match="unexpected"):
        nsb.rebuild(path.read_bytes(), folder)
