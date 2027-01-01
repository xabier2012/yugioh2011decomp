"""Synthetic code totals for the ARM9 ownership report."""

import struct
from itertools import pairwise

import code_progress as cp
import pytest


def unit(name, complete=False, match=True):
    return {
        "name": name,
        "metadata": {"complete": complete},
        "functions": [
            {
                "name": "Entry",
                "size": "32",
                "address": "0",
                "fuzzy_match_percent": 100 if match else 99,
            }
        ],
        "measures": {
            "total_functions": 1,
            "matched_functions": int(match),
            "total_code": "32",
            "matched_code": "32" if match else "0",
            "complete_code": "32" if complete else "0",
        },
    }


@pytest.mark.parametrize(
    "change",
    ["3 of", "3.33 %", "1,024", "4.00 %", "2 functions", "1.25 %", "5,000", "20,000"],
)
def test_readme_progress_rejects_stale_metrics(change):
    measures = {
        "matched_functions": 3,
        "total_functions": 90,
        "matched_functions_percent": 3.33333,
        "matched_code": "1024",
        "total_code": "25600",
        "matched_code_percent": 4.0,
        "complete_code": "320",
        "complete_code_percent": 1.25,
        "complete_units": 2,
    }
    groups = {
        "game": {"complete_functions": 1, "total_code": 5000},
        "unclassified": {"complete_functions": 1, "total_code": 20000},
    }
    text = """## Progress
| **Matching C functions** | 3 of 90 functions (3.33 %) cover 1,024 of 25,600 code bytes (4.00 %) |
| **Linked from C** | 2 functions in 2 complete units cover 320 code bytes (1.25 %). Extra notes. |
| **Code ownership** | Map separates 5,000 bytes of mapped game code from libraries, metadata and 20,000 unclassified bytes. |
"""
    cp.check_readme(text, measures, groups)
    with pytest.raises(ValueError, match="README.md Progress"):
        outside = text.replace("## Progress", "## Other")
        cp.check_readme(text.replace(change, "9" + change) + outside, measures, groups)
    with pytest.raises(ValueError, match="README.md Progress"):
        cp.check_readme(text + text, measures, groups)


def test_archive_metrics_ignore_children_and_reject_stale_rows(tmp_path):
    inventory = tmp_path / "members.csv"
    inventory.write_text(
        "archive,member,child,access,options\n"
        "a.pac,x,,editor,tiles maps\n"
        "a.pac,y,,container,narcs\n"
        "a.pac,y,0,binary,\n"
        "b.pac,x,,binary,\n"
    )
    text = """## Progress
| **Archive rebuild** | [Repacking all 2 PACs](docs/example.md) from 3 extracted members |
| **Archive editors** | at least part of 1 members. Another 1 split into binary files and 1 have no dedicated converter. |
"""
    cp.check_archives(text, inventory)
    for metric in ("2 PACs", "3 extracted", "1 members", "1 split", "1 have"):
        with pytest.raises(ValueError, match="README.md Progress"):
            cp.check_archives(text.replace(metric, "9" + metric), inventory)
    inventory.write_text(inventory.read_text().replace("container", "editor"))
    cp.check_archives(text.replace("1 members. Another 1 split into binary files and ", "2 members. "), inventory)


def test_overlapping_addresses_and_incomplete_units(capsys):
    units = [
        unit("src/ov016/transition", complete=True),
        unit("_dsd_gap@ov006_1", match=False),
        unit("src/main/test"),
    ]
    report = {
        "units": units,
        "measures": {
            "total_code": "96",
            "matched_code": "64",
            "complete_code": "32",
            "total_functions": 3,
            "matched_functions": 2,
        },
    }
    summary = cp.summarize(
        report,
        {
            ("ov016", "Entry"): cp.Symbol(0x02151B00),
            ("ov006", "Entry"): cp.Symbol(0x02151B00, unknown_size=True),
            ("main", "Entry"): cp.Symbol(0x020180D0),
        },
    )
    assert len(summary) == 54
    assert summary["all"]["game"]["matched_functions"] == 2
    assert summary["all"]["game"]["complete_functions"] == 1
    assert summary["all"]["unclassified"]["unknown_size"] == 1
    assert summary["main"]["game"]["complete_code"] == 0
    cp.display(summary, modules=True)
    text = capsys.readouterr().out
    assert "ov049   No reported code" in text
    assert "100.00% matched, 50.00% linked" in text


@pytest.mark.parametrize(
    "address,group",
    [
        (0x02000800, "unclassified"),
        (0x02000C5C, "game"),
        (0x02007D24, "unclassified"),
        (0x020096B8, "game"),
        (0x02009CC4, "unclassified"),
        (0x0200CA40, "game"),
        (0x020310E0, "game"),
        (0x020310E4, "library"),
        (0x0209B45C, "unclassified"),
    ],
)
def test_main_boundaries(address, group):
    assert cp.ownership("main", cp.Symbol(address), 4) == group


def test_task_manager_ends_before_wireless_helpers():
    assert cp.ownership("main", cp.Symbol(0x020096B8), 0x3C0) == "game"
    assert cp.ownership("main", cp.Symbol(0x02009A78), 0x24C) == "unclassified"
    with pytest.raises(ValueError, match="crosses ownership boundary"):
        cp.ownership("main", cp.Symbol(0x02009A2C), 0x50)


def test_itcm_glyph_range():
    boundaries = (0x01FF8000, 0x01FF8244, 0x01FF8520, 0x01FF884C, 0x01FF8DAC, 0x01FF93BC, 0x01FF95EC, 0x01FF98C4)
    for start, end in pairwise(boundaries):
        assert cp.ownership("itcm", cp.Symbol(start), end - start) == "game"
    assert cp.ownership("itcm", cp.Symbol(0x01FF98C4), 0xD8) == "unclassified"


def test_itcm_field_input():
    assert cp.ownership("itcm", cp.Symbol(0x01FF9C8C), 0x118) == "game"
    assert cp.ownership("itcm", cp.Symbol(0x01FF9DA4), 0xC8) == "game"
    assert cp.ownership("itcm", cp.Symbol(0x01FF9E6C), 0x1D8) == "game"
    assert cp.ownership("itcm", cp.Symbol(0x01FFA044), 4) == "unclassified"


def test_itcm_dma_range():
    assert cp.ownership("itcm", cp.Symbol(0x01FF9B50), 4) == "unclassified"
    assert cp.ownership("itcm", cp.Symbol(0x01FF9B54), 0x98) == "library"
    assert cp.ownership("itcm", cp.Symbol(0x01FF9BEC), 0x78) == "library"
    assert cp.ownership("itcm", cp.Symbol(0x01FF9C64), 4) == "unclassified"


def test_startup_logo_range():
    assert cp.ownership("ov002", cp.Symbol(0x02151B00), 0x210) == "game"
    assert cp.ownership("ov002", cp.Symbol(0x021522F4), 0x64) == "game"
    assert cp.ownership("ov002", cp.Symbol(0x02152358), 4) == "unclassified"


def test_title_menu_range():
    assert cp.ownership("ov031", cp.Symbol(0x02179578), 4) == "unclassified"
    assert cp.ownership("ov031", cp.Symbol(0x0217957C), 0x38) == "game"
    dispatcher = cp.Symbol(0x0217D094, size=0x124, transition=True)
    assert cp.ownership("ov031", dispatcher, dispatcher.size) == "game"
    assert cp.ownership("ov031", cp.Symbol(0x0217D1B8), 0x70C) == "game"
    assert cp.ownership("ov031", cp.Symbol(0x0217D8C4), 0xDA0) == "game"
    assert cp.ownership("ov031", cp.Symbol(0x0217E664), 4) == "unclassified"
    assert cp.ownership("ov006", cp.Symbol(0x0217957C), 4) == "unclassified"


@pytest.mark.parametrize("module,first,end", [
    ("ov003", 0x02141818, 0x02142238),
    ("ov003", 0x02142444, 0x02142578),
    ("ov003", 0x0214284C, 0x021428B0),
    ("ov003", 0x02142AC4, 0x02143194),
    ("ov003", 0x02143268, 0x021434FC),
    ("ov003", 0x02144D40, 0x0214586C),
    ("ov003", 0x02145EFC, 0x021466E8),
    ("ov003", 0x02146718, 0x02146784),
    ("ov003", 0x021467F0, 0x021468C4),
    ("ov003", 0x02148AA0, 0x0214C1D4),
    ("ov003", 0x0214C944, 0x0214CC44),
    ("ov003", 0x0214EBE8, 0x021521A4),
    ("ov003", 0x02152460, 0x0215279C),
    ("ov003", 0x02152F2C, 0x021536A8),
    ("ov003", 0x02153A6C, 0x021552B0),
    ("ov003", 0x02155CE0, 0x02156074),
    ("ov003", 0x02156B90, 0x02157B38),
    ("ov003", 0x021584C8, 0x0215CC14),
    ("ov003", 0x0215D098, 0x0215EB64),
    ("ov003", 0x0215F594, 0x0215F844),
    ("ov003", 0x0215F900, 0x0215FBE4),
    ("ov003", 0x021607F8, 0x02161764),
    ("ov003", 0x02163274, 0x02163808),
    ("ov003", 0x02164514, 0x02164578),
    ("ov003", 0x02168254, 0x021695A0),
    ("ov003", 0x02169CEC, 0x02169F5C),
    ("ov003", 0x02169F60, 0x0216A644),
    ("ov003", 0x0216A760, 0x0216BAD8),
    ("ov003", 0x0216C000, 0x0216D57C),
    ("ov003", 0x0216D5CC, 0x0216E574),
    ("ov003", 0x0216E690, 0x0216E718),
    ("ov003", 0x0216EA6C, 0x02170F24),
    ("ov003", 0x0217111C, 0x0217139C),
    ("ov003", 0x021795A8, 0x021795C4),
    ("ov003", 0x02179BB0, 0x02179BDC),
    ("ov003", 0x0217A078, 0x0217A414),
    ("ov003", 0x0217A664, 0x0217B51C),
    ("ov003", 0x0217E814, 0x0217F3BC),
    ("ov003", 0x02183404, 0x02183A08),
    ("ov003", 0x02184A88, 0x02184B2C),
    ("ov003", 0x02184BDC, 0x02184C70),
    ("ov003", 0x021854D4, 0x021854FC),
    ("ov003", 0x02185518, 0x021855FC),
    ("ov003", 0x02185690, 0x02185D18),
    ("ov003", 0x02189DA8, 0x0218A8C0),
    ("ov003", 0x0218B95C, 0x0218BD34),
    ("ov003", 0x0218BF24, 0x0218C038),
    ("ov003", 0x0218C384, 0x0218C580),
    ("ov003", 0x0218CDE0, 0x0218CF44),
    ("ov003", 0x0218CF50, 0x0218E2C0),
    ("ov003", 0x0218E2C4, 0x0218E63C),
    ("ov003", 0x0218E648, 0x0218E6D4),
    ("ov003", 0x0218E7CC, 0x0218EC38),
    ("ov003", 0x021916C0, 0x02191850),
    ("ov003", 0x02191BA4, 0x02191D54),
    ("ov003", 0x021945D0, 0x02194650),
    ("ov003", 0x02194658, 0x021947EC),
    ("ov003", 0x02194F38, 0x021959D4),
    ("ov003", 0x02195B6C, 0x02196510),
    ("ov003", 0x0219AAC4, 0x0219AAF0),
    ("ov003", 0x0219AD0C, 0x0219AD50),
    ("ov003", 0x0219AF00, 0x0219B34C),
    ("ov003", 0x0219B39C, 0x0219B3F0),
    ("ov003", 0x0219B47C, 0x0219B4D0),
    ("ov003", 0x0219B550, 0x0219C534),
    ("ov003", 0x0219C5F8, 0x0219C64C),
    ("ov003", 0x0219C88C, 0x0219C8C8),
    ("ov003", 0x0219C908, 0x0219C93C),
    ("ov003", 0x0219C964, 0x0219CF38),
    ("ov003", 0x0219D06C, 0x0219D520),
    ("ov003", 0x0219D970, 0x0219DA2C),
    ("ov003", 0x0219DA5C, 0x0219DB04),
    ("ov003", 0x0219E59C, 0x0219EA28),
    ("ov003", 0x0219EA68, 0x0219F508),
    ("ov003", 0x0219F9E0, 0x0219FBF4),
    ("ov003", 0x021A0BC8, 0x021A0D20),
    ("ov003", 0x021A1238, 0x021A12D4),
    ("ov003", 0x021A1430, 0x021A14E8),
    ("ov003", 0x021A1D70, 0x021A1E24),
    ("ov003", 0x021A1F9C, 0x021A1FAC),
    ("ov003", 0x021A220C, 0x021A241C),
    ("ov003", 0x021A25A0, 0x021A2616),
    ("ov003", 0x021A32B4, 0x021A3320),
    ("ov003", 0x021A36EC, 0x021A3800),
    ("ov003", 0x021A7B7C, 0x021A7BC4),
    ("ov003", 0x021A7C94, 0x021A7D18),
    ("ov003", 0x021A7D98, 0x021A8004),
    ("ov003", 0x021A804C, 0x021A82B0),
    ("ov003", 0x021ABFA8, 0x021AC004),
    ("ov003", 0x021AC620, 0x021AC798),
    ("ov003", 0x021AD334, 0x021AD410),
    ("ov003", 0x021AF0A8, 0x021AF1E8),
    ("ov003", 0x021B0828, 0x021B088C),
    ("ov003", 0x021B104C, 0x021B109C),
    ("ov003", 0x021B1EE8, 0x021B1F7C),
    ("ov003", 0x021B1FA4, 0x021B2094),
    ("ov003", 0x021B22F8, 0x021B2338),
    ("ov003", 0x021B2424, 0x021B2684),
    ("ov003", 0x021B88F0, 0x021B93A4),
    ("ov003", 0x021B93CC, 0x021B9514),
    ("ov003", 0x021BA9AC, 0x021BA9C4),
    ("ov003", 0x021BAC00, 0x021BAC32),
    ("ov003", 0x021BAE30, 0x021BAEDC),
    ("ov003", 0x021BB0DC, 0x021BB128),
    ("ov003", 0x021BC224, 0x021BC254),
    ("ov003", 0x021BC4B8, 0x021BC918),
    ("ov003", 0x021BE044, 0x021BE0B4),
    ("ov003", 0x021BE254, 0x021BE2D8),
    ("ov003", 0x021BE63C, 0x021BE83C),
    ("ov003", 0x021BF5E4, 0x021BF884),
    ("ov003", 0x021BFF88, 0x021C01D0),
    ("ov003", 0x021C0E08, 0x021C102C),
    ("ov003", 0x021C115C, 0x021C1228),
    ("ov003", 0x021C12F0, 0x021C1388),
    ("ov003", 0x021C14C0, 0x021C1520),
    ("ov003", 0x021C15B8, 0x021C1794),
    ("ov003", 0x021C18B4, 0x021C192C),
    ("ov003", 0x021C1C38, 0x021C1CF0),
    ("ov003", 0x021C2580, 0x021C2628),
    ("ov003", 0x021C2760, 0x021C28B4),
    ("ov003", 0x021C3BC8, 0x021C4154),
    ("ov003", 0x021C479C, 0x021C4814),
    ("ov003", 0x021C6988, 0x021C6A0C),
    ("ov003", 0x021C7098, 0x021C7104),
    ("ov003", 0x021C750C, 0x021C7536),
    ("ov003", 0x021C7CAC, 0x021C7D10),
    ("ov003", 0x021CDD4C, 0x021CDDA8),
    ("ov003", 0x021CDE04, 0x021CDE44),
    ("ov003", 0x021CF310, 0x021CF31C),
    ("ov003", 0x021CF374, 0x021CF40C),
    ("ov003", 0x021CF75C, 0x021CF768),
    ("ov003", 0x021CF834, 0x021CF898),
    ("ov003", 0x021D0950, 0x021D1300),
    ("ov003", 0x021D2584, 0x021D2598),
    ("ov003", 0x021D25E4, 0x021D2660),
    ("ov003", 0x021D2738, 0x021D2768),
    ("ov003", 0x021D2A40, 0x021D2AAC),
    ("ov003", 0x021D2AD8, 0x021D2B1C),
    ("ov003", 0x021D2B38, 0x021D2C1C),
    ("ov003", 0x021D2D40, 0x021D2D78),
    ("ov003", 0x021D2FC4, 0x021D3424),
    ("ov003", 0x021D3E78, 0x021D6CA4),
    ("ov003", 0x021D6D34, 0x021D6D98),
    ("ov003", 0x021D6E40, 0x021D732C),
    ("ov003", 0x021DB3BC, 0x021DB3EC),
    ("ov003", 0x021DE730, 0x021DE740),
    ("ov003", 0x021E5060, 0x021E5084),
    ("ov003", 0x021E8C40, 0x021E8CC8),
    ("ov003", 0x021F0134, 0x021F01E0),
    ("ov003", 0x021F069C, 0x021F06B8),
    ("ov003", 0x021F4E24, 0x021F4E58),
    ("ov003", 0x021F591C, 0x021F5A1C),
    ("ov003", 0x021F5D84, 0x021F5E38),
    ("ov003", 0x021F7624, 0x021F7642),
    ("ov003", 0x021FB810, 0x021FB850),
    ("ov003", 0x021FDFCC, 0x021FE01C),
    ("ov003", 0x02204674, 0x02204724),
    ("ov003", 0x02204898, 0x022048B0),
    ("ov003", 0x02206304, 0x022065F8),
    ("ov003", 0x022078FC, 0x02207A06),
    ("ov003", 0x022087B4, 0x02208848),
    ("ov003", 0x0220CA44, 0x0220CBB4),
    ("ov003", 0x022116C8, 0x022118A0),
    ("ov003", 0x02214860, 0x02214904),
    ("ov003", 0x0221939C, 0x0221943C),
    ("ov003", 0x02219E78, 0x02219FC8),
    ("ov003", 0x022218B8, 0x022219BC),
    ("ov003", 0x022236B0, 0x02223758),
    ("ov003", 0x02231E08, 0x02231F50),
    ("ov003", 0x022345F4, 0x022348C0),
    ("ov003", 0x02235604, 0x02235700),
    ("ov003", 0x02236618, 0x022366A8),
    ("ov003", 0x0223686C, 0x02236958),
    ("ov003", 0x02237494, 0x02237554),
    ("ov003", 0x022378E4, 0x022379B8),
    ("ov003", 0x02239EF0, 0x0223A2A8),
    ("ov003", 0x0223C4E8, 0x0223C52C),
    ("ov003", 0x0223C824, 0x0223C838),
    ("ov003", 0x0223C9D0, 0x0223CA50),
    ("ov003", 0x02243A9C, 0x02243AA8),
    ("ov003", 0x02243B9C, 0x0224401C),
    ("ov003", 0x022460C0, 0x02246128),
    ("ov003", 0x02247ECC, 0x02247F40),
    ("ov003", 0x022481C0, 0x02248248),
    ("ov003", 0x0224A118, 0x0224A874),
    ("ov003", 0x0224AD94, 0x0224AE50),
    ("ov003", 0x0224AEB8, 0x0224AF10),
    ("ov003", 0x0224B094, 0x0224B184),
    ("ov003", 0x0224B7CC, 0x0224B9C8),
    ("ov003", 0x0224B9F0, 0x0224BA58),
    ("ov003", 0x0224BBB0, 0x0224BC10),
    ("ov003", 0x0224BC14, 0x0224D440),
    ("ov003", 0x0224E12C, 0x0224E200),
    ("ov003", 0x02253834, 0x02253864),
    ("ov003", 0x022538FC, 0x02253EC8),
    ("ov003", 0x022564EC, 0x02256F7C),
    ("ov003", 0x02258FA8, 0x02258FD0),
    ("ov003", 0x0225965C, 0x02259878),
    ("ov003", 0x022598A0, 0x022598CC),
    ("ov003", 0x02259994, 0x022599C8),
    ("ov003", 0x022599F8, 0x02259A50),
    ("ov003", 0x02259A9C, 0x02259ABE),
    ("ov003", 0x02259B88, 0x02259BC8),
    ("ov003", 0x0225A238, 0x0225A8B4),
    ("ov003", 0x0225BE1C, 0x0225BE2C),
    ("ov003", 0x0225BF24, 0x0225BF30),
    ("ov003", 0x0225C1F0, 0x0225C25C),
    ("ov003", 0x0225C81C, 0x0225C8F0),
    ("ov003", 0x0225D430, 0x0225D498),
    ("ov003", 0x02260E48, 0x02260EB0),
    ("ov003", 0x02260F08, 0x02261034),
    ("ov003", 0x022611F4, 0x0226126C),
    ("ov003", 0x022612B4, 0x02261324),
    ("ov003", 0x022625A4, 0x022628B8),
    ("ov003", 0x022651B8, 0x02265470),
    ("ov003", 0x022656DC, 0x02265768),
    ("ov003", 0x0225D6E0, 0x0225D73C),
    ("ov003", 0x02269048, 0x022690F0),
    ("ov003", 0x0226925C, 0x02269320),
    ("ov003", 0x022693C4, 0x022696DC),
    ("ov003", 0x0226A444, 0x0226A4F4),
    ("ov003", 0x0226AA04, 0x0226ABA4),
    ("ov003", 0x0226B93C, 0x0226B950),
    ("ov005", 0x022C5900, 0x022C5C00),
    ("ov005", 0x022CC6B4, 0x022CC790),
    ("ov005", 0x022DA6EC, 0x022DA7EC),
    ("ov005", 0x022DADC8, 0x022DAE08),
    ("ov005", 0x022DBF2C, 0x022DBF40),
    ("ov005", 0x022DC804, 0x022DCA00),
    ("ov005", 0x022DCB00, 0x022DCED0),
    ("ov005", 0x022E0050, 0x022E0080),
    ("ov005", 0x022F0524, 0x022F05C0),
    ("ov005", 0x022F1BB8, 0x022F2248),
    ("ov005", 0x022F28D0, 0x022F2948),
    ("ov005", 0x022F3430, 0x022F3B94),
    ("ov005", 0x02307A2C, 0x02307A88),
    ("ov005", 0x02308478, 0x023087D0),
    ("ov005", 0x0230898C, 0x02308E18),
    ("ov005", 0x0230AC70, 0x0230AD10),
    ("ov005", 0x0230C068, 0x0230C224),
    ("ov005", 0x0230C764, 0x0230CAB0),
    ("ov005", 0x0230E448, 0x0230EC04),
    ("ov005", 0x0230F2FC, 0x0230F320),
    ("ov005", 0x02310888, 0x02310918),
    ("ov005", 0x023139D0, 0x02313C98),
    ("ov005", 0x02316978, 0x023169B4),
    ("ov005", 0x02320B38, 0x02320BBA),
    ("ov005", 0x02321F84, 0x02321FA8),
    ("ov005", 0x02328CF0, 0x02328D58),
    ("ov005", 0x0232A310, 0x0232A32C),
    ("ov005", 0x0232AF40, 0x0232AFD0),
    ("ov005", 0x0232D878, 0x0232D8FA),
    ("ov005", 0x02335830, 0x02335A84),
    ("ov005", 0x0234174C, 0x023419A4),
    ("ov005", 0x023430B0, 0x023431F4),
    ("ov005", 0x02343260, 0x023433B0),
    ("ov005", 0x023464C0, 0x02346638),
    ("ov005", 0x023466C8, 0x02346B8C),
    ("ov005", 0x02346CA0, 0x02346FA8),
    ("ov005", 0x0234719C, 0x02347230),
    ("ov005", 0x02347318, 0x023475F8),
    ("ov005", 0x02347DD4, 0x02347E18),
    ("ov005", 0x023481BC, 0x023481D4),
    ("ov005", 0x02349FCC, 0x0234A0A0),
    ("ov005", 0x02350CC8, 0x02350E56),
    ("ov005", 0x023511FC, 0x02351294),
    ("ov005", 0x023512D4, 0x02351450),
    ("ov005", 0x02351484, 0x02351508),
    ("ov005", 0x02352638, 0x023526C4),
    ("ov005", 0x02355F60, 0x02355F74),
    ("ov005", 0x02357E88, 0x02358040),
    ("ov005", 0x0235A6A8, 0x0235A704),
    ("ov005", 0x0235A9D8, 0x0235AA3C),
    ("ov005", 0x0235AAE4, 0x0235AFC0),
    ("ov005", 0x0235C2DC, 0x0235C390),
    ("ov005", 0x0235DDD4, 0x0235DFB0),
    ("ov005", 0x023628E0, 0x02362A5C),
    ("ov005", 0x02367A0C, 0x02367C00),
    ("ov005", 0x023681DC, 0x023683B0),
    ("ov005", 0x023683E8, 0x02368614),
    ("ov005", 0x023686C0, 0x023688D8),
    ("ov005", 0x0236A438, 0x0236A49C),
    ("ov005", 0x02374AE8, 0x02374BD2),
    ("ov005", 0x023804D0, 0x0238059C),
    ("ov005", 0x023830F4, 0x023832B4),
    ("ov005", 0x02384944, 0x02384B2C),
    ("ov005", 0x02388380, 0x02388398),
    ("ov005", 0x02390178, 0x023907B0),
    ("ov005", 0x023909A4, 0x02390A70),
    ("ov005", 0x023914B8, 0x02391590),
    ("ov006", 0x02155BB8, 0x02155FC4),
    ("ov006", 0x02156B88, 0x02156E90),
    ("ov006", 0x02156FB4, 0x02157138),
    ("ov006", 0x021574E4, 0x02157FA8),
    ("ov006", 0x02158F6C, 0x0215935C),
    ("ov006", 0x02159C70, 0x02159C9C),
    ("ov006", 0x02159CC4, 0x02159CE4),
    ("ov006", 0x0215A350, 0x0215ADFC),
    ("ov006", 0x0215CFE0, 0x0215D07C),
    ("ov006", 0x0215D738, 0x0215D7B8),
    ("ov006", 0x0215E0C0, 0x0215E13C),
    ("ov006", 0x0215EE28, 0x0215F46C),
    ("ov006", 0x0215F85C, 0x0215FA7C),
    ("ov006", 0x02164D18, 0x02164FD4),
    ("ov006", 0x021883C4, 0x0218861C),
    ("ov006", 0x0218DFDC, 0x0218E01C),
    ("ov006", 0x0218E29C, 0x0218E2F8),
    ("ov006", 0x0218E460, 0x0218E4F0),
    ("ov006", 0x0218F604, 0x0218F690),
    ("ov006", 0x0218FC70, 0x0218FC90),
    ("ov006", 0x02191F94, 0x021924D0),
    ("ov006", 0x02192694, 0x021926B4),
    ("ov007", 0x0214E8A0, 0x0214EA38),
    ("ov007", 0x0214EAB8, 0x0214EF50),
    ("ov007", 0x021538D4, 0x02153C38),
    ("ov007", 0x0215402C, 0x0215418C),
    ("ov007", 0x021545C4, 0x021546A8),
    ("ov007", 0x02154D44, 0x02155288),
    ("ov007", 0x02156B88, 0x02157000),
    ("ov007", 0x02158B90, 0x02159684),
    ("ov007", 0x0215AD24, 0x0215AF8C),
    ("ov007", 0x0215CB28, 0x0215CB74),
    ("ov008", 0x02151944, 0x02151A60),
    ("ov008", 0x021541F0, 0x02154690),
    ("ov008", 0x02154E44, 0x02155118),
    ("ov008", 0x02155C9C, 0x02155F08),
    ("ov008", 0x0215693C, 0x02156CB4),
    ("ov008", 0x0215DD60, 0x0215DDAC),
    ("ov008", 0x021615D0, 0x021615FC),
    ("ov010", 0x0214DA10, 0x0214DB10),
    ("ov010", 0x0214DD6C, 0x0214DE78),
    ("ov010", 0x02157B5C, 0x02157C4C),
    ("ov011", 0x02141708, 0x02141850),
    ("ov011", 0x02141D10, 0x021425F0),
    ("ov011", 0x02143D74, 0x021446F8),
    ("ov013", 0x0214EA58, 0x0214EB28),
    ("ov013", 0x02151688, 0x02151798),
    ("ov018", 0x021575BC, 0x02157838),
    ("ov018", 0x02158EB8, 0x02159F48),
    ("ov018", 0x0215B4CC, 0x0215B818),
    ("ov021", 0x02158C5C, 0x0215962C),
    ("ov021", 0x0215BD74, 0x0215C670),
    ("ov025", 0x0214CFEC, 0x0214D1B4),
    ("ov025", 0x0214DF18, 0x0214E1D0),
    ("ov028", 0x0214C8BC, 0x0214CA5C),
    ("ov028", 0x0214F9C0, 0x0214FA80),
    ("ov028", 0x0214FCAC, 0x0214FEC0),
    ("ov028", 0x021500F8, 0x021501DC),
    ("ov028", 0x021502E4, 0x021504E0),
    ("ov028", 0x021504F4, 0x021505A0),
    ("ov028", 0x0215086C, 0x02150988),
    ("ov028", 0x0215161C, 0x02151664),
    ("ov028", 0x021517F0, 0x0215185C),
    ("ov028", 0x02152698, 0x02152750),
    ("ov028", 0x02152A1C, 0x02154140),
    ("ov029", 0x0215CC44, 0x0215D188),
    ("ov029", 0x0215D414, 0x0215D4E8),
    ("ov029", 0x02161D80, 0x021629A8),
    ("ov029", 0x02163118, 0x02163568),
    ("ov029", 0x02165ED0, 0x02166584),
    ("ov029", 0x02166834, 0x021668D4),
    ("ov029", 0x02166AC0, 0x02166C4C),
    ("ov029", 0x02166F44, 0x021670CC),
    ("ov029", 0x02167E14, 0x021681FC),
    ("ov029", 0x02168B78, 0x02168D34),
    ("ov029", 0x0216919C, 0x02169FB8),
    ("ov029", 0x0216A2B4, 0x0216A5B4),
    ("ov029", 0x0216A684, 0x0216AA0C),
    ("ov029", 0x0217049C, 0x02170AC8),
    ("ov029", 0x02170F2C, 0x02171D48),
    ("ov029", 0x0217327C, 0x02173308),
    ("ov029", 0x02173E20, 0x02174068),
    ("ov029", 0x02174194, 0x02174B48),
    ("ov029", 0x021751C8, 0x02175644),
    ("ov029", 0x02175E78, 0x0217690C),
    ("ov029", 0x021772DC, 0x02177708),
    ("ov031", 0x0215CD5C, 0x0215CED8),
    ("ov031", 0x0215D0A8, 0x0215D46C),
    ("ov031", 0x0215E708, 0x0215F804),
    ("ov031", 0x021629E8, 0x02166AC4),
    ("ov031", 0x02166B24, 0x02167A5C),
    ("ov031", 0x02167C50, 0x02167DA4),
    ("ov031", 0x02167E08, 0x021687D0),
    ("ov031", 0x02168898, 0x021688B4),
    ("ov031", 0x021688DC, 0x021688F8),
    ("ov031", 0x02168920, 0x0216893C),
    ("ov031", 0x02168F24, 0x02168F34),
    ("ov031", 0x021690B4, 0x021690E4),
    ("ov031", 0x02169824, 0x02169AFC),
    ("ov031", 0x02169E64, 0x0216A0F4),
    ("ov031", 0x0216AB44, 0x0216AC08),
    ("ov031", 0x0216AC20, 0x0216AEE4),
    ("ov031", 0x0216AFBC, 0x0216B424),
    ("ov031", 0x0216BB10, 0x0216C3B0),
    ("ov031", 0x0216CB38, 0x0216D7EC),
    ("ov031", 0x021704E4, 0x02170568),
    ("ov031", 0x021714A4, 0x0217157C),
    ("ov031", 0x0217173C, 0x02171AD0),
    ("ov031", 0x02172B70, 0x02172B80),
    ("ov031", 0x02172E48, 0x02173048),
    ("ov031", 0x02173194, 0x02173238),
    ("ov031", 0x02173260, 0x02173428),
    ("ov031", 0x02173440, 0x02173534),
    ("ov031", 0x02173664, 0x021737C4),
    ("ov031", 0x02173980, 0x02173FA0),
    ("ov031", 0x02174280, 0x021742B0),
    ("ov031", 0x02174414, 0x021763D4),
    ("ov031", 0x02176820, 0x02176D2C),
    ("ov031", 0x02176E50, 0x021774BC),
    ("ov031", 0x021777F0, 0x02177A2C),
    ("ov031", 0x02178E18, 0x02179440),
    ("ov032", 0x0215FE90, 0x0216015C),
    ("ov032", 0x02160A70, 0x02160AAC),
    ("ov032", 0x02161338, 0x02161484),
    ("ov034", 0x0215E980, 0x0215E9CC),
    ("ov035", 0x0215DD60, 0x0215E4B4),
    ("ov035", 0x0215E6F0, 0x0215E770),
    ("ov035", 0x02164184, 0x0216421C),
    ("ov035", 0x021650C8, 0x0216518C),
    ("ov042", 0x0215D7CC, 0x0215D808),
    ("ov042", 0x0215D9FC, 0x0215DFD4),
    ("ov042", 0x0215E81C, 0x0215FE20),
    ("ov042", 0x021607E4, 0x02160A88),
    ("ov042", 0x02161904, 0x02161D84),
    ("ov044", 0x0214EE3C, 0x0214FB0C),
    ("ov045", 0x0214EE14, 0x0214FAA0),
    ("ov046", 0x0214CF84, 0x0214D25C),
    ("ov046", 0x0214DD68, 0x0214FABC),
    ("ov003", 0x0225B160, 0x0225B298),
    ("ov003", 0x0225B6A0, 0x0225B6FC),
])
def test_menu_destinations(module, first, end):
    assert cp.ownership(module, cp.Symbol(first - 4), 4) == "unclassified"
    assert cp.ownership(module, cp.Symbol(first), end - first) == "game"
    assert cp.ownership(module, cp.Symbol(end), 4) == "unclassified"
    with pytest.raises(ValueError, match="crosses"):
        cp.ownership(module, cp.Symbol(first - 4), 8)
    with pytest.raises(ValueError, match="crosses"):
        cp.ownership(module, cp.Symbol(end - 4), 8)


@pytest.mark.parametrize("first,end", [
    (0x021C6B00, 0x021C6D8E),
    (0x021C6D90, 0x021C6DD6),
    (0x021C6DD8, 0x021C6E96),
    (0x021C6E98, 0x021C6EBA),
    (0x021C75DC, 0x021C7626),
    (0x021C7628, 0x021C7654),
    (0x021CF538, 0x021CF582),
    (0x021CF5BC, 0x021CF612),
    (0x02214DE8, 0x0221500C),
    (0x02214DC0, 0x02214DE6),
    (0x021D2148, 0x021D2168),
    (0x021D2094, 0x021D2146),
    (0x022386F0, 0x0223872A),
    (0x0223872C, 0x022387BC),
])
def test_thumb_ranges_with_halfword_padding(first, end):
    # Only one halfword of alignment separates adjacent Thumb ranges.
    assert cp.ownership("ov003", cp.Symbol(first - 2), 2) == "unclassified"
    assert cp.ownership("ov003", cp.Symbol(first), end - first) == "game"
    assert cp.ownership("ov003", cp.Symbol(end), 2) == "unclassified"
    with pytest.raises(ValueError, match="crosses"):
        cp.ownership("ov003", cp.Symbol(end - 2), 4)


def test_story_cursor_helpers():
    for start, size in ((0x02167960, 0xFC), (0x02167C50, 0x3C), (0x02167CA8, 0x10)):
        assert cp.ownership("ov031", cp.Symbol(start), size) == "game"


def test_crossing_boundary():
    with pytest.raises(ValueError, match="crosses"):
        cp.ownership("main", cp.Symbol(0x020310E0), 8)


def test_symbol_kinds_and_ambiguity(tmp_path, monkeypatch):
    monkeypatch.setattr(cp, "MODULES", ("main",))
    path = tmp_path / "symbols.txt"
    path.write_text(
        "BuildInfo kind:data(any) addr:0x02000b88\n"
        "Table kind:data(any) addr:0x02000b90\n"
        "Start kind:function(thumb,size=0x0,unknown) addr:0x02000c5c\n"
    )
    symbols = cp.read_symbols(tmp_path)
    assert ("main", "Table") not in symbols
    assert cp.ownership("main", symbols["main", "BuildInfo"], 212) == "metadata"
    assert symbols["main", "Start"].unknown_size
    path.write_text(path.read_text() * 2)
    with pytest.raises(ValueError, match="ambiguous"):
        cp.read_symbols(tmp_path)
    path.write_text("Body kind:function(arm,size=0x4) bad\n")
    with pytest.raises(ValueError, match="malformed"):
        cp.read_symbols(tmp_path)


@pytest.mark.parametrize("scope", ["unit", "report"])
def test_stale_counts(scope):
    entry = unit("src/main/test")
    report = {"units": [entry], "measures": entry["measures"].copy()}
    (entry if scope == "unit" else report)["measures"]["matched_code"] = "33"
    with pytest.raises(ValueError, match="matched_code"):
        cp.summarize(report, {("main", "Entry"): cp.Symbol(0x020180D0)})


def test_unmapped_and_missing_entries():
    assert cp.module_name("src/ov016_transition/test") == "ov016"
    with pytest.raises(ValueError, match="identify module"):
        cp.module_name("other/test")
    entry = unit("src/main/test")
    report = {"units": [entry], "measures": entry["measures"]}
    symbols = {("main", "Entry"): cp.Symbol(0x020180D0)}
    with pytest.raises(ValueError, match="absent"):
        cp.summarize({"units": []}, symbols)
    with pytest.raises(ValueError, match="missing or duplicate"):
        cp.summarize(report, {})
    report["units"].append(entry)
    with pytest.raises(ValueError, match="missing or duplicate"):
        cp.summarize(report, symbols)


SITE = "from:0x1000 kind:arm_call_thumb to:0x1012 module:main"
BLX = struct.pack("<I", 0xFB000002)


def test_transition_call_sites():
    assert cp.transition_sites(BLX, 0x1000, 0x1012, SITE) == {0x1000}
    assert not cp.transition_sites(BLX, 0x2000, 0x1012, "")
    with pytest.raises(ValueError, match="duplicate transition"):
        cp.transition_sites(BLX, 0x1000, 0x1012, SITE + "\n" + SITE)


@pytest.mark.parametrize(
    "image,relocs",
    [
        (BLX, ""),
        (BLX, SITE.replace("main", "ov016")),
        (BLX, SITE + " add:0x2"),
        (struct.pack("<I", 0xEB000002), SITE),
        (bytes(4), SITE),
    ],
)
def test_unconfirmed_transition(image, relocs):
    with pytest.raises(ValueError, match="mismatch at 0x1000"):
        cp.transition_sites(image, 0x1000, 0x1012, relocs)


def test_transition_ranges():
    sym = cp.Symbol(0x1000, mode="arm", size=12, transition=True)
    assert cp.transition_callers({"A": sym}, {0x1008, 0x1000}) == {
        "A": [0x1000, 0x1008]
    }
    assert cp.ownership("ov018", sym, 12) == "game"
    with pytest.raises(ValueError, match="size differs"):
        cp.ownership("ov018", sym, 16)
    with pytest.raises(ValueError, match="one transition caller"):
        cp.transition_callers({"A": sym}, {0x100C})
    with pytest.raises(ValueError, match="one transition caller"):
        cp.transition_callers({"A": sym, "B": sym}, {0x1004})


@pytest.mark.parametrize("mode,unknown", [("thumb", False), ("arm", True)])
def test_transition_requires_known_arm_function(mode, unknown):
    sym = cp.Symbol(0x1000, mode=mode, size=8, unknown_size=unknown)
    with pytest.raises(ValueError, match="unverified"):
        cp.transition_callers({"A": sym}, {0x1000})


def test_overlay_table_order():
    table = b"".join(struct.pack("<II", i, 0) for i in reversed(range(50)))
    assert cp.overlay_ids(table) == list(reversed(range(50)))
    with pytest.raises(ValueError, match="50 overlay"):
        cp.overlay_ids(table[:-8])
    with pytest.raises(ValueError, match="cover IDs"):
        cp.overlay_ids(table[:8] + table[:-8])
