"""Synthetic tests for the LZ10 message lists beside BYYP RPG scripts."""

import json

import lz
import pac
import pytest
import rpg_mes as mes


def row(i, text=""):
    return json.dumps({"id": i, "text": text}, ensure_ascii=False)


RAW = b'000001:"\x82\xa0\\nA"\r\n000002:""\r\n000003:"\\N"\r\n'
TEMPLATE = lz.compress(RAW, lz.LZ10)
EMPTY = b"\x10\0\0\0"


def test_rebuild_sorted_cp932_with_empty_and_literal_escapes():
    lines = mes.export_lines(TEMPLATE)
    assert lines == [row(1, r"あ\nA"), row(2), row(3, r"\N")]
    assert mes.build_messages(TEMPLATE, reversed(lines)) == TEMPLATE
    lines[0] = row(1, "longer: text")
    lines[2] = row(3, "ソ")
    rebuilt = mes.build_messages(TEMPLATE, lines)
    assert (
        lz.decompress(rebuilt)
        == b'000001:"longer: text"\r\n000002:""\r\n000003:"\x83\x5c"\r\n'
    )
    assert mes.export_lines(rebuilt) == lines


def test_empty_list_is_distinct_from_one_blank_message():
    assert mes.export_lines(EMPTY) == []
    assert mes.build_messages(EMPTY, []) == EMPTY
    with pytest.raises(ValueError, match="message ID"):
        mes.build_messages(EMPTY, [row(1)])
    with pytest.raises(ValueError, match="expected 3"):
        mes.build_messages(TEMPLATE, [row(1), row(3)])


@pytest.mark.parametrize(
    "data",
    [
        b'000000:"a"\r\n',
        b'000002:"a"\r\n',
        b'00001:"a"\r\n',
        b'000001:"a"\n',
        b'000001:"a"',
        b'000001:"a"\r\n\0',
        b'000001:"a:"b"\r\n',
        b'000001:"a\0b"\r\n',
        b'000001:"\x81"\r\n',
        b'000001:"a"\r\n000001:"b"\r\n',
    ],
)
def test_malformed_binary_records(data):
    with pytest.raises(ValueError):
        mes.export_lines(lz.compress(data, lz.LZ10))


@pytest.mark.parametrize(
    "template", [b"", b"\x10\x02\0\0", b"\x11\0\0\0", EMPTY + b"\0"]
)
def test_check_template_before_rebuilding(template):
    with pytest.raises(ValueError):
        mes.build_messages(template, [])


@pytest.mark.parametrize(
    "bad",
    [
        row(0),
        row(4),
        row(-1),
        row(True),
        row(1.0),
        row(2),
        row(1, None),
        row(1, 'a:"b'),
        row(1, "a\nb"),
        row(1, "\r"),
        row(1, "\0"),
        row(1, "☃"),
        row(1, "〜"),
        '{"id":1,"id":2,"text":""}',
        '{"id":1}',
        "[]",
        "",
    ],
)
def test_invalid_edits(bad):
    with pytest.raises(ValueError, match="line 2"):
        mes.build_messages(TEMPLATE, [row(2), bad, row(3)])


def test_directory_export_and_protected_inputs(tmp_path):
    root = tmp_path / "extracted"
    archive = root / "RPG_SCRIPT_J"
    archive.mkdir(parents=True)
    file = archive / "a.lzmes"
    file.write_bytes(TEMPLATE)
    (archive / "b.lzmes").write_bytes(EMPTY)
    (archive / "a.lzws").write_bytes(b"other")
    out = tmp_path / "editable"
    mes.export(root, out)
    source = out / archive.name / "a.lzmes.jsonl"
    assert (source.parent / "b.lzmes.jsonl").read_bytes() == b""
    assert len(list(source.parent.iterdir())) == 2
    assert (
        source.read_bytes() == ("\n".join(mes.export_lines(TEMPLATE)) + "\n").encode()
    )
    for path in (source, file):
        with pytest.raises(ValueError, match="overwrite"):
            mes.build(file, source, path)
    source.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="overwrite"):
        mes.export(root, out)
    assert source.read_bytes() == b"changed"
    output = tmp_path / "build" / "a.lzmes"
    with pytest.raises(ValueError, match="a.lzmes.jsonl"):
        mes.build(file, source, output)
    assert not output.exists()


def test_pac_template_and_conflicting_raw_member(tmp_path):
    template = tmp_path / "source.pac"
    output = tmp_path / "rebuilt.pac"
    script = ("a.lzws", lz.compress(b"script", lz.LZ10))
    template.write_bytes(pac.pack_pac([script, ("a.lzmes", TEMPLATE)]))
    (tmp_path / script[0]).write_bytes(script[1])
    path = tmp_path / "a.lzmes.jsonl"
    path.write_text("\n".join([row(3), row(1, "あ"), row(2)]), encoding="utf-8-sig")
    pac.pack_directory(template, tmp_path, output, raw_members=(path,))
    files = pac.parse_pac(output.read_bytes())
    assert files[0] == script and files[1][0] == "a.lzmes"
    assert mes.messages(files[1][1]) == ["あ", "", ""]
    with pytest.raises(ValueError, match="conflicting inputs"):
        pac.group_sources([path, tmp_path / "a.lzmes.raw"])
