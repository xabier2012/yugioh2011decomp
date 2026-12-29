"""Small independent checks for shift calculations. Run with python -m pytest tools/test_shift.py."""

import struct

import pytest
from check_shift import (
    AI_FUSION_CALLS,
    AI_SCORE_CALLS,
    AI_SCORE_POINTERS,
    GX_DMA_SITES,
    Layout,
    check_ai_fusion_calls,
    check_ai_score_calls,
    check_ai_turn_calls,
    check_callbacks,
    check_caption_pointers,
    check_duel_clock_relocations,
    check_duel_frame_relocations,
    check_effect_tables,
    check_gx_dma,
    check_main_indices,
    check_main_oam,
    check_module,
    check_target_rules,
    check_thumb_call_counts,
    destination,
    expected_layout,
)
from fix_header_crc import SECURE_AREA_CRC, crc16, secure_crc


def test_secure_crc_with_opaque_prefix():
    # Simulate the encrypted prefix with bytes unavailable to the build.
    prefix = bytes(range(256)) * 8
    base = bytearray(0x8000)
    struct.pack_into("<I", base, 0x20, 0x4000)
    struct.pack_into("<H", base, SECURE_AREA_CRC, crc16(prefix + base[0x4800:]))
    edited = base.copy()
    edited[0x4800] = 1
    edited[0x4B98] = 0x80
    edited[0x7FFF] = 0x42
    assert secure_crc(base, edited) == crc16(prefix + edited[0x4800:])
    edited[0x47FF] = 1
    with pytest.raises(ValueError):
        secure_crc(base, edited)


@pytest.mark.parametrize("kind, address, instruction, target", [
    ("arm_call", 0x1000, 0xEBFFFFFE, 0x1000),
    ("arm_call_thumb", 0x1000, 0xFB000000, 0x100A),
    ("thumb_call", 0x1002, 0xFFFEF7FF, 0x1002),
    ("thumb_call_arm", 0x1002, 0xE800F000, 0x1004),
])
def test_branch_destination(kind, address, instruction, target):
    assert destination(kind, address, instruction) == target


def test_effect_tables_check_sorted_ids_and_all_five_callback_columns():
    start = 0x02140000
    base = start + 64
    tables = [(base, 2)]
    target = start + 1
    row = struct.pack("<6I", 7, target, 0, target, 0, target)
    image = bytes(64) + row * 2
    records = {base + i: ("load", target, "overlay(3)") for i in (4, 12, 20, 28, 36, 44)}
    check_effect_tables(start, image, records, tables)  # Multiple effects may share a CID.
    for bad in (0, 6, 0x4000):
        with pytest.raises(SystemExit, match="CID"):
            check_effect_tables(start, image[:-24] + struct.pack("<I", bad) + row[4:], records, tables)
    for entry in (None, ("load", target, "main"), ("load", target + 2, "overlay(3)")):
        with pytest.raises(SystemExit, match="Thumb load"):
            check_effect_tables(start, image, {**records, base + 44: entry}, tables)
    for bad in (target - 1, start - 1, base + 1):
        replacement = {base + 44: ("load", bad, "overlay(3)")}
        with pytest.raises(SystemExit, match="Thumb load"):
            check_effect_tables(start, image[:-4] + struct.pack("<I", bad), records | replacement, tables)


def test_target_rules_include_duplicate_ids_and_both_special_keys():
    start = 0x02141700
    base = start + 64
    callback = start + 1
    records = {base + 4 + 12 * i: ("load", callback, "overlay(3)") for i in range(4)}

    def verify(keys=(7, 7, 0xFFFE, 0xFFFF), target=callback, pointers=records):
        rows = b"".join(struct.pack("<HhII", cid, -1, target, 2) for cid in keys)
        check_target_rules(start, bytes(64) + rows, pointers, base, 4)

    verify()
    for bad in (0, 6, 0x4000):
        with pytest.raises(SystemExit, match="CID"):
            verify((7, bad, 0xFFFE, 0xFFFF))
    for keys in ((7, 7, 8, 0xFFFF), (7, 7, 0xFFFE, 0xFFFE)):
        with pytest.raises(SystemExit, match="special key"):
            verify(keys)
    for bad in (start - 1, start, 0x0226C211):
        with pytest.raises(SystemExit, match="Thumb"):
            verify(target=bad)
    for site in records:
        with pytest.raises(SystemExit, match="pointer"):
            verify(pointers={**records, site: ("load", callback, "main")})


@pytest.mark.parametrize("owner", ["overlay(3)", "overlay(5)"])
def test_thumb_call_counts(owner):
    site = 0x02340002
    image = struct.pack("<HHH", 0, 0xF000, 0xF800)
    counts = {site + 4: 1}
    records = {site: ("thumb_call", site + 4, owner)}
    check_thumb_call_counts(site - 2, image, records, counts, owner)
    for bad in ({}, {site: ("thumb_call", site + 4, "main")}):
        with pytest.raises(SystemExit, match=f"{site:#010x}"):
            check_thumb_call_counts(site - 2, image, bad, counts, owner)
    with pytest.raises(SystemExit, match="calls to"):
        check_thumb_call_counts(site - 2, bytes(6), records, counts, owner)


@pytest.mark.parametrize("growth,wrapper_growth", [(24, 0), (20, 20), (36, 36)])
def test_ai_score_crossings(growth, wrapper_growth):
    start = 0x0235E000
    image = bytearray(max(site for site, _ in AI_SCORE_CALLS) + growth + 4 - start)
    records = {}
    for site, target in AI_SCORE_CALLS:
        offset = site + growth - start
        destination_address = target + wrapper_growth if target == 0x0235DF74 else target
        delta = destination_address - (site + growth + 4)
        struct.pack_into("<HH", image, offset, 0xF000 | ((delta >> 12) & 0x7FF), 0xF800 | ((delta >> 1) & 0x7FF))
        records[site] = ("thumb_call", target, "overlay(5)")
    for site in AI_SCORE_POINTERS:
        struct.pack_into("<I", image, site + growth - start, 0x0235DF75 + wrapper_growth)
        records[site] = ("load", 0x0235DF75, "overlay(5)")
    check_ai_score_calls(start, image, growth, records, wrapper_growth=wrapper_growth)
    # Moving the whole overlay preserves relative calls but changes absolute callbacks.
    delta = 0x80
    with pytest.raises(SystemExit, match="AI scoring callback"):
        check_ai_score_calls(start + delta, image, growth, records, wrapper_growth=wrapper_growth, base_delta=delta)
    shifted = image.copy()
    for site in AI_SCORE_POINTERS:
        struct.pack_into("<I", shifted, site + growth - start, 0x0235DF75 + wrapper_growth + delta)
    check_ai_score_calls(start + delta, shifted, growth, records, wrapper_growth=wrapper_growth, base_delta=delta)
    for site in records:
        with pytest.raises(SystemExit, match=f"ov005 scoring {site:#010x}"):
            check_ai_score_calls(start, image, growth, {k: v for k, v in records.items() if k != site},
                                 wrapper_growth=wrapper_growth)
        broken = image.copy()
        broken[site + growth - start] ^= 1
        with pytest.raises(SystemExit, match="AI scoring"):
            check_ai_score_calls(start, broken, growth, records, wrapper_growth=wrapper_growth)
    with pytest.raises(SystemExit, match="AI scoring BL"):
        check_ai_score_calls(start, image, 0)


def test_ai_turn_checks_backward_call_after_score_and_overlay_growth():
    site, target = 0x0238B2AE, 0x022DBBEC
    offset = site - 0x022C5900
    original = bytearray(offset + 4)
    image = bytearray(offset + 40)
    for data, growth in ((original, 0), (image, 36)):
        delta = target - site - growth - 4
        struct.pack_into("<HH", data, offset + growth, 0xF000 | ((delta >> 12) & 0x7FF), 0xF800 | ((delta >> 1) & 0x7FF))
    records = {site: ("thumb_call", target, "overlay(5)")}
    ranges = [(site, site + 4, 1)]
    check_ai_turn_calls(original, image, 36, records, base_delta=128, ranges=ranges)
    with pytest.raises(SystemExit, match="ov005 turn"):
        check_ai_turn_calls(original, image, 36, {}, ranges=ranges)
    image[-4:] = original[-4:]
    with pytest.raises(SystemExit, match="AI turn destination"):
        check_ai_turn_calls(original, image, 36, records, ranges=ranges)


def test_fusion_calls_crossing_score_growth():
    start = 0x02313A00
    image = bytearray(0x30000)
    records = {}
    for site, target in AI_FUSION_CALLS:
        moved = target + 36 if site in (0x02313ADC, 0x02313B7C, 0x02313BA6, 0x023421EC, 0x02342214) else target
        delta = moved - site - 4
        struct.pack_into("<HH", image, site - start, 0xF000 | ((delta >> 12) & 0x7FF), 0xF800 | ((delta >> 1) & 0x7FF))
        records[site] = ("thumb_call", target, "overlay(5)")
    check_ai_fusion_calls(start, image, 36, records)
    check_ai_fusion_calls(start + 0x80, image, 36, records, base_delta=0x80)
    with pytest.raises(SystemExit, match="AI fusion destination at 0x02313adc"):
        check_ai_fusion_calls(start, image)
    for site in (0x023421EC, 0x02342214):
        broken = image.copy()
        broken[site - start] ^= 1
        with pytest.raises(SystemExit, match=f"AI fusion destination at {site:#010x}"):
            check_ai_fusion_calls(start, broken, 36, records)
    del records[0x02313ADC]
    with pytest.raises(SystemExit, match="ov005 fusion 0x02313adc"):
        check_ai_fusion_calls(start, image, 36, records)


def test_duel_clock_checks_thumb_calls_and_shared_literals():
    start = 0x02141700
    # Two Thumb LDRs at different alignments share +12. The last LDR reads a constant.
    image = struct.pack("<6H2I", 0x4802, 0xF000, 0xF800, 0x4901, 0x4A01, 0x4770, 0x0229DD14, 0xFFFF)
    ranges = [(start, start + 12)]
    records = {start + 2: ("thumb_call", start + 6, "overlay(3)"),
               start + 12: ("load", 0x0229DD14, "overlay(3)")}
    check_duel_clock_relocations(start, image, records, ranges)
    for site, (kind, target, owner) in records.items():
        for replacement in (None, (kind, target + 4, owner), (kind, target, "main"), ("arm_call", target, owner)):
            broken = records.copy()
            if replacement is None:
                del broken[site]
            else:
                broken[site] = replacement
            with pytest.raises(SystemExit, match=f"duel clock {site:#010x}"):
                check_duel_clock_relocations(start, image, broken, ranges)
    with pytest.raises(SystemExit, match="literal outside overlay"):
        check_duel_clock_relocations(start, image[:-1], records, ranges)


def test_duel_clock_switches_to_arm_and_calls_main():
    start = 0x02141700
    image = struct.pack("<5H", 0x4770, 0xF000, 0xE800, 0xF7FF, 0xFFF9)
    ranges = [(start, start + len(image))]
    records = {start + 2: ("thumb_call_arm", start + 4, "overlay(3)"),
               start + 6: ("thumb_call", start - 4, "main")}
    check_duel_clock_relocations(start, image, records, ranges)
    for site, replacement in ((start + 2, ("thumb_call", start + 6, "overlay(3)")),
                              (start + 6, ("thumb_call", start - 4, "overlay(3)"))):
        with pytest.raises(SystemExit, match=f"duel clock {site:#010x}"):
            check_duel_clock_relocations(start, image, {**records, site: replacement}, ranges)
    with pytest.raises(SystemExit, match="truncated Thumb call"):
        check_duel_clock_relocations(start, image, records, [(start, start + 4)])
    with pytest.raises(SystemExit, match="invalid Thumb call"):
        check_duel_clock_relocations(start, image[:-2] + bytes(2), records, ranges)


def test_duel_frame_requires_calls_and_ram_literals():
    start = 0x02141700
    image = struct.pack(
        "<8I",
        0xEBFFFFFE,  # BL to self
        0xFB000000,  # BLX to start + 14
        0xE59F0008,  # LDR from start + 24
        0xE59F0008,  # LDR from start + 28 (I/O constant)
        0xE51F0004,  # LDR from start + 20
        0x02142000, 0x020B8E8C, 0x04000000,
    )
    ranges = [(start, start + 20)]
    records = {
        start: ("arm_call", start, "overlay(3)"),
        start + 4: ("arm_call_thumb", start + 14, "overlay(3)"),
        start + 20: ("load", 0x02142000, "overlay(3)"),
        start + 24: ("load", 0x020B8E8C, "main"),
    }
    check_duel_frame_relocations(start, image, records, ranges)
    for site, (kind, target, owner) in records.items():
        broken = records.copy()
        del broken[site]
        for replacement in (None, ("arm_branch", target, owner), (kind, target + 4, owner),
                            (kind, target, "overlay(5)")):
            if replacement:
                broken[site] = replacement
            with pytest.raises(SystemExit, match=f"ov003 duel frame {site:#010x}"):
                check_duel_frame_relocations(start, image, broken, ranges)


def test_duel_frame_rejects_literal_before_overlay():
    start = 0x02141700
    image = struct.pack("<I", 0xE51F000C)
    with pytest.raises(SystemExit, match="literal outside overlay"):
        check_duel_frame_relocations(start, image, {}, [(start, start + 4)])


def test_main_packed_indices_move_without_relocation():
    start = 0x020AAD50
    original = bytearray(0x020AE7BC - start)
    for i in range(256):
        struct.pack_into("<H", original, 2 * i, ((i >> 4) << 8) | (i & 15))
    for row, (step, first) in enumerate(((1, 0), (5, 1), (3, 5), (7, 0))):
        for i in range(16):
            original[0x020AE77C - start + row * 16 + i] = (step * i + first) % 16

    shifted = bytes(96) + original
    layout = Layout("shift", {})
    check_main_indices(start, original, shifted, layout)
    for address in (0x020AADA4, 0x020AADA8, 0x020AADAC, 0x020AE7A8):
        broken = bytearray(shifted)
        broken[address - start + 96] += 96
        with pytest.raises(SystemExit, match=f"index table word {address:#010x}"):
            check_main_indices(start, original, broken, layout)


@pytest.mark.parametrize("module", GX_DMA_SITES)
def test_gx_dma_pointers_follow_main_data(module):
    sites = GX_DMA_SITES[module]
    start = min(sites)
    original = bytearray(max(sites) - start + 4)
    shifted = bytearray(len(original) + 64)
    layout = Layout("shift", {})
    for site in sites:
        offset = site - start
        struct.pack_into("<I", original, offset, 0x020AEA38)
        move = 64 if module in ("main", "ov001") and site != 0x02015F98 else 0
        struct.pack_into("<I", shifted, offset + move, 0x020AEA38 + 96)
    check_gx_dma(module, start, original, shifted, layout)
    for site in sites:
        wrong = shifted.copy()
        wrong[site - start + layout.offset(module, site)] ^= 1
        with pytest.raises(SystemExit, match=f"GX DMA pointer {site:#010x}"):
            check_gx_dma(module, start, original, wrong, layout)


def test_caption_literals_precede_main_growth():
    start = 0x020030EC
    original = bytearray(0x02007954 - start)
    shifted = original.copy()
    sites = {
        0x020030EC: (0x020B2468, 96), 0x02003188: (0x020A278C, 96),
        0x0200318C: (0x0209B514, 64), 0x02003190: (0x020B258C, 96),
        0x020031A4: (0x020B258C, 96), 0x020031A8: (0x020B2590, 96),
        0x02003258: (0x020B258C, 96), 0x0200325C: (0x0209B514, 64),
        0x02003260: (0x020A2798, 96), 0x020032A0: (0x020B258C, 96),
        0x020032A4: (0x020A28B0, 96), 0x02003334: (0x020B2468, 96),
        0x02003338: (0x020A27A4, 96), 0x0200333C: (0x0209B514, 64),
        0x02003340: (0x020B258C, 96), 0x02003360: (0x020B258C, 96),
        0x02003364: (0x020B2468, 96), 0x0200340C: (0x020B2574, 96),
        0x02003410: (0x020B2468, 96), 0x02003428: (0x020B2468, 96),
        0x02003434: (0x020B2574, 96), 0x02003480: (0x020B2468, 96),
        0x0200382C: (0x020B2468, 96), 0x02003838: (0x0209B494, 64),
        0x02003B34: (0x020B2468, 96), 0x02003B3C: (0x0209B494, 64),
        0x02003E04: (0x020B2468, 96), 0x02003E14: (0x0209B4D4, 64),
        0x020042A8: (0x020B2468, 96), 0x020042AC: (0x020B25B4, 96),
        0x020042B0: (0x020B258C, 96), 0x020042B4: (0x020B25CC, 96),
        0x02004604: (0x020B2468, 96), 0x02004968: (0x020B2468, 96),
        0x02004C54: (0x020B2468, 96), 0x02004C58: (0x020B25B4, 96),
        0x02004C5C: (0x020B258C, 96), 0x02004C60: (0x020B25CC, 96),
        0x02004FB0: (0x020B2468, 96), 0x02005314: (0x020B2468, 96),
        0x02005600: (0x020B2468, 96), 0x02005604: (0x020B25B4, 96),
        0x02005608: (0x020B258C, 96), 0x0200560C: (0x020B25CC, 96),
        0x0200595C: (0x020B2468, 96), 0x02005CC0: (0x020B2468, 96),
        0x02005E9C: (0x020B2468, 96), 0x02005F38: (0x020B2468, 96),
        0x02005F84: (0x020B2468, 96), 0x02005FB4: (0x020B2468, 96),
        0x02005FEC: (0x020B2468, 96), 0x02006088: (0x020B2468, 96),
        0x02006270: (0x020B2468, 96), 0x02006548: (0x020B2468, 96),
        0x0200654C: (0x0212406C, 128), 0x02006550: (0x02005E71, 0),
        0x02006554: (0x02005F89, 0), 0x02006B78: (0x020B2468, 96),
        0x02006E3C: (0x020B2468, 96), 0x02006E5C: (0x02005E71, 0),
        0x02006E7C: (0x02005EA1, 0), 0x02006ED4: (0x02005EA5, 0),
        0x02006ED8: (0x02005E71, 0), 0x02006FA4: (0x02005ED5, 0),
        0x02006FA8: (0x02005E71, 0), 0x02006FE4: (0x020B2468, 96),
        0x02006FE8: (0x02005F89, 0), 0x020070B4: (0x02005FB9, 0),
        0x020070B8: (0x02005F89, 0), 0x020070D4: (0x02005FF1, 0),
        0x02007270: (0x02006021, 0), 0x02007274: (0x02005FF1, 0),
        0x020072A4: (0x020B2468, 96), 0x020072A8: (0x02003FC1, 0),
        0x02007320: (0x020B2468, 96), 0x02007324: (0x02003FC1, 0),
        0x020073D8: (0x020B2468, 96), 0x020073DC: (0x0200496D, 0),
        0x020073E0: (0x02003FC1, 0), 0x02007410: (0x020B2468, 96),
        0x02007414: (0x02005319, 0), 0x02007420: (0x02007425, 0),
        0x02007468: (0x02005EA1, 0), 0x020074AC: (0x02005EA1, 0),
        0x020074B0: (0x020B2468, 96), 0x020074FC: (0x02005EA1, 0),
        0x02007500: (0x020B2468, 96), 0x02007568: (0x02005EA1, 0),
        0x020075A4: (0x02005EA1, 0), 0x02007614: (0x0200608D, 0),
        0x02007950: (0x020B2468, 96),
    }
    for site, (target, delta) in sites.items():
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start, target + delta)
    layout = Layout("shift", {})
    check_caption_pointers(start, original, shifted, layout)
    for site in sites:
        wrong = shifted.copy()
        wrong[site - start] ^= 1
        with pytest.raises(SystemExit, match=f"caption pointer {site:#010x}"):
            check_caption_pointers(start, original, wrong, layout)


def test_oam_upload_table_and_its_callbacks_move_by_different_amounts():
    start = 0x02000000
    original = bytearray(0xABE70)
    shifted = bytearray(len(original) + 96)
    # Each tuple gives the site, target and their independent displacements.
    sites = (
        (0x0203F460, 0x02129820, 64, 128),
        (0x0203F7F4, 0x020ABE68, 64, 96),
        (0x020ABE68, 0x0203EFF0, 96, 64),
        (0x020ABE6C, 0x0203EFDC, 96, 64),
    )
    for site, target, move_site, move_target in sites:
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start + move_site, target + move_target)
    layout = Layout("shift", {})
    check_main_oam(start, original, shifted, layout)
    for site, target, move_site, _ in sites:
        wrong = shifted.copy()
        struct.pack_into("<I", wrong, site - start + move_site, target + move_site)
        with pytest.raises(SystemExit, match=f"main OAM pointer {site:#010x}"):
            check_main_oam(start, original, wrong, layout)


def test_overlay_id_stays_fixed_when_both_modules_move(tmp_path):
    module = tmp_path / "ov004"
    module.mkdir()
    (module / "delinks.txt").write_text(".text start:0x1000 end:0x1004\n")
    reloc = module / "relocs.txt"
    line = "from:0x1000 kind:overlay_id to:0x00000031 module:overlay(49)\n"
    reloc.write_text(line)
    layout = Layout("shift", {"ov004": 64, "ov049": 128})
    for folder in (tmp_path / "build", tmp_path / "shift/build"):
        folder.mkdir(parents=True)
        image = folder / "arm9_ov004.bin"
        image.write_bytes(struct.pack("<I", 49))
    assert check_module(module, tmp_path, layout, 0) == 1
    image.write_bytes(struct.pack("<I", 49 + 128))
    with pytest.raises(SystemExit, match="overlay_id"):
        check_module(module, tmp_path, layout, 0)
    reloc.write_text(line.replace("overlay(49)", "overlay(5)"))
    with pytest.raises(SystemExit, match="owner"):
        check_module(module, tmp_path, layout, 0)


def test_new_game_rejects_an_alias_that_moves_with_the_wrong_overlay():
    # The callback lives downstream of ov001. Other overlays alias the same
    # address in the base ROM but move only with main.
    address = 0x021522C8
    original = bytearray(0x02152378 - address)
    struct.pack_into("<I", original, 0, 0x0217D094)
    # The stage table starts with a local callback. The terminal request
    # uses the same address in overlay 16. Give them different test bases.
    for site in (0x02152354, 0x02152364):
        struct.pack_into("<I", original, site - address, 0x02151B00)
    layout = Layout("shift", {"ov031": 192, "ov016": 64})
    shifted = original.copy()
    struct.pack_into("<I", shifted, 0, 0x0217D094 + 192)
    struct.pack_into("<I", shifted, 0x02152354 - address, 0x02151B00 + 64)
    check_callbacks("ov002", address, original, shifted, layout)
    for site in (address, 0x02152354, 0x02152364):
        wrong = shifted.copy()
        wrong[site - address] ^= 0x40
        with pytest.raises(SystemExit, match="ov002"):
            check_callbacks("ov002", address, original, wrong, layout)


@pytest.mark.parametrize("variant,delta31,delta35", [
    ("shift-ov031", 224, 0), ("shift-ov035", 0, 256), ("shift-handoff", 416, 192),
])
def test_menu_callbacks_when_overlay_18_stays_put(variant, delta31, delta35):
    start = 0x0214C840
    layout = expected_layout(variant, {
        "ov018": (18, start), "ov031": (31, 0x0215CA40), "ov035": (35, 0x0215CA40),
    })
    original = bytearray(0x0215C650 - start)
    shifted = original.copy()
    callbacks = (
        (0x0214E070, 0x0215F568, delta31), (0x02154804, 0x0217F7A4, delta31),
        (0x0214E100, 0x021650C8, delta35),
    )
    for site, target, delta in callbacks:
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start, target + delta)
    check_callbacks("ov018", start, original, shifted, layout)
    for site, target, delta in callbacks:
        broken = shifted.copy()
        other = delta35 if delta == delta31 else delta31
        struct.pack_into("<I", broken, site - start, target + other)
        with pytest.raises(SystemExit, match=f"ov018 callback/data {site:#010x}"):
            check_callbacks("ov018", start, original, broken, layout)
        if not delta:
            continue
        struct.pack_into("<I", broken, site - start, target)
        with pytest.raises(SystemExit, match=f"ov018 callback/data {site:#010x}"):
            check_callbacks("ov018", start, original, broken, layout)


def test_overlay_three_growth_moves_data_and_descendants_only():
    modules = ["ov001", "ov003", "ov005", "ov041", "ov047", "ov048", "ov049"]
    layout = expected_layout("shift-ov003", dict.fromkeys(modules, ()))
    assert layout.displacement("ov003", 0x0226C20F) == 0
    assert layout.displacement("ov003", 0x0226C210) == 64
    assert layout.displacement("ov003", 0x0229AC94) == 64
    assert [layout.bases[m] for m in modules] == [0, 0, 64, 64, 64, 64, 64]


@pytest.mark.parametrize("variant, table_delta", [("shift-ov003", 0), ("shift-ov005", 64)])
def test_duel_table_checks_site_and_target_independently(variant, table_delta):
    layout = expected_layout(variant, {"ov003": (), "ov005": ()})
    address = 0x023914B8
    original = bytearray(0x0239A114 - address)
    struct.pack_into("<II", original, 0, 0x0224A115, 0x022C5901)
    shifted = bytearray(table_delta) + original
    with pytest.raises(SystemExit, match="ov005 table 0x023914bc"):
        check_callbacks("ov005", address, original, shifted, layout)
    struct.pack_into("<I", shifted, table_delta + 4, 0x022C5941)
    check_callbacks("ov005", address, original, shifted, layout)
