"""Synthetic archives and comparisons for the RPG resource audit."""

import csv
import io
import sys

import pac
import pytest
import rpg_refs as refs
from rpg_ws import Script


def script(data):
    return Script(b"src\\example.ws", 0, b"\xc3", data).pack()


def files(data):
    return {
        refs.ROOT + refs.SCRIPTS: pac.pack_pac(
            [("example.lzws", script(data)), ("example.lzmes", b"ignored")]
        )
    }


@pytest.mark.parametrize(("path", "packed", "direct"), [
    ("/data/Name.ws", "/A/Name.LZws", "/B/Name.ws"),
    ("data/Name", "/A/Name", "/B/Name"),
    ("Name.a.b", "/A/Name.LZa.b", "/B/Name.a.b"),
    ("//data/X", "/A//data/X", "/B//data/X"),
    ("Data/X", "/A/Data/X", "/B/Data/X"),
    ("/RPG2D_BU/Test.bin", "RPG2D_BU/Test.bin", "RPG2D_BU/Test.bin"),
    ("mapdata/A.nsbmd", "/RPG3D_MAP/A.LZnsbmd", "/RPG3D_MAP/A.nsbmd"),
    ("/mapanimdata/A.nsbca", "/RPG3D_MAP_ANIM/A.LZnsbca", "/RPG3D_MAP_ANIM/A.nsbca"),
])
def test_path_conversion(path, packed, direct):
    assert refs.converted_path(path, "/A/", False) == packed
    assert refs.converted_path(path, "/B/", True) == direct


@pytest.mark.parametrize(("path", "base"), [
    ("data/npc123_bu01_R", "RPG2D_BU/npc123_bu01_R"),
    ("/data/npc123_bu01_R", "RPG2D_BU/npc123_bu01_R"),
    ("data/NPC", "/RPG2D/NPC"),
    ("data/card_bu01", "/RPG2D/card_bu01"),
    ("data/item20", "/RPG2D/item20"),
])
def test_sprite_request_order(path, base):
    assert refs.sprite_requests(path) == tuple(
        base + suffix for suffix in (".LZNCER", ".LZNANR", ".LZNCGR", ".LZNCLR")
    )


@pytest.mark.parametrize("path", ["data/", "item20", "data/A.ws", "data/sub/A"])
def test_sprite_request_requires_a_stem(path):
    with pytest.raises(ValueError, match="sprite stem"):
        refs.sprite_requests(path)


@pytest.mark.parametrize(("path", "direct", "base"), [
    ("data/evbg13", False, "/RPG2D/evbg13.LZ"),
    ("/data/evbg13_EN", True, "/RPG2D/evbg13_EN."),
    ("data/npc01", False, "/RPG2D/npc01.LZ"),
    ("evbg13", False, "/RPG2D/evbg13.LZ"),
    ("bg00", True, "/RPG2D/bg00."),
])
def test_background_request_order(path, direct, base):
    assert refs.background_requests(path, direct) == tuple(base + ext for ext in ("NCLR", "NCGR", "NSCR"))


@pytest.mark.parametrize("path", ["data/", "../bg00", "bg00.NCLR", "", "data/A.NCLR", "data/sub/A"])
def test_background_request_requires_a_stem(path):
    with pytest.raises(ValueError, match="background stem"):
        refs.background_requests(path, False)


@pytest.mark.parametrize("path", ["data/spw_obj01_e", "/data/g_over_obj01_up_S", "data/npc01"])
def test_multicell_request_order(path):
    base = "/RPG2D/" + path.split("/")[-1]
    assert refs.multicell_requests(path) == tuple(
        base + suffix for suffix in (".LZNCER", ".LZNANR", ".LZNMCR", ".LZNMAR", ".LZNCGR", ".LZNCLR")
    )


@pytest.mark.parametrize("path", ["data/", "spw_obj01", "data/A.NMCR", "data/sub/A"])
def test_multicell_request_requires_a_stem(path):
    with pytest.raises(ValueError, match="multicell stem"):
        refs.multicell_requests(path)


def test_first_dot_search_has_a_fixed_limit():
    assert refs.converted_path("a" * 254 + ".x", "", False).endswith(".LZx")
    assert refs.converted_path("a" * 255 + ".x", "", False).endswith(".x")


def test_paths_keep_offsets_and_ignore_unrelated_archives():
    source = files(b"\x01data/EXAMPLE.ws\0data/EXAMPLE.ws\0data/Mesh.nsbmd\0")
    source[refs.ROOT + "RACE.pac"] = pac.pack_pac([("mesh.lznsbmd", b"a")])
    source[refs.ROOT + "RPG3D.pac"] = pac.pack_pac([("Mesh.lzNSBMD", b"x")])
    found = refs.analyze(source)
    first = refs.Reference("data/EXAMPLE.ws", ("RPG_SCRIPT_J.pac/example.lzws",))
    assert found == {
        ("example.lzws", 1): first,
        ("example.lzws", 17): first,
        ("example.lzws", 33): refs.Reference(
            "data/Mesh.nsbmd", ("RPG3D.pac/mesh.lznsbmd",)
        ),
    }


def test_3d_names_match_only_their_own_extension():
    source = files(b"data/model.nsbca\0data/model.nsbmd\0")
    for archive in ("RPG3D_MAP_ANIM", "RPG3D"):
        source[refs.ROOT + archive + ".pac"] = pac.pack_pac([("model.lznsbca", b"x")])
    first, second = refs.analyze(source).values()
    assert first.status == "ambiguous"
    assert first.candidates == (
        "RPG3D.pac/model.lznsbca",
        "RPG3D_MAP_ANIM.pac/model.lznsbca",
    )
    assert second.status == "unmatched"


def test_graphics_must_form_complete_sets_within_one_archive():
    names = {"item.lzncgr", "item.lznclr", "item.lzncer"}
    archives = {"RPG2D.pac": names, "RPG2D_BU.pac": {"item.lznanr"}}
    assert not refs.index_members(archives)
    names.add("item.lznanr")
    sets = refs.index_members(archives)["data/item"]
    assert len(sets) == 1 and len(sets[0].split(" + ")) == 4
    names.add("item.lznscr")
    sets = refs.index_members(archives)["data/item"]
    assert len(sets) == 2 and len(sets[1].split(" + ")) == 3


def test_reject_incomplete_or_corrupt_sources(tmp_path):
    with pytest.raises(ValueError, match="no scripts"):
        refs.analyze({})
    with pytest.raises(ValueError, match="bad.lzws"):
        refs.analyze({refs.ROOT + refs.SCRIPTS: pac.pack_pac([("bad.lzws", b"bad")])})
    with pytest.raises(ValueError, match="duplicate member"):
        refs.analyze(
            {
                refs.ROOT + refs.SCRIPTS: pac.pack_pac(
                    [("a.lzws", b"a"), ("A.lzws", b"b")]
                )
            }
        )
    rom = tmp_path / "short.nds"
    rom.write_bytes(b"bad")
    with pytest.raises(ValueError, match="short.nds"):
        refs.read_rom(rom)


GOOD = refs.Reference("data/one.ws", ("a",))
MISSING = refs.Reference("data/absent.ws", ())
MULTIPLE = refs.Reference("data/one.ws", ("a", "b"))


@pytest.mark.parametrize(
    "old,new,change,issues",
    [
        (GOOD, GOOD, "unchanged", 0),
        (MISSING, MISSING, "unchanged", 0),
        (MULTIPLE, MULTIPLE, "unchanged", 0),
        (GOOD, MISSING, "changed", 1),
        (GOOD, MULTIPLE, "changed", 1),
        (MISSING, refs.Reference("data/other.ws", ()), "changed", 1),
        (MISSING, GOOD, "changed", 0),
        (MULTIPLE, GOOD, "changed", 0),
        (None, GOOD, "added", 0),
        (None, MULTIPLE, "added", 1),
        (None, MISSING, "added", 1),
        (GOOD, None, "removed", 1),
    ],
)
def test_comparison_by_script_and_offset(old, new, change, issues):
    key = ("test.lzws", 12)
    base = {key: old} if old else {}
    current = {key: new} if new else {}
    output = io.StringIO()
    assert refs.report(current, base, output) == issues
    output.seek(0)
    [row] = csv.DictReader(output)
    assert (row["script"], row["offset"], row["change"]) == (
        "test.lzws",
        "0x000c",
        change,
    )
    assert row["base_path"] == (old.path if old else "")
    assert row["status"] == (new.status if new else "")
    assert row["candidates"] == (" | ".join(new.candidates) if new else "")


def test_single_rom_does_not_infer_changes():
    output = io.StringIO()
    assert refs.report({("x", 4): MISSING, ("a", 4): MULTIPLE}, None, output) == 0
    output.seek(0)
    a, x = csv.DictReader(output)
    assert (a["script"], x["script"]) == ("a", "x")
    assert a["change"] == x["change"] == a["base_status"] == ""


def test_cli_strict_mode_and_report_protection(tmp_path, monkeypatch):
    base = tmp_path / "base.nds"
    built = tmp_path / "built.nds"
    for path in (base, built):
        path.write_bytes(b"original")
    report = tmp_path / "report.csv"
    monkeypatch.setattr(
        refs, "read_rom", lambda p: {("test", 0): GOOD if p == base else MISSING}
    )

    def run(*options):
        monkeypatch.setattr(
            sys, "argv", ["rpg_refs.py", str(built), *map(str, options)]
        )
        return refs.main()

    assert run("--base", base, "--csv", report) == 0
    with pytest.raises(FileExistsError):
        run("--csv", report)
    assert run("--base", base, "--csv", report, "--replace", "--fail-on-new") == 1
    assert "unmatched" in report.read_text(encoding="utf-8")
    with pytest.raises(SystemExit):
        run("--fail-on-new")
    with pytest.raises(SystemExit):
        run("--csv", built, "--replace")
    assert built.read_bytes() == b"original"
