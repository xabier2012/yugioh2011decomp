"""PAC layout and editing tests. Run with python -m pytest tools/test_pac.py."""

import struct

import pytest
from pac import CHUNK, pack_directory, pack_pac, parse_pac, rom_config


def test_compact_index_and_payload_alignment():
    files = [("ab", b"x" * 513), ("y", b"z")]
    data = pack_pac(files)
    assert data[:11] == b"\x0b\0\0\x02\x03ab\x01yy\0"
    assert struct.unpack_from("<HHIIIII", data, 11) == (0, 2, 0, 0, 513, 1024, 1)
    assert data[CHUNK + 513:3 * CHUNK] == bytes(511)
    assert data[3 * CHUNK:] == b"z" + bytes(511)
    assert parse_pac(data) == files


@pytest.mark.parametrize("extra, header", [(0, (488, 0)), (1, (0, 1))])
def test_table_fits_exactly_or_needs_its_own_block(extra, header):
    files = [("a" * 240, b"x"), ("b" * (240 + extra), b"y")]
    data = pack_pac(files)
    assert struct.unpack_from("<HB", data) == header
    assert parse_pac(data) == files


def test_name_block_reserves_space_for_a_terminator():
    files = [("a" * 252, b"x"), ("b" * 253, b"y")]
    data = pack_pac(files)
    assert data[:3] == data[CHUNK:CHUNK + 3] == b"\0\0\x02"
    assert parse_pac(data) == files


@pytest.mark.parametrize("count, marker", [(63, 63), (64, 0xFFFF)])
def test_only_nonfinal_tables_use_continuation_marker(count, marker):
    files = [(str(i), bytes([i])) for i in range(count)]
    data = pack_pac(files)
    assert struct.unpack_from("<H", data, CHUNK + 2)[0] == marker
    assert parse_pac(data) == files


def test_pack_directory_preserves_names_and_order_after_growth(tmp_path):
    template = tmp_path / "source.pac"
    output = tmp_path / "edited.pac"
    original = pack_pac([("z?", b"x"), ("a", b"y")])
    template.write_bytes(original)
    member = tmp_path / "z%3F"
    member.write_bytes(b"x" * 1025)
    (tmp_path / "a").write_bytes(b"y")
    pack_directory(template, tmp_path, output)
    assert parse_pac(output.read_bytes()) == [("z?", b"x" * 1025), ("a", b"y")]
    for path in (template, member):
        with pytest.raises(ValueError):
            pack_directory(template, tmp_path, path)
    assert template.read_bytes() == original
    assert member.read_bytes() == b"x" * 1025


def test_reject_oversized_index():
    with pytest.raises(ValueError, match="cache"):
        pack_pac([(str(i).zfill(255), b"x") for i in range(64)])


def test_generated_member_changes_only_the_matching_entry(tmp_path):
    template = tmp_path / "source.pac"
    template.write_bytes(pack_pac([("first", b"one"), ("second", b"two")]))
    (tmp_path / "second").write_bytes(b"edited")
    generated = tmp_path / "generated/first"
    generated.parent.mkdir()
    generated.write_bytes(b"built")
    output = tmp_path / "new.pac"
    pack_directory(template, tmp_path, output, generated)
    assert parse_pac(output.read_bytes()) == [("first", b"built"), ("second", b"edited")]
    with pytest.raises(ValueError, match="absent"):
        pack_directory(template, tmp_path, output, tmp_path / "missing")
    with pytest.raises(ValueError, match="overwrite"):
        pack_directory(template, tmp_path, generated, generated)
    second = generated.with_name("second")
    second.write_bytes(b"also built")
    pack_directory(template, tmp_path, output, second, generated)
    assert parse_pac(output.read_bytes()) == [("first", b"built"), ("second", b"also built")]
    with pytest.raises(ValueError, match="duplicate replacement"):
        pack_directory(template, tmp_path, output, generated, generated)


def test_recompress_raw_inputs_with_template_modes(tmp_path):
    template = tmp_path / "source.pac"
    original = pack_pac([("a?.lznclr", bytes.fromhex("10000000")),
                         ("b.lz", bytes.fromhex("11000000")), ("c.bin", b"c")])
    template.write_bytes(original)
    (tmp_path / "c.bin").write_bytes(b"edited")
    first = tmp_path / "a%3F.lznclr.raw"
    second = tmp_path / "b.lz.raw"
    first.write_bytes(b"aaaaa")
    second.write_bytes(b"aaaaa")
    output = tmp_path / "new.pac"
    pack_directory(template, tmp_path, output, raw_members=(second, first))
    assert parse_pac(output.read_bytes()) == [
        ("a?.lznclr", bytes.fromhex("10050000 20 6161 0001")),
        ("b.lz", bytes.fromhex("11050000 20 6161 2001")),
        ("c.bin", b"edited"),
    ]
    with pytest.raises(ValueError, match="overwrite"):
        pack_directory(template, tmp_path, first, raw_members=(first,))
    with pytest.raises(ValueError, match="duplicate"):
        pack_directory(template, tmp_path, output, raw_members=(second, second))
    with pytest.raises(ValueError, match="no matching"):
        pack_directory(template, tmp_path, output, raw_members=(tmp_path / "c.bin.raw",))


def test_reject_truncated_table():
    data = pack_pac([(str(i), b"a") for i in range(64)])
    with pytest.raises(ValueError, match="truncated table"):
        parse_pac(data[:2 * CHUNK])


def test_pac_config_keeps_other_relative_paths(tmp_path):
    source = tmp_path / "rom_config.yaml"
    output = tmp_path / "rom_pac.yaml"
    original = "files_dir: ../extract/files\narm9_bin: arm9.bin\n"
    source.write_text(original)
    rom_config(source, tmp_path / "pac/files", output)
    assert output.read_text() == "files_dir: pac/files\narm9_bin: arm9.bin\n"
    assert source.read_text() == original
    with pytest.raises(ValueError, match="separate file"):
        rom_config(source, tmp_path, source)
    source.write_text("arm9_bin: arm9.bin\n")
    with pytest.raises(ValueError, match="files_dir"):
        rom_config(source, tmp_path, output)
