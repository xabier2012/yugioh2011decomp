"""Independent expectations for startup, title and New Game transitions."""

import struct

import pytest
from check_shift import check_callbacks, expected_layout
from link_layout import link_layout

BASE = 0x02151B00
MODULES = {
    "ov000": (0, 0x02141700),
    "ov002": (2, BASE),
    "ov006": (6, BASE),
    "ov016": (16, BASE),
    "ov028": (28, 0x0214C840),
    "ov031": (31, 0x0215CA40),
}


@pytest.mark.parametrize(
    "variant,parent,local,six,terminal,downstream,dispatcher",
    [
        ("shift-ov000", 32, 0, 0, 0, 0, 0),
        ("shift-ov002", 0, 64, 0, 0, 0, 0),
        ("shift-ov006", 0, 0, 96, 0, 0, 0),
        ("shift-ov016", 0, 0, 0, 128, 0, 0),
        ("shift-ov028", 0, 0, 0, 0, 192, 0),
        ("shift-ov031", 0, 0, 0, 0, 0, 224),
        ("shift-transition", 32, 64, 0, 128, 192, 0),
        ("shift-handoff", 32, 64, 96, 128, 192, 224),
    ],
)
def test_transition_growth(
    variant, parent, local, six, terminal, downstream, dispatcher
):
    markers = [f"        {name.upper()}_TEXT_START = .;\n" for name in MODULES]
    script = "    __CODE_HI = ADDR(SPACE);\n    SPACE : ORIGIN = AFTER(OV031)\n{\n"
    linked = link_layout(script + "".join(markers) + "}\n", variant)
    layout = expected_layout(variant, MODULES)
    for marker, module, size in zip(
        markers, MODULES, (parent, local, six, terminal, downstream, dispatcher)
    ):
        tail = linked.split(marker)[1].lstrip()
        if size:
            assert tail.startswith(f". = . + {size};")
        else:
            assert not tail.startswith(". = . +")
        assert layout.offset(module, MODULES[module][1]) == size
    assert list(layout.bases.values()) == [0, parent, parent, parent, 0, downstream]
    assert layout.displacement("ov002", BASE) == parent + local
    assert layout.displacement("ov006", BASE) == parent + six
    assert layout.displacement("ov016", BASE) == parent + terminal
    assert layout.displacement("ov031", 0x0217D094) == downstream + dispatcher


def test_combined_transition_rejects_misplaced_callbacks():
    layout = expected_layout("shift-transition", MODULES)
    start = 0x021522C8

    def stages(padding, local, terminal, downstream):
        data = bytearray(padding + 0x02152378 - start)
        struct.pack_into("<I", data, padding, 0x0217D094 + downstream)
        struct.pack_into(
            "<II", data, padding + 0x88, 0x02152364 + local, BASE + terminal
        )
        for i, stage in enumerate((BASE, 0x02151E84, 0x02151F54, 0x021522D0)):
            struct.pack_into("<I", data, padding + 0x9C + 4 * i, stage + local)
        return data

    original = stages(0, 0, 0, 0)
    shifted = stages(64, 96, 160, 192)
    check_callbacks("ov002", start, original, shifted, layout)
    for wrong in (
        stages(64, 96, 96, 192),
        stages(64, 160, 160, 192),
        stages(64, 96, 160, 0),
    ):
        with pytest.raises(SystemExit, match="ov002 callback"):
            check_callbacks("ov002", start, original, wrong, layout)
    shifted[-4] = 1
    with pytest.raises(SystemExit, match="terminator"):
        check_callbacks("ov002", start, original, shifted, layout)


@pytest.mark.parametrize(
    "module,site,target,padding,delta",
    [
        ("main", 0x02015FC8, 0x021522F4, 0, 96),
        ("ov016", 0x02151B1C, 0x0217D094, 128, 192),
    ],
)
def test_stale_dispatch_pointer(module, site, target, padding, delta):
    layout = expected_layout("shift-transition", MODULES)
    original = bytearray(0x0201D974 - site if module == "main" else 4)
    shifted = bytearray(padding + len(original))
    struct.pack_into("<I", original, 0, target)
    struct.pack_into("<I", shifted, padding, target + delta)
    if module == "main":
        # Overlay 6 follows the 32-byte growth of its parent in shift-transition.
        for address, callback in (
            (0x02019320, 0x02151FB8), (0x02019324, 0x021A369C), (0x02019328, 0x02152150),
            (0x02019608, 0x021A369C), (0x020198A0, 0x021A369C),
        ):
            offset = address - site
            struct.pack_into("<I", original, offset, callback)
            struct.pack_into("<I", shifted, offset, callback + 32)
    check_callbacks(module, site, original, shifted, layout)
    struct.pack_into("<I", shifted, padding, target)
    with pytest.raises(SystemExit, match=f"{module} callback/data {site:#010x}"):
        check_callbacks(module, site, original, shifted, layout)


@pytest.mark.parametrize("variant,base,data,main", [
    ("shift", 128, 0, 64),
    ("shift-ov003", 0, 64, 0),
    ("shift-ov005", 0, 0, 0),
])
def test_duel_dispatcher_and_cleanup(variant, base, data, main):
    start = 0x02141700
    layout = expected_layout(variant, MODULES | {"ov003": (3, start)})
    original = bytearray(0x02292CD4 - start)
    shifted = bytearray(len(original) + data)
    main_state = 96 if variant == "shift" else 0
    profile = 128 if variant == "shift" else 0
    sites = {
        0x021421C0: (0x022963F8, base + data),
        0x021421C4: (0x02290198, base + data),
        0x021421C8: (0x022901BC, base + data),
        0x021421CC: (0x022901E0, base + data),
        0x021421D0: (0x02290200, base + data),
        0x021421DC: (0x02290220, base + data),
        0x021421E0: (0x02290238, base + data),
        0x021421E4: (0x02290250, base + data),
        0x021421E8: (0x02290268, base + data),
        0x021421EC: (0x02290280, base + data),
        0x021421F0: (0x02290298, base + data),
        0x021421F4: (0x022902B4, base + data),
        0x021421F8: (0x020B7C8C, main_state),
        0x021421FC: (0x02290178, base + data),
        0x02142200: (0x022902D0, base + data),
        0x02142204: (0x022902F0, base + data),
        0x02142208: (0x02290310, base + data),
        0x0214220C: (0x02290330, base + data),
        0x02142210: (0x02290350, base + data),
        0x02142214: (0x0229036C, base + data),
        0x02142218: (0x02290384, base + data),
        0x0214221C: (0x022903A0, base + data),
        0x02142220: (0x022903BC, base + data),
        0x02142224: (0x022903D0, base + data),
        0x02142228: (0x022903F0, base + data),
        0x0214222C: (0x02290414, base + data),
        0x02142230: (0x0229043C, base + data),
        0x02142234: (0x02290464, base + data),
        0x02169DA4: (0x02291E50, base + data),
        0x02169DAC: (0x02291E6C, base + data),
        0x02169F4C: (0x02291E84, base + data),
        0x02169F54: (0x02291EA8, base + data),
        0x02169F58: (0x02296ED8, base + data),
        0x0217E914: (0x02292A60, base + data),
        0x0217E918: (0x02292B08, base + data),
        0x0217E91C: (0x02292A78, base + data),
        0x0217EB64: (0x02292A60, base + data),
        0x0217EB68: (0x02292B10, base + data),
        0x0217EB6C: (0x02292B18, base + data),
        0x0217EB70: (0x02292B08, base + data),
        0x0217EB74: (0x02292A78, base + data),
        0x0217EB78: (0x02292B20, base + data),
        0x0217EB7C: (0x02292B28, base + data),
        0x0217ED34: (0x020B7C8C, main_state),
        0x0217ED38: (0x02292A5C, base + data),
        0x0217ED3C: (0x02296ED0, base + data),
        0x0217ED40: (0x02296DF8, base + data),
        0x0217F058: (0x022943F8, base + data),
        0x0217F05C: (0x020B7C8C, main_state),
        0x0217F060: (0x02296ED0, base + data),
        0x0217F064: (0x02296DF8, base + data),
        0x0217F1E4: (0x022956C4, base + data),
        0x0217F1E8: (0x02299114, base + data),
        0x0217F1EC: (0x0226C948, base + data),
        0x0217F1F0: (0x022945F4, base + data),
        0x0217F1F4: (0x02292A78, base + data),
        0x0217F1F8: (0x0229444C, base + data),
        0x02292A60: (0x02292ACC, base + data),
        0x02292A64: (0x02292AE0, base + data),
        0x02292A68: (0x02292AA4, base + data),
        0x02292A6C: (0x02292A90, base + data),
        0x02292A70: (0x02292AB8, base + data),
        0x02292A74: (0x02292AF4, base + data),
        0x0217F3A8: (0x020B7C8C, main_state),
        0x0217F3AC: (0x02299114, base + data),
        0x0217F3B0: (0x02292B48, base + data),
        0x0217F3B4: (0x02292B6C, base + data),
        0x02146220: (0x022972D4, base + data),
        0x02149A30: (0x020B7C8C, main_state),
        0x02149A34: (0x0229777C, base + data),
        0x02149A38: (0x022963F8, base + data),
        0x02149A3C: (0x02299114, base + data),
        0x02149A64: (0x022956C4, base + data),
        0x02149A68: (0x022972D4, base + data),
        0x02149A6C: (0x02296ED8, base + data),
        0x021BB11C: (0x02299B60, base + data),
        0x021BB120: (0x0229DD94, base + data),
        0x021BB124: (0x0229A360, base + data),
        0x021BC24C: (0x0229DD94, base + data),
        0x021BC250: (0x0229A360, base + data),
        0x021C1370: (0x02299B60, base + data),
        0x021C1374: (0x0229AC94, base + data),
        0x021C1384: (0x0229A360, base + data),
        0x0214C028: (0x022972D4, base + data),
        0x02160A1C: (0x020B7C8C, main_state),
        0x02160A20: (0x02299114, base + data),
        0x02160A24: (0x02296ED8, base + data),
        0x02160A28: (0x02291138, base + data),
        0x02160A2C: (0x02291160, base + data),
        0x02160A30: (0x0229136C, base + data),
        0x02160A34: (0x022943F8, base + data),
        0x02160A38: (0x0229138C, base + data),
        0x02160A40: (0x02294494, base + data),
        0x02160F84: (0x020B7C8C, main_state),
        0x02160F88: (0x02294494, base + data),
        0x02160F90: (0x022911C0, base + data),
        0x02160F94: (0x022911C4, base + data),
        0x02160F98: (0x022911C8, base + data),
        0x02160F9C: (0x022911CC, base + data),
        0x02160FA0: (0x02291220, base + data),
        0x02160FA4: (0x02291224, base + data),
        0x02160FA8: (0x02291228, base + data),
        0x02160FAC: (0x0229122C, base + data),
        0x02160FB0: (0x022943F8, base + data),
        0x02160FB8: (0x022963F8, base + data),
        0x02160FBC: (0x02296BF8, base + data),
        0x02160FC0: (0x0229444C, base + data),
        0x02161324: (0x02299114, base + data),
        0x02161328: (0x02296ED8, base + data),
        0x0216132C: (0x022943F8, base + data),
        0x02161330: (0x022913AC, base + data),
        0x02161334: (0x022913CC, base + data),
        0x02161338: (0x022913EC, base + data),
        0x0216133C: (0x0229140C, base + data),
        0x02161344: (0x02294484, base + data),
        0x02161348: (0x02294494, base + data),
        0x02161740: (0x02299114, base + data),
        0x02161744: (0x02296ED8, base + data),
        0x0216174C: (0x02294484, base + data),
        0x02161750: (0x02294494, base + data),
        0x0216175C: (0x0229444C, base + data),
        0x0216E710: (0x02291F98, base + data),
        0x02184B24: (0x02292CBC, base + data),
        0x02184B28: (0x022936A0, base + data),
        0x02184C6C: (0x0229DC94, base + data),
        0x02185594: (0x020B7C8C, main_state),
        0x02185598: (0x02299114, base + data),
        0x021855F8: (0x022956C4, base + data),
        0x02145788: (0x022972D4, base + data),
        0x02145790: (0x02298570, base + data),
        0x02145798: (0x0229777C, base + data),
        0x0214579C: (0x02295148, base + data),
        0x021457A4: (0x022963F8, base + data),
        0x021457EC: (0x0214C71C, base),
        0x0214C904: (0x020B7C8C, main_state),
        0x0214C908: (0x022943F8, base + data),
        0x0214C90C: (0x02299114, base + data),
        0x02146720: (0x02016AA9, 0),
        0x02146738: (0x02016469, 0),
        0x0214674C: (0x020168E9, 0),
        0x0214EDFC: (0x022943F8, base + data),
        0x0214EE3C: (0x022943F8, base + data),
        0x0214EE40: (0x0229455C, base + data),
        0x0214EE44: (0x02294574, base + data),
        0x0214EF10: (0x022943F8, base + data),
        0x0214EF18: (0x0214EDD0, base),
        0x0214EF24: (0x0214EE00, base),
        0x02169F8C: (0x022943F8, base + data),
        0x02169FCC: (0x022943F8, base + data),
        0x02169FD0: (0x0229455C, base + data),
        0x02169FD4: (0x02294574, base + data),
        0x0216A25C: (0x022943F8, base + data),
        0x0216A264: (0x02169F60, base),
        0x0216A270: (0x02169F90, base),
        0x02183430: (0x022943F8, base + data),
        0x02183470: (0x022943F8, base + data),
        0x02183474: (0x0229455C, base + data),
        0x02183478: (0x02294574, base + data),
        0x021839AC: (0x020B8C8C, main_state),
        0x021839D4: (0x022943F8, base + data),
        0x021839F0: (0x02183404, base),
        0x021839FC: (0x02183434, base),
        0x0218CF7C: (0x022943F8, base + data),
        0x0218CFBC: (0x022943F8, base + data),
        0x0218CFC0: (0x0229455C, base + data),
        0x0218CFC4: (0x02294574, base + data),
        0x0218D308: (0x0218CF50, base),
        0x0218D314: (0x0218CF80, base),
        0x0218D318: (0x022943F8, base + data),
        0x021947C0: (0x0229855C, base + data),
        0x021947C4: (0x02146718, base),
        0x021947C8: (0x02294098, base + data),
        0x021947CC: (0x02146724, base),
        0x021947D0: (0x02294558, base + data),
        0x021947D4: (0x02298560, base + data),
        0x021947D8: (0x0214673C, base),
        0x021947DC: (0x02294080, base + data),
        0x021947E0: (0x02146750, base),
        0x021947E4: (0x02294570, base + data),
        0x021947E8: (0x022943F8, base + data),
        0x0219CA24: (0x02299114, base + data),
        0x02291138: (0x0229111C, base + data),
        0x0229113C: (0x02291118, base + data),
        0x02291160: (0x02291124, base + data),
        0x02291164: (0x02291120, base + data),
        0x02291168: (0x0229112C, base + data),
        0x0229116C: (0x02291130, base + data),
        0x02291170: (0x02291134, base + data),
        0x02291174: (0x02291128, base + data),
        0x02292CBC: (0x02292BF8, base + data),
        0x02292CC0: (0x02292BFC, base + data),
        0x02292CC4: (0x02292C04, base + data),
        0x02292CC8: (0x02292C00, base + data),
        0x02292CCC: (0x02292BF0, base + data),
        0x02292CD0: (0x02292BF4, base + data),
        0x0224C3AC: (0x0229DD94, base + data),
        0x0224C3B4: (0x0229DE14, base + data),
        0x0224C3E8: (0x0229DD94, base + data),
        0x0224C440: (0x0229DE14, base + data),
        0x0224C444: (0x0228DDE4, base + data),
        0x0224C468: (0x0229DD94, base + data),
        0x0224C4C8: (0x0229DD94, base + data),
        0x0224C4EC: (0x0229DD94, base + data),
        0x0224C4F0: (0x0229DD14, base + data),
        0x02195BBC: (0x022985F4, base + data),
        0x0219AAE8: (0x0229DD94, base + data),
        0x0219AAEC: (0x0229911C, base + data),
        0x0223A1A8: (0x0229ABFC, base + data),
        0x0223A1AC: (0x0229DD94, base + data),
        0x0223A1B0: (0x0229AB9C, base + data),
        0x0223A1B4: (0x0229911C, base + data),
        0x0223A1B8: (0x0229A9FC, base + data),
        0x0223A1BC: (0x02298E58, base + data),
        0x0223A1C0: (0x0229DE14, base + data),
        0x0223A294: (0x0229ABFC, base + data),
        0x0223A298: (0x0229AB7C, base + data),
        0x0223A2A0: (0x0229AB9C, base + data),
        0x0223A2A4: (0x0229DD14, base + data),
        0x02243AA4: (0x0224C821, base),
        0x02243DFC: (0x022713C4, base + data),
        0x02243E00: (0x0227134C, base + data),
        0x02243E04: (0x02271314, base + data),
        0x02243E38: (0x0229A9FC, base + data),
        0x02243F28: (0x0229DD14, base + data),
        0x02243F2C: (0x0229A9FC, base + data),
        0x02243F30: (0x022713C4, base + data),
        0x02243F98: (0x0229944C, base + data),
        0x02243F9C: (0x0229911C, base + data),
        0x02243FA0: (0x022713C4, base + data),
        0x02243FA4: (0x022713C8, base + data),
        0x02243FDC: (0x0229944C, base + data),
        0x02244014: (0x0229944C, base + data),
        0x02248238: (0x0229DD94, base + data),
        0x0224823C: (0x0229DD14, base + data),
        0x02248240: (0x0229911C, base + data),
        0x02248244: (0x02275510, base + data),
        0x0224C54C: (0x0229DD94, base + data),
        0x0224C550: (0x0229DD14, base + data),
        0x0224C554: (0x0229ABFC, base + data),
        0x0224C558: (0x0229AAFC, base + data),
        0x0224C624: (0x0229AB7C, base + data),
        0x0224C628: (0x0229AB9C, base + data),
        0x0224C630: (0x0229A9FC, base + data),
        0x0224C634: (0x0229A7FC, base + data),
        0x0224C638: (0x0229A37C, base + data),
        0x0224C664: (0x0229DD14, base + data),
        0x0224C6BC: (0x0229A9FC, base + data),
        0x0224C7A8: (0x0229A9FC, base + data),
        0x0224C7AC: (0x0229A7FC, base + data),
        0x0224C7B0: (0x0229AB7C, base + data),
        0x0224C7B4: (0x0229AB9C, base + data),
        0x0224C7BC: (0x0229A37C, base + data),
        0x0224C7D8: (0x0229DD94, base + data),
        0x0224CB18: (0x0229944C, base + data),
        0x0224CB1C: (0x0229AB7C, base + data),
        0x0224CB24: (0x0229A37C, base + data),
        0x0224CB28: (0x0228DDF8, base + data),
        0x0224CB2C: (0x0224C669, base),
        0x0224CB30: (0x0229DD14, base + data),
        0x0224CB34: (0x0224C7C1, base),
        0x0224CB3C: (0x0229AC94, base + data),
        0x0224CB44: (0x0229ADAE, base + data),
        0x0224CB4C: (0x0229D33C, base + data),
        0x0224CB54: (0x0229C33C, base + data),
        0x0224CC70: (0x0229944C, base + data),
        0x0224CC78: (0x0228DDF8, base + data),
        0x0224CC7C: (0x0224C669, base),
        0x0224CC80: (0x02299908, base + data),
        0x0224CD04: (0x0229DD94, base + data),
        0x0224CD38: (0x0228DDF8, base + data),
        0x0224CD64: (0x0224C7C1, base),
        0x0224CD68: (0x0228DDF8, base + data),
        0x022754CC: (0x02243A9D, base),
        0x0224CD80: (0x0229DD14, base + data),
        0x0224CF58: (0x0229DD14, base + data),
        0x0224D290: (0x0229DD14, base + data),
        0x0224D2A4: (0x0229AC94, base + data),
        0x0224D428: (0x0229DD14, base + data),
        0x0219558C: (0x02296BF8, base + data),
        0x02195590: (0x022963F8, base + data),
        0x02195594: (0x022985F4, base + data),
        0x02149A48: (0x02296DF8, base + data),
        0x0216A354: (0x0229DC94, base + data),
        0x0216A358: (0x02296ED8, base + data),
        0x0216A35C: (0x02296DF8, base + data),
        0x0216A360: (0x0229BC94, base + data),
        0x0216A364: (0x0229777C, base + data),
        0x0216A368: (0x022963F8, base + data),
        0x0216A638: (0x02296ED8, base + data),
        0x0216A63C: (0x02299114, base + data),
        0x0216A640: (0x020B7C8C, main_state),
        0x0216D22C: (0x02296DF8, base + data),
        0x0216D230: (0x02291F40, base + data),
        0x0216D234: (0x02291F60, base + data),
        0x0216D3E4: (0x02296DF8, base + data),
        0x0219CEC8: (0x0229AC94, base + data),
        0x0219CECC: (0x0229ACA0, base + data),
        0x0219CED0: (0x0229ACAC, base + data),
        0x0219CED4: (0x0229ACA4, base + data),
        0x0219CED8: (0x0229ACA8, base + data),
        0x0219CEDC: (0x0229ACB0, base + data),
        0x0219D988: (0x0229DD94, base + data),
        0x0219DA18: (0x0229A9FC, base + data),
        0x0219DA1C: (0x0226D2D8, base + data),
        0x0224B82C: (0x0229DD14, base + data),
        0x0224B830: (0x0229DD94, base + data),
        0x0224B8A8: (0x0229DD94, base + data),
        0x0224B948: (0x0229A9FC, base + data),
        0x0224B94C: (0x0229A7FC, base + data),
        0x0224B954: (0x0229ACA0, base + data),
        0x0224B958: (0x0229DD94, base + data),
        0x0224B96C: (0x0229DD94, base + data),
        0x0224BF38: (0x0229DD94, base + data),
        0x0224BF3C: (0x0229AC94, base + data),
        0x0224BF44: (0x0229DE14, base + data),
        0x0224BF48: (0x0229DD14, base + data),
        0x0224BF4C: (0x0229ACD0, base + data),
        0x0224BF50: (0x0229ACD8, base + data),
        0x0224BF58: (0x0229ACA0, base + data),
        0x0224C210: (0x02299114, base + data),
        0x0224C214: (0x0229DE14, base + data),
        0x0224C218: (0x0229DD14, base + data),
        0x0224C21C: (0x0229DD94, base + data),
        0x0224C224: (0x0229ACA0, base + data),
        0x0224C228: (0x0229AC94, base + data),
        0x0224C22C: (0x02298A28, base + data),
        0x0224C230: (0x0229A9FC, base + data),
        0x0224C234: (0x0229C33C, base + data),
        0x0224C288: (0x0229DE14, base + data),
        0x0216BACC: (0x02299114, base + data),
        0x0216BAD4: (0x02296ED8, base + data),
        0x0216CDF0: (0x02296DF8, base + data),
        0x0216CDF4: (0x022943F8, base + data),
        0x0216CDF8: (0x020B878C, main_state),
        0x0216CDFC: (0x0226C548, base + data),
        0x0216CE00: (0x02299114, base + data),
        0x0216CE04: (0x0226C5BB, base + data),
        0x0216CE08: (0x02296ED8, base + data),
        0x0216CE0C: (0x0226C55F, base + data),
        0x0216CE10: (0x0226C58D, base + data),
        0x0216CE14: (0x0229777C, base + data),
        0x0216CE18: (0x0226C576, base + data),
        0x0216CE1C: (0x0226C5A4, base + data),
        0x0216CE20: (0x02296D78, base + data),
        0x0216CE24: (0x02296CF8, base + data),
        0x0216CE28: (0x020B7C8C, main_state),
        0x0216CE2C: (0x022952E4, base + data),
        0x02179308: (0x0229DC94, base + data),
        0x0217A5D0: (0x020B7C8C, main_state),
        0x0217A5D4: (0x022943F8, base + data),
        0x0216D570: (0x020B7C8C, main_state),
        0x0216D574: (0x02299114, base + data),
        0x0216D578: (0x02296DF8, base + data),
        0x0216D61C: (0x022943F8, base + data),
        0x0216D620: (0x02296DF8, base + data),
        0x0216E3DC: (0x022943F8, base + data),
        0x0216E3E0: (0x02296DF8, base + data),
        0x0216E3E4: (0x022952E4, base + data),
        0x0216E3E8: (0x02299114, base + data),
        0x0216E3EC: (0x0229911C, base + data),
        0x0216E3F4: (0x0229DC94, base + data),
        0x0216E3F8: (0x020B7C8C, main_state),
        0x0216E3FC: (0x020B878C, main_state),
        0x0216E400: (0x022972D4, base + data),
        0x0216E404: (0x022985F4, base + data),
        0x0216E408: (0x02296D78, base + data),
        0x0216E40C: (0x02296CF8, base + data),
        0x0216E410: (0x02296ED8, base + data),
        0x0216E414: (0x0229777C, base + data),
        0x0216E418: (0x02297740, base + data),
        0x02179BD8: (0x0229DC94, base + data),
        0x0217A408: (0x02296BF8, base + data),
        0x0217A40C: (0x020B7C8C, main_state),
        0x0217A410: (0x022963F8, base + data),
        0x0217B4D8: (0x020B878C, main_state),
        0x0217B4DC: (0x022943F8, base + data),
        0x0217B4E0: (0x020B7C8C, main_state),
        0x0217B4E4: (0x0229777C, base + data),
        0x0217B4E8: (0x02296BF8, base + data),
        0x0217B4EC: (0x022963F8, base + data),
        0x0217B4F0: (0x0229DC94, base + data),
        0x0217B4F4: (0x022972D4, base + data),
        0x0217B4F8: (0x0212406C, profile),
        0x0217B4FC: (0x022956C4, base + data),
        0x0217B500: (0x022952E4, base + data),
        0x0217B504: (0x02292A54, base + data),
        0x0217B508: (0x020B7C8C, main_state),
        0x0217B50C: (0x02299114, base + data),
        0x0217B510: (0x02296A08, base + data),
        0x0217B514: (0x02296DF8, base + data),
        0x021A7D10: (0x0229AC94, base + data),
        0x021A7D14: (0x0229ACA4, base + data),
        0x021B2008: (0x0229AC94, base + data),
        0x021B200C: (0x0229ACA0, base + data),
        0x021D0C7C: (0x0229ACA4, base + data),
        0x021D0C80: (0x0229ACA0, base + data),
        0x021D0C84: (0x0229C294, base + data),
        0x021D0C88: (0x0229A9FC, base + data),
        0x021D0C8C: (0x0229DD14, base + data),
        0x021D0C9C: (0x0229AC94, base + data),
        0x021D1018: (0x0229C294, base + data),
        0x021D12A4: (0x0229AC94, base + data),
        0x021D12C8: (0x0229C294, base + data),
        0x021D12D0: (0x0229DD14, base + data),
        0x0217A6EC: (0x020B7C8C, main_state),
        0x0217A6F0: (0x02299114, base + data),
        0x0217A6F4: (0x022943F8, base + data),
        0x0217A0E8: (0x022943F8, base + data),
        0x0217A0EC: (0x020B7C8C, main_state),
        0x0217A0F0: (0x022963F8, base + data),
        0x0219E67C: (0x02299114, base + data),
        0x0219E680: (0x0229DD14, base + data),
        0x0214C058: (0x020B8C8C, main_state),
        0x0214C0A4: (0x020B9904, main_state),
        0x0214C0A8: (0x022943F8, base + data),
        0x0219E95C: (0x0229DD94, base + data),
        0x0219E960: (0x0229DD14, base + data),
        0x021A1264: (0x0229D33C, base + data),
        0x021A145C: (0x0229ACD2, base + data),
        0x0214C1B4: (0x020B9904, main_state),
        0x0214C1B8: (0x022943F8, base + data),
        0x0214C1BC: (0x020B9900, main_state),
        0x0214C1C4: (0x022972D4, base + data),
        0x0219D178: (0x0229ACB8, base + data),
        0x0219D17C: (0x0229DD14, base + data),
        0x0219D190: (0x0229ACC0, base + data),
        0x0219D194: (0x0229AC94, base + data),
        0x0219D21C: (0x0229DD14, base + data),
        0x0219D220: (0x0229911C, base + data),
        0x0219D224: (0x02299114, base + data),
        0x0219D22C: (0x0229ACC4, base + data),
        0x0219D44C: (0x0229DD14, base + data),
        0x0219D450: (0x02298E58, base + data),
        0x0219D454: (0x02299114, base + data),
        0x0219D458: (0x0229911C, base + data),
        0x0219D45C: (0x0229AAFC, base + data),
        0x0219D460: (0x0229AB7C, base + data),
        0x0219D46C: (0x0226D2BC, base + data),
        0x0219DAFC: (0x0229DD94, base + data),
        0x0219DB00: (0x0229911C, base + data),
        0x0226D2B0: (0x0219D321, base),
        0x0226D2C0: (0x02253A05, base),
        0x02253D0C: (0x0229DD14, base + data),
        0x02253D14: (0x0229ADB4, base + data),
        0x02253D24: (0x0229AC94, base + data),
        0x02253D3C: (0x0229ACA4, base + data),
        0x02253D60: (0x0229DD94, base + data),
        0x02253D64: (0x02299414, base + data),
        0x02253EA8: (0x0229AB7C, base + data),
        0x02253EB0: (0x0229AC94, base + data),
        0x02253EBC: (0x0229A9FC, base + data),
        0x02253EC0: (0x0229DD14, base + data),
        0x021A2418: (0x0229C33C, base + data),
        0x021A3318: (0x0229ACD0, base + data),
        0x021A331C: (0x0229ACD8, base + data),
        0x021A36F4: (0x021A36F9, base),
        0x021A37B8: (0x0229AC94, base + data),
        0x021A37BC: (0x0229ACD2, base + data),
        0x021A37C4: (0x0229D33C, base + data),
        0x021ABFFC: (0x0229ACD8, base + data),
        0x021AC000: (0x0229C314, base + data),
        0x021B9458: (0x0229ACD8, base + data),
        0x021D2AA8: (0x0229ACD8, base + data),
        0x021D329C: (0x0229AC94, base + data),
        0x021FE018: (0x0229ACD4, base + data),
        0x02253984: (0x0229ADB4, base + data),
        0x022539FC: (0x0229AC94, base + data),
        0x02253A00: (0x0229A9FC, base + data),
        0x0228ABF8: (0x021FDFCD, base),
        0x0228AC10: (0x021FDFCD, base),
        0x0219F038: (0x0229D33E, base + data),
        0x0219F21C: (0x0229D33C, base + data),
        0x0219F224: (0x0229AC94, base + data),
        0x0219F228: (0x0229D344, base + data),
        0x0219F22C: (0x0229DD14, base + data),
        0x021BE0A8: (0x02299B60, base + data),
        0x021BE0B0: (0x0229A360, base + data),
        0x021C01AC: (0x02299B60, base + data),
        0x021C01B0: (0x0229A360, base + data),
        0x021C01B8: (0x0229ACA8, base + data),
        0x021C01BC: (0x0229ACB0, base + data),
        0x021C01C8: (0x0229DD14, base + data),
        0x021C01CC: (0x0229ADB4, base + data),
        0x021C1514: (0x02299B60, base + data),
        0x021C1518: (0x02299114, base + data),
        0x021C151C: (0x0229A360, base + data),
        0x021C1608: (0x02299B60, base + data),
        0x021C160C: (0x0229A360, base + data),
        0x021C166C: (0x02299B60, base + data),
        0x021C1670: (0x0229A360, base + data),
        0x021C1674: (0x0229C294, base + data),
        0x021C1678: (0x0229A7FC, base + data),
        0x021C167C: (0x0229A9FC, base + data),
        0x021C1770: (0x02299B60, base + data),
        0x021C1774: (0x0229A360, base + data),
        0x021C1778: (0x0229C294, base + data),
        0x021C177C: (0x0229AC94, base + data),
        0x021C1780: (0x0229B794, base + data),
        0x021C1788: (0x0229ADAE, base + data),
        0x021C178C: (0x0229C340, base + data),
        0x021CF894: (0x0229AB7C, base + data),
        0x021D4160: (0x0229A9FC, base + data),
        0x021D4164: (0x0229A7FC, base + data),
        0x021D4168: (0x0229AAFC, base + data),
        0x021D416C: (0x0229AB7C, base + data),
        0x021D4170: (0x0229AC94, base + data),
        0x021D4174: (0x0229DE54, base + data),
        0x021D417C: (0x0229C33C, base + data),
        0x021D4184: (0x0229ACD8, base + data),
        0x021D4474: (0x0229DD14, base + data),
        0x021D4480: (0x0229C294, base + data),
        0x021D4498: (0x02298E58, base + data),
        0x021D449C: (0x0229AAFC, base + data),
        0x021D47AC: (0x0229AB7C, base + data),
        0x021D47B0: (0x0229A9FC, base + data),
        0x021D47B4: (0x0229AAFC, base + data),
        0x021D47B8: (0x02298E58, base + data),
        0x021D47C0: (0x0229AC94, base + data),
        0x021D47C8: (0x0229DD14, base + data),
        0x021D49B8: (0x0229A9FC, base + data),
        0x021D49C0: (0x0229ACD8, base + data),
        0x021D49C4: (0x0229ABFC, base + data),
        0x021D49C8: (0x0229AAFC, base + data),
        0x021D49CC: (0x0229A7FC, base + data),
        0x021D49D0: (0x0229AB7C, base + data),
        0x021D4CC4: (0x0229A9FC, base + data),
        0x021D4CC8: (0x0229A7FC, base + data),
        0x021D4CCC: (0x0229AAFC, base + data),
        0x021D4CD0: (0x0229AB7C, base + data),
        0x021D4CD8: (0x0229ABFC, base + data),
        0x021D4CDC: (0x0229A37C, base + data),
        0x021D4CE4: (0x0229AC94, base + data),
        0x021D4CEC: (0x0229DD14, base + data),
        0x021D4CF8: (0x0229DE94, base + data),
        0x021D5048: (0x0229AC94, base + data),
        0x021D5050: (0x0229DE94, base + data),
        0x021D5054: (0x0229ACD8, base + data),
        0x021D5064: (0x0229AB7C, base + data),
        0x021D5070: (0x0229AAFC, base + data),
        0x021D5370: (0x0229AC94, base + data),
        0x021D5378: (0x0229AAFC, base + data),
        0x021D566C: (0x0229ACCE, base + data),
        0x021D5670: (0x0229AAFC, base + data),
        0x021D5678: (0x0229AC94, base + data),
        0x021D5684: (0x0229DE94, base + data),
        0x021D59A4: (0x0229DE94, base + data),
        0x021D59AC: (0x0229AC94, base + data),
        0x021D59B8: (0x0229AAFC, base + data),
        0x021D59C4: (0x0229B794, base + data),
        0x021D59D4: (0x0229ACA0, base + data),
        0x021D59D8: (0x0229DE54, base + data),
        0x021D5D08: (0x0229A9FC, base + data),
        0x021D5D0C: (0x02299114, base + data),
        0x021D5D14: (0x0229AC94, base + data),
        0x021D5D18: (0x0229ACD0, base + data),
        0x021D5D1C: (0x0229DD14, base + data),
        0x021D6014: (0x0229DD14, base + data),
        0x021D601C: (0x0229AC94, base + data),
        0x021D62C8: (0x0229DD14, base + data),
        0x021D62CC: (0x0229A9FC, base + data),
        0x021D62D0: (0x0229AAFC, base + data),
        0x021D6304: (0x0226EF0C, base + data),
        0x021D6308: (0x021E8181, base),
        0x021D6618: (0x0229ACD8, base + data),
        0x021D661C: (0x0229A7FC, base + data),
        0x021D6620: (0x0229AC94, base + data),
        0x021D6624: (0x0229C294, base + data),
        0x021D6958: (0x0229AC94, base + data),
        0x021D6974: (0x0229A9FC, base + data),
        0x021D6988: (0x0229DD14, base + data),
        0x021D699C: (0x0229A7FC, base + data),
        0x021D6B0C: (0x0229A9FC, base + data),
        0x021D6B10: (0x0229DD94, base + data),
        0x021D6B20: (0x0229AC94, base + data),
        0x021D6B40: (0x0229AAFC, base + data),
        0x021D6C94: (0x0229A9FC, base + data),
        0x021D6C98: (0x0229A37C, base + data),
        0x021D6C9C: (0x0229A7FC, base + data),
        0x021D6CA0: (0x0229AAFC, base + data),
        0x021D6D88: (0x0229AAFC, base + data),
        0x021D6D8C: (0x0229A9FC, base + data),
        0x021D6D90: (0x0229DD94, base + data),
        0x021D6D94: (0x0229ABFC, base + data),
        0x0226D2C8: (0x0225694D, base),
        0x0226D2CC: (0x022564ED, base),
        0x0224B9BC: (0x0229911C, base + data),
        0x0224B9C0: (0x0229DD94, base + data),
        0x0224B9C4: (0x0229DE14, base + data),
        0x02256C24: (0x0229DD14, base + data),
        0x02256C28: (0x0229DD94, base + data),
        0x02256C30: (0x0229ADB4, base + data),
        0x02256C3C: (0x0229911C, base + data),
        0x02256C40: (0x0229A9FC, base + data),
        0x02256C98: (0x0229A9FC, base + data),
        0x02256F74: (0x0229DD94, base + data),
        0x02256F78: (0x0229DD14, base + data),
        0x0225677C: (0x0229DD14, base + data),
        0x02256784: (0x0229ADB4, base + data),
        0x02256788: (0x0229DD94, base + data),
        0x0225678C: (0x0229A9FC, base + data),
        0x0225385C: (0x0229DD94, base + data),
        0x02253860: (0x0228E1B8, base + data),
        0x0228E1B8: (0x0224E12D, base),
        0x0224E1EC: (0x0229DD94, base + data),
        0x021C3FA8: (0x0229DD94, base + data),
        0x021C3FAC: (0x02299B60, base + data),
        0x021C3FB4: (0x0229A360, base + data),
        0x021C11D0: (0x02299B60, base + data),
        0x021C11D4: (0x0229A360, base + data),
        0x021C11D8: (0x0229DD14, base + data),
        0x021C11DC: (0x02298AD8, base + data),
        0x021C11E8: (0x021C115D, base),
        0x021C11F4: (0x021C115D, base),
        0x021C1200: (0x021C115D, base),
        0x021C120C: (0x021C115D, base),
        0x021C1218: (0x021C115D, base),
        0x021C1224: (0x021C115D, base),
        0x02143154: (0x0229444C, base + data),
        0x02143158: (0x02294468, base + data),
        0x0214317C: (0x021425D8, base),
        0x0214318C: (0x022943F8, base + data),
        0x02146234: (0x0229444C, base + data),
        0x02146238: (0x02294468, base + data),
        0x02146298: (0x02299114, base + data),
        0x021464F0: (0x022943F8, base + data),
        0x02146500: (0x022943E0, base + data),
        0x02146518: (0x02019359, main),
        0x02195250: (0x022985F4, base + data),
        0x0214C1D0: (0x021958EC, base),
        0x02146200: (0x020B7C8C, main_state),
        0x02146204: (0x022943F8, base + data),
        0x021457A0: (0x022956C4, base + data),
        0x0214620C: (0x022956C4, base + data),
        0x0215FBE0: (0x022963F8, base + data),
        0x0215FEE8: (0x020B7C8C, main_state),
        0x021603D4: (0x02291280, base + data),
        0x021603D8: (0x02291348, base + data),
        0x021603E0: (0x020B7C8C, main_state),
        0x021607D0: (0x020B7C8C, main_state),
        0x021607E4: (0x022972D4, base + data),
        0x021607E8: (0x02299114, base + data),
        0x021607EC: (0x022943F8, base + data),
        0x02146218: (0x022963F8, base + data),
        0x021466E4: (0x0228FA60, base + data),
        0x02170EF4: (0x020B7C8C, main_state),
        0x02170EF8: (0x02294468, base + data),
        0x02170EFC: (0x022956C4, base + data),
        0x02170F14: (0x022943F8, base + data),
        0x02170F18: (0x02299114, base + data),
        0x021BAE1C: (0x0229A360, base + data),
        0x021BAE20: (0x0229911C, base + data),
        0x021BAE24: (0x0229DD94, base + data),
        0x021BAE28: (0x02299114, base + data),
        0x021BAE2C: (0x02298E58, base + data),
        0x0214621C: (0x02296DF8, base + data),
        0x0217A05C: (0x020B7C8C, main_state),
        0x0217A064: (0x020B8E8C, main_state),
        0x0217A070: (0x0209B4B4, main),
        0x02178B50: (0x020B7C8C, main_state),
        0x0217C658: (0x02296DE0, base + data),
        0x0217C668: (0x022956C4, base + data),
        0x0217C66C: (0x022963F8, base + data),
        0x0217C674: (0x022943F8, base + data),
        0x0217C678: (0x0212406C, profile),
        0x0217C680: (0x022972D4, base + data),
        0x0217C684: (0x020B7C8C, main_state),
        0x0217C6B0: (0x022952E4, base + data),
        0x0217C6B4: (0x0229DD68, base + data),
        0x0214F128: (0x0209E568, main_state),
        0x0214F12C: (0x0229444C, base + data),
        0x0214F130: (0x020A0568, main_state),
        0x0214F134: (0x02295140, base + data),
        0x02151ECC: (0x020B7C8C, main_state),
        0x0216E56C: (0x022952E4, base + data),
        0x0216E570: (0x02299114, base + data),
        0x02146210: (0x022952E4, base + data),
        0x021468C0: (0x02290564, base + data),
        0x02153418: (0x022952E4, base + data),
        0x02153AE0: (0x022943F8, base + data),
        0x02153AE4: (0x02296DF8, base + data),
        0x02152FF8: (0x0226C458, base + data),
        0x02152FFC: (0x02290ADC, base + data),
        0x02154D74: (0x020B7C8C, main_state),
        0x02154D7C: (0x022943F8, base + data),
        0x02154D8C: (0x02296DF8, base + data),
        0x02154DC8: (0x02290CDC, base + data),
        0x02153E68: (0x02290C30, base + data),
        0x0215DA24: (0x022943F8, base + data),
        0x0215DA30: (0x0229444C, base + data),
        0x0215DA40: (0x020B7C8C, main_state),
        0x0215EA04: (0x0229444C, base + data),
        0x0215795C: (0x020B2534, main_state),
        0x02157960: (0x0212406C, profile),
        0x02157988: (0x02291020, base + data),
        0x02157990: (0x020B2468, main_state),
        0x02157B30: (0x020B2534, main_state),
        0x02157B34: (0x0209B4B4, main),
        0x02156058: (0x02290B18, base + data),
        0x02153098: (0x022952E4, base + data),
        0x02153254: (0x022952E4, base + data),
        0x02153258: (0x022943F8, base + data),
        0x0215325C: (0x0229DC94, base + data),
        0x02153590: (0x022952E4, base + data),
        0x02153594: (0x0226C458, base + data),
        0x02153598: (0x0226C45C, base + data),
        0x0215369C: (0x022952E4, base + data),
        0x021536A0: (0x0226C458, base + data),
        0x021536A4: (0x0226C45C, base + data),
        0x0226C460: (0x022909F0, base + data),
        0x0226C500: (0x02290A34, base + data),
        0x021585C8: (0x0212606C, profile),
        0x02158758: (0x020B7C8C, main_state),
        0x0215875C: (0x022956C4, base + data),
        0x02158760: (0x0229DC94, base + data),
        0x02158764: (0x022943F8, base + data),
        0x02158768: (0x02296DF8, base + data),
        0x0215876C: (0x020B878C, main_state),
        0x021588E8: (0x020B7C8C, main_state),
        0x021588EC: (0x022956C4, base + data),
        0x021588F0: (0x022943F8, base + data),
        0x021588F4: (0x02296DF8, base + data),
        0x021588F8: (0x020B878C, main_state),
        0x021588FC: (0x02296BF8, base + data),
        0x02159394: (0x022943F8, base + data),
        0x02159E10: (0x020B878C, main_state),
        0x02159E14: (0x022943F8, base + data),
        0x02159E18: (0x02296DF8, base + data),
        0x02159E1C: (0x020B8C8C, main_state),
        0x02159E20: (0x020B7C8C, main_state),
        0x02159E24: (0x02297740, base + data),
        0x0215AE2C: (0x0229DC94, base + data),
        0x0215AE30: (0x02296DF8, base + data),
        0x0215AE34: (0x022943F8, base + data),
        0x0215AE38: (0x020B7C8C, main_state),
        0x0215AE3C: (0x022952E4, base + data),
        0x02195218: (0x022985F4, base + data),
        0x021959D0: (0x022985F4, base + data),
        0x02195BD4: (0x022985F4, base + data),
        0x021962C8: (0x022985F4, base + data),
        0x021962CC: (0x022952E4, base + data),
        0x021962D0: (0x02298628, base + data),
        0x021962EC: (0x02297740, base + data),
        0x02196398: (0x022985F4, base + data),
        0x02196420: (0x022952E4, base + data),
        0x02196424: (0x0229DC94, base + data),
        0x02196428: (0x022985F4, base + data),
        0x021964C8: (0x0212606C, base),
        0x021964CC: (0x02294218, base + data),
        0x021964D0: (0x02294220, base + data),
        0x021964D4: (0x02298628, base + data),
        0x0219650C: (0x022985F4, base + data),
        0x0219D508: (0x0229DD14, base + data),
        0x0219D50C: (0x0226D2B0, base + data),
        0x021C4134: (0x0229A360, base + data),
        0x021C4138: (0x0229DD14, base + data),
        0x021C413C: (0x02298E58, base + data),
        0x021C4140: (0x0229DE14, base + data),
        0x021C4144: (0x02299B68, base + data),
        0x021C4148: (0x02299B60, base + data),
        0x0218A87C: (0x02293820, base + data),
        0x0218A8B0: (0x020B8B18, main_state),
        0x0218BD10: (0x02299114, base + data),
        0x0218BD18: (0x02293940, base + data),
        0x0218BD1C: (0x02293964, base + data),
        0x0218BD20: (0x02293988, base + data),
        0x0218BD24: (0x022939AC, base + data),
        0x0218BD28: (0x022939D0, base + data),
        0x0218BD2C: (0x022939F4, base + data),
        0x0218BFC4: (0x02293A4C, base + data),
        0x0218C034: (0x022937A4, base + data),
        0x0218C438: (0x0229ACD4, base + data),
        0x0218C43C: (0x0229C33C, base + data),
        0x0218C440: (0x0229ACD8, base + data),
        0x0218C564: (0x02293794, base + data),
        0x0218C568: (0x02293A64, base + data),
        0x0218C56C: (0x020B7C8C, main_state),
        0x0218C570: (0x0229379C, base + data),
        0x0218C574: (0x02293A88, base + data),
        0x0218C578: (0x02293AB0, base + data),
        0x0218C57C: (0x02293AD0, base + data),
        0x02145780: (0x022943F8, base + data),
        0x02145784: (0x0228FA94, base + data),
        0x02145868: (0x020B7C8C, main_state),
        0x02195074: (0x022941C8, base + data),
        0x02195078: (0x022985F4, base + data),
        0x0219507C: (0x022941E8, base + data),
        0x02195088: (0x02299114, base + data),
        0x0219508C: (0x0229DC94, base + data),
        0x0219B4C8: (0x0229DD14, base + data),
        0x0219BBA0: (0x0229AC94, base + data),
        0x021C3C04: (0x02299114, base + data),
        0x021C3C08: (0x0229A360, base + data),
        0x021C3C0C: (0x02299B68, base + data),
        0x021C3C10: (0x02299B6A, base + data),
        0x021C3C14: (0x02299B6C, base + data),
        0x021C3C18: (0x02299B6E, base + data),
        0x02146564: (0x022943F8, base + data),
        0x02146568: (0x0228FAA8, base + data),
        0x021466C4: (0x022943F8, base + data),
        0x021466C8: (0x0228FA60, base + data),
        0x021466CC: (0x022956C4, base + data),
        0x021466D0: (0x02290548, base + data),
        0x0228FAA8: (0x02142AC4, base),
        0x0228FAAC: (0x02144D40, base),
        0x0228FAB0: (0x02145FC0, base),
        0x0228FAB4: (0x021462A0, base),
    }
    # Synthetic Thumb targets distinguish adjacent turn records from their arguments.
    for i in range(181):
        sites[0x02275510 + 8 * i] = (0x02244191 + 4 * i, base)
    # Each response record holds a card ID, a key and two Thumb callbacks.
    for first, last, predicate, handler in (
        (0, 9, 0x0224C63D, 0x0224C7C1),
        (9, 15, 0x0224C55D, 0x0224C669),
        (15, 60, 0x0224C591, 0x0224C6C1),
    ):
        for i in range(first, last):
            row = 0x0228DDF8 + 16 * i
            sites[row + 8] = (predicate, base)
            sites[row + 12] = (handler, base)

    # Growth precedes both the button asset table and the stage table.
    def shifted_offset(site):
        return site - start + (data if site >= 0x0226C210 else 0)

    for site, (target, delta) in sites.items():
        struct.pack_into("<I", original, site - start, target)
        offset = shifted_offset(site)
        struct.pack_into("<I", shifted, offset, target + delta)
    check_callbacks("ov003", start, original, shifted, layout)
    for site in sites:
        offset = shifted_offset(site)
        shifted[offset] ^= 1
        with pytest.raises(SystemExit, match=f"ov003 callback/data {site:#010x}"):
            check_callbacks("ov003", start, original, shifted, layout)
        shifted[offset] ^= 1
    shifted[shifted_offset(0x0228FAB8)] = 1
    with pytest.raises(SystemExit, match="ov003 stage terminator"):
        check_callbacks("ov003", start, original, shifted, layout)


def test_tutorial_dispatch_after_main_growth():
    targets = {f"ov{i:03d}": (i, 0x0214C840) for i in (7, 8, 40, 46)}
    targets.update(ov003=(3, 0x02141700), ov042=(42, 0x0215CA40))
    layout = expected_layout("shift", MODULES | targets)
    start = 0x02015FC8
    original = bytearray(0x0201D974 - start)
    shifted = bytearray(len(original) + 64)
    # The startup literal precedes the insertion. The duel pointer follows it.
    struct.pack_into("<I", original, 0, 0x021522F4)
    struct.pack_into("<I", shifted, 0, 0x021522F4 + 128)
    profile = 0x0212406C
    fields = {
        0x02017FC0: 0, 0x02017FC4: 0xE0, 0x02017FC8: 0x40, 0x02017FCC: 0x20,
        0x02017FD0: 0x80, 0x02017FD4: 0xC0, 0x02017FD8: 0x3300,
        0x02017FF4: 0, 0x020180CC: 0x2400,
    }
    sites = {site: (profile + field, 128, 0) for site, field in fields.items()}
    # All four tables move by 64 bytes. Only the two color readers move with them.
    sites[0x020181E8] = (0x0209B724, 64, 0)
    sites[0x02018224] = (0x0209B6A0, 64, 0)
    sites[0x02019C7C] = (0x0209B6BA, 64, 64)
    sites[0x02019C9C] = (0x0209B6EE, 64, 64)
    # The first tail target precedes main's insertion. The second follows it.
    sites[0x0201AF2C] = (0x020B8B8C, 96, 64)
    sites[0x0201AF4C] = (0x02010111, 0, 64)
    sites[0x0201AF8C] = (0x020B880C, 96, 64)
    sites[0x0201AF94] = (0x0201932D, 64, 64)
    for site in (0x0201B6FC, 0x0201D8A8, 0x0201D970):
        sites[site] = (0x0211115C, 128, 64)
    # All slot literal pools follow the 64-byte code insertion. Their targets
    # straddle the last data insertion, so the two bases move by different amounts.
    setup = 0x020B878C
    sites[0x020190E4] = (0x02018DFD, 64, 64)
    shared = (
        setup + 0xF8, setup + 0xFC, setup + 0x38C, profile + 0x40, setup + 0x39C,
        setup + 0x3A4, setup + 0x3AC, profile + 0x20, setup + 0x41C, setup + 0x420,
        setup + 0x424, setup + 0x428, profile + 0x3300, setup + 0x42C, profile + 0x80,
        setup + 0x2DC, setup + 0x430,
    )
    saved = (
        profile, setup + 0x2E4, *shared, setup + 0x80, setup + 0xE8, setup + 0x1E8,
        setup + 0x21E, setup + 0x21F, setup + 0x220,
    )
    partner = (
        setup + 0xF8, setup + 0xFC, setup + 0x38C, setup + 0x39C, setup + 0x3A4,
        setup + 0x3AC, setup + 0x41C, setup + 0x420, setup + 0x424, setup + 0x428,
        setup + 0x42C, setup + 0x2DC, setup + 0x430, setup + 0x780, setup + 0x80,
    )
    for base, pool in (
        (0x02018714, saved), (0x02018804, (profile, *shared)),
        (0x0201896C, (profile + 0x2400,)), (0x02018974, partner), (0x020189B4, (setup + 0x468,)),
        (0x02018B74, (profile,)), (0x02018B7C, (setup + 0xF8, 0x020B910C)),
        (0x02018B94, (setup + 0x38C, setup + 0x39C, profile + 0x40, setup + 0x3A4, setup + 0x42C, 0x020B7C8C)),
        (0x02018BB0, (setup + 0x3AC, setup + 0x2DC, setup + 0x48C, setup + 0x1E8, setup + 0x21E,
                      setup + 0x21F, setup + 0x220, setup + 0x1E4, setup + 0x2D4, setup + 0xE8)),
        (0x02018CBC, (setup + 0x2E4, *partner[:5], setup + 0x2DC, setup + 0x430, *partner[5:11])),
        (0x02018DC4, (setup + 0x2E4, *partner[:4], setup + 0x3AC, setup + 0x3A4, setup + 0x41C,
                      setup + 0x430, setup + 0x420, setup + 0x424, setup + 0x428, setup + 0x2DC, setup + 0x42C)),
        (0x02019098, (setup + 0x780,)),
        (0x020190A0, (setup + 0x80, profile)),
        (0x020190B0, (setup + 0xE0, setup + 0x380, setup + 0x420, 0x020B7C8C,
                      setup + 0x222, setup + 0x240, setup + 0x1E0)),
        (0x020190D4, (0x020B910C, setup + 0x480, setup)),
        (0x020191D0, (setup + 0x80,)),
        (0x020191D8, (setup + 0x480, setup, profile)),
        (0x020191E8, (setup + 0x1E0,)),
        (0x020191F0, (setup + 0x1E8, setup + 0x222, setup + 0x300, setup + 0x316, setup + 0x350)),
        (0x02019224, (setup + 0x400, setup + 0x80, setup)),
        (0x02019284, (setup + 0x400, setup + 0x468, setup + 0x80, setup)),
        (0x020192D8, (setup + 0x80, setup + 0x400, setup + 0x468, setup)),
        (0x02019320, (0x02151FB8, 0x021A369C, 0x02152150)),
        (0x020195F8, (setup + 0x80, setup + 0x780, 0x020B988C, 0x020B4C1C, 0x021A369C)),
        (0x0201960C, (setup + 0x400, 0x020B7C8C, setup + 0x480, setup + 0x440)),
        (0x02019620, (profile + 0xC0, 0x0214651C)),
        (0x02019634, (0x02148628, 0x020B990C)),
        (0x02019644, (0x020B6D90,)),
        (0x0201964C, (0x02122918,)),
        (0x02019870, (setup + 0x440, setup + 0x480, setup + 0x380)),
        (0x02019880, (0x020A9F0C,)),
        (0x02019888, (0x020A9F3C, 0x020B910C)),
        (0x02019898, (0x02122994,)),
        (0x020198A0, (0x021A369C,)),
    ):
        for i, pointer in enumerate(pool):
            sites[base + 4 * i] = (pointer, 128 if pointer >= 0x02111154 else 96, 64)
    sites[0x02019640] = (0x02019359, 64, 64)
    for site, pointer in (
        (0x0201961C, 0x0214CF58), (0x0201963C, 0x0214D0E4), (0x02019648, 0x0214DC9C),
        (0x02019890, 0x0214DC9C), (0x02019894, 0x0215CFBC), (0x0201989C, 0x0214D860),
        (0x020198A4, 0x0214CF58),
    ):
        sites[site] = (pointer, 192, 64)
    for site, (pointer, delta, padding) in sites.items():
        struct.pack_into("<I", original, site - start, pointer)
        struct.pack_into("<I", shifted, site - start + padding, pointer + delta)
    check_callbacks("main", start, original, shifted, layout)
    for site, (_, _, padding) in sites.items():
        broken = shifted.copy()
        broken[site - start + padding] ^= 0x80
        with pytest.raises(SystemExit, match=f"main callback/data {site:#010x}"):
            check_callbacks("main", start, original, broken, layout)


@pytest.mark.parametrize(
    "module,start,padding,sites",
    [
        (
            "ov006",
            BASE,
            96,
            [
                *((0x02156D4C + 4 * i, 0x02255978 + field, 128, 96) for i, field in enumerate((
                    0, 0x11, 0x0C, 0x10, 0x26, 0x28, 0x2A, 0x2F, 0x33, 0x34, 0x38, 0x3C, 0x3A,
                    *range(0x58, 0x64),
                ))),
                (0x02156DBC, 0x022558C8, 128, 96),
                *((0x02156E74 + 4 * i, 0x02255B08 + field, 128, 96)
                  for i, field in enumerate((1, 0, 0x16, 0x18, 0x19, 0x1C))),
                (0x02156E8C, 0x022558C1, 128, 96),
                (0x02157F64, 0x020B7C8C, 0, 96),
                (0x02159C7C, 0x02156B88, 128, 96),
                (0x02159C88, 0x02255B08, 128, 96),
                (0x02159C98, 0x02156DC0, 128, 96),
                (0x02159CD0, 0x022558C8, 128, 96),
                (0x02159CE0, 0x02156DB0, 128, 96),
                (0x0215ADD4, 0x020B7C8C, 0, 96),
                (0x02188618, 0x0212406C, 0, 128),
                (0x02191794, 0x0212606C, 0, 128),
                (0x02191798, 0x0217D094, 416, 192),
                (0x021B18F0, 0x0225B7CC, 128, 96),
                (0x021B18F4, 0x021D33A0, 128, 0),
                (0x021B18F8, 0x021B2225, 128, 127),
                (0x021B1948, 0x0225B7CC, 128, 32),
                (0x021B1C74, 0x0225B7CC, 128, 0),
                (0x021CF230, 0x021522F4, 128, 96),
                (0x021CF240, 0x02152364, 128, 96),
            ],
        ),
        (
            "ov031",
            0x0215CA40,
            224,
            [
                (0x0215F394, 0x021982F0, 416, 192),
                (0x0215F3B4, 0x021982F0, 416, 192),
                (0x0215F6FC, 0x020B7C8C, 0, 416),
                (0x0215F700, 0x0215C64C, 192, 416),
                (0x0215F704, 0x021982F8, 416, 192),
                (0x0215F708, 0x020B908C, 0, 416),
                (0x0215F70C, 0x02019359, 0, 416),
                (0x0215F710, 0x0216A170, 192, 416),
                (0x0215F714, 0x0214D6F4, 0, 416),
                (0x0215F718, 0x0214CCDC, 0, 416),
                (0x0215F71C, 0x0215D780, 192, 416),
                (0x0215F720, 0x0214CD00, 0, 416),
                (0x0215F724, 0x02161338, 192, 416),
                (0x0215F728, 0x0214D328, 0, 416),
                (0x0215F72C, 0x0215096C, 0, 416),
                (0x0215F730, 0x0214E1F4, 0, 416),
                (0x0215F734, 0x0217D094, 416, 192),
                (0x0215F738, 0x0217E474, 416, 192),
                (0x0215F73C, 0x0215F568, 416, 192),
                (0x0215F740, 0x0214C94C, 0, 416),
                (0x0215F75C, 0x02198304, 416, 192),
                (0x0215F7A4, 0x02198304, 416, 192),
                (0x02162AD0, 0x02198304, 416, 192),
                (0x02162AD4, 0x02198360, 416, 192),
                (0x02162AD8, 0x0219833C, 416, 192),
                (0x02162B00, 0x02198304, 416, 192),
                (0x02162B3C, 0x02198304, 416, 192),
                (0x02162B40, 0x02181D0C, 416, 192),
                (0x02162B44, 0x02182120, 416, 192),
                (0x02162BC4, 0x02198318, 416, 192),
                (0x02162BC8, 0x02198328, 416, 192),
                (0x02162C4C, 0x021BCB78, 416, 192),
                (0x02166644, 0x02198318, 416, 192),
                (0x02166A28, 0x0215C64C, 192, 416),
                (0x02166A2C, 0x021866A4, 416, 192),
                (0x02166A30, 0x021866AC, 416, 192),
                (0x02166A34, 0x021866B8, 416, 192),
                (0x02166A38, 0x021866C4, 416, 192),
                (0x02166A3C, 0x021866D0, 416, 192),
                (0x02166A40, 0x021866E0, 416, 192),
                (0x02166A5C, 0x02166858, 416, 192),
                (0x02166A70, 0x021866F4, 416, 192),
                (0x02166A74, 0x02186704, 416, 192),
                (0x02166A78, 0x02166858, 416, 192),
                (0x02166AB8, 0x021866F4, 416, 192),
                (0x02166ABC, 0x02186704, 416, 192),
                (0x02166AC0, 0x02186718, 416, 192),
                (0x02166B78, 0x021B8400, 416, 192),
                (0x02166B7C, 0x021B83E4, 416, 192),
                (0x02166B80, 0x021B8534, 416, 192),
                (0x02166B84, 0x021B846C, 416, 192),
                (0x02166B88, 0x021B83C4, 416, 192),
                (0x02166BAC, 0x021B83C4, 416, 192),
                (0x02166BB0, 0x0203F464, 0, 416),
                (0x02166BC8, 0x021B83C4, 416, 192),
                (0x02166BCC, 0x0203F540, 0, 416),
                (0x02166ECC, 0x020A169C, 0, 416),
                (0x02166ED0, 0x020A1684, 0, 416),
                (0x02166F50, 0x02166B90, 416, 192),
                (0x02166F54, 0x02166BB4, 416, 192),
                (0x02166F58, 0x02166DD0, 416, 192),
                (0x02166F5C, 0x021B841C, 416, 192),
                (0x02166F60, 0x021B83D0, 416, 192),
                (0x02166FA4, 0x021CAE24, 416, 192),
                (0x02166FA8, 0x021CAD5C, 416, 192),
                (0x02166FAC, 0x021B8534, 416, 192),
                (0x0216727C, 0x02186720, 416, 192),
                (0x02167280, 0x021B841C, 416, 192),
                (0x02167284, 0x021B83D0, 416, 192),
                (0x02167288, 0x02186728, 416, 192),
                (0x0216728C, 0x02186740, 416, 192),
                (0x02167290, 0x02186730, 416, 192),
                (0x02167294, 0x0212406C, 0, 416),
                (0x02167298, 0x020B7C8C, 0, 416),
                (0x0216729C, 0x02186738, 416, 192),
                (0x021672A0, 0x021B83C4, 416, 192),
                (0x021672C4, 0x021B8440, 416, 192),
                (0x021672D4, 0x021B83C4, 416, 192),
                (0x02167300, 0x021B8440, 416, 192),
                (0x0216737C, 0x021B83C4, 416, 192),
                (0x02167380, 0x021B8440, 416, 192),
                (0x02167618, 0x02186720, 416, 192),
                (0x0216761C, 0x021B841C, 416, 192),
                (0x02167620, 0x021B83D0, 416, 192),
                (0x02167624, 0x02186728, 416, 192),
                (0x02167628, 0x02186740, 416, 192),
                (0x0216762C, 0x02186748, 416, 192),
                (0x02167630, 0x02186750, 416, 192),
                (0x02167634, 0x02186730, 416, 192),
                (0x02167638, 0x0212406C, 0, 416),
                (0x0216763C, 0x020B7C8C, 0, 416),
                (0x02167640, 0x02186738, 416, 192),
                (0x02167930, 0x021CAE24, 416, 192),
                (0x02167934, 0x021CAD5C, 416, 192),
                (0x02167938, 0x02186728, 416, 192),
                (0x0216793C, 0x02186740, 416, 192),
                (0x02167940, 0x02186748, 416, 192),
                (0x02167944, 0x02186750, 416, 192),
                (0x02167948, 0x02186730, 416, 192),
                (0x0216794C, 0x0212406C, 0, 416),
                (0x02167950, 0x020B7C8C, 0, 416),
                (0x02167954, 0x021CAE3C, 416, 192),
                (0x02167958, 0x02186738, 416, 192),
                (0x0216795C, 0x021CAD60, 416, 192),
                (0x02167CA0, 0x021B8534, 416, 192),
                (0x02167CA4, 0x02166FD4, 416, 192),
                (0x02167CC4, 0x02040E24, 0, 416),
                (0x02167D04, 0x021B8400, 416, 192),
                (0x02167D08, 0x021B83E4, 416, 192),
                (0x0216C18C, 0x021BCA08, 416, 192),
                (0x0216C190, 0x021BCAC0, 416, 192),
                (0x0216C194, 0x02186934, 416, 192),
                (0x0216C2EC, 0x021BCA08, 416, 192),
                (0x0216C2F0, 0x021BCA14, 416, 192),
                (0x0216C2F4, 0x021BCA44, 416, 192),
                (0x0216C2F8, 0x021BCA48, 416, 192),
                (0x0216C2FC, 0x02186BD8, 416, 192),
                (0x0216C300, 0x021BCAC0, 416, 192),
                (0x0216C304, 0x021BCA34, 416, 192),
                (0x02167E38, 0x02167E08, 416, 192),
                (0x02167E44, 0x02167E08, 416, 192),
                (0x02167FEC, 0x021B84B4, 416, 192),
                (0x021680D4, 0x02186758, 416, 192),
                (0x021680D8, 0x02186760, 416, 192),
                (0x021680DC, 0x02186768, 416, 192),
                (0x02168180, 0x0215C650, 192, 416),
                (0x02168184, 0x02186758, 416, 192),
                (0x02168188, 0x02186760, 416, 192),
                (0x0216818C, 0x02186768, 416, 192),
                (0x021684EC, 0x021BCB24, 416, 192),
                (0x021684F0, 0x0218678C, 416, 192),
                (0x021684F4, 0x02186798, 416, 192),
                (0x02168F14, 0x021BCB24, 416, 192),
                (0x02168F18, 0x02186A98, 416, 192),
                (0x02168F1C, 0x02186AA0, 416, 192),
                (0x02168F20, 0x02186AB8, 416, 192),
                (0x02169EC0, 0x021BCA08, 416, 192),
                (0x0216A0A8, 0x021BCA54, 416, 192),
                (0x0216A0AC, 0x021BCA40, 416, 192),
                (0x0216A0B4, 0x02186AE0, 416, 192),
                (0x0216A0B8, 0x021BCA9C, 416, 192),
                (0x0216A0BC, 0x021BCAA0, 416, 192),
                (0x0216A0C0, 0x021BCA4C, 416, 192),
                (0x0216A0C4, 0x021BCA08, 416, 192),
                (0x0216A0C8, 0x02186AF0, 416, 192),
                (0x0216A0CC, 0x02186B04, 416, 192),
                (0x0216A0D0, 0x02186B0C, 416, 192),
                (0x0216A0D4, 0x0212406C, 0, 416),
                (0x0216A0D8, 0x020B7C8C, 0, 416),
                (0x0216AD80, 0x021BCB24, 416, 192),
                (0x0216AEA4, 0x02186B60, 416, 192),
                (0x0216AEE0, 0x021BCB24, 416, 192),
                (0x0216AFB0, 0x021BCB24, 416, 192),
                (0x0216B410, 0x021BCB24, 416, 192),
                (0x0216B414, 0x021BCB78, 416, 192),
                (0x0216D988, 0x02151434, 192, 0),
                (0x021704C8, 0x021BD348, 416, 192),
                (0x021704CC, 0x0212406C, 0, 128),
                (0x021704D0, 0x02180EDC, 416, 192),
                (0x021704D4, 0x02180EE4, 416, 192),
                (0x021704D8, 0x02180EE0, 416, 192),
                (0x021704DC, 0x02187150, 416, 192),
                (0x021704E0, 0x021BCB24, 416, 192),
                (0x02173528, 0x02187398, 416, 192),
                (0x0217352C, 0x0212406C, 0, 416),
                (0x02173530, 0x020B7C8C, 0, 416),
                (0x0217378C, 0x021873CC, 416, 192),
                (0x02173790, 0x021873D0, 416, 192),
                (0x02173794, 0x021C988C, 416, 192),
                (0x02173798, 0x021C989C, 416, 192),
                (0x0217379C, 0x021C9970, 416, 192),
                (0x021737A0, 0x021C9980, 416, 192),
                (0x021737A4, 0x021C9884, 416, 192),
                (0x021737A8, 0x021C987C, 416, 192),
                (0x021737AC, 0x021C99F0, 416, 192),
                (0x021737B0, 0x021C99F4, 416, 192),
                (0x021737B4, 0x021C99F8, 416, 192),
                (0x021737B8, 0x021C99FC, 416, 192),
                (0x021737BC, 0x021C99D0, 416, 192),
                (0x021737C0, 0x021C99E0, 416, 192),
                (0x02178F80, 0x021CAB4C, 416, 192),
                (0x02178F84, 0x020B7C8C, 0, 416),
                (0x02178FEC, 0x021CAB4C, 416, 192),
                (0x02179034, 0x021CB3A8, 416, 192),
                (0x02179190, 0x02181C88, 416, 192),
                (0x02179194, 0x020B7C8C, 0, 416),
                (0x0217922C, 0x020B7C8C, 0, 416),
                (0x02179230, 0x02187980, 416, 192),
                (0x02179234, 0x02187998, 416, 192),
                (0x02179238, 0x021CABF8, 416, 192),
                (0x0217923C, 0x021CABF4, 416, 192),
                (0x02179240, 0x021CABF0, 416, 192),
                (0x02179244, 0x021CABFC, 416, 192),
                (0x02179248, 0x021879B4, 416, 192),
                (0x0217924C, 0x021CAB4C, 416, 192),
                (0x02179284, 0x021CAB4C, 416, 192),
                (0x02179424, 0x021CAB4C, 416, 192),
                (0x02179760, 0x021CAB4C, 416, 192),
                (0x02179764, 0x021878A4, 416, 192),
                (0x02179840, 0x021CAC58, 416, 192),
                (0x02179844, 0x021CAB4C, 416, 192),
                (0x02179848, 0x021878A4, 416, 192),
                (0x0217984C, 0x021878B4, 416, 192),
                (0x02179850, 0x021878A4, 416, 192),
                (0x02179900, 0x0212606C, 0, 128),
                (0x02179904, 0x02181C98, 416, 192),
                (0x02179908, 0x021CAC20, 416, 192),
                (0x02179970, 0x02187A14, 416, 192),
                (0x021799DC, 0x02187A34, 416, 192),
                (0x02179D98, 0x02187A50, 416, 192),
                (0x02179DA4, 0x020B2534, 0, 416),
                (0x02179DA8, 0x02178FF8, 416, 0),
                (0x02179DB0, 0x021CACC4, 416, 192),
                (0x0217A4C0, 0x0212606C, 0, 128),
                *((0x0217A4C4 + i * 4, 0x02187B00 + i * 4, 416, 192) for i in range(7)),
                (0x0217A968, 0x020B7C8C, 0, 416),
                (0x0217A96C, 0x02187980, 416, 192),
                (0x0217A970, 0x02187998, 416, 192),
                (0x0217A974, 0x021CABF8, 416, 192),
                (0x0217A978, 0x021CABF4, 416, 192),
                (0x0217A97C, 0x021CABF0, 416, 192),
                (0x0217A980, 0x021879B4, 416, 192),
                (0x0217A984, 0x021CABFC, 416, 192),
                (0x0217A988, 0x021CAB4C, 416, 192),
                (0x0217A98C, 0x021CAC08, 416, 192),
                (0x0217A990, 0x021CAC10, 416, 192),
                (0x0217A994, 0x021CAC18, 416, 192),
                (0x0217A998, 0x02187B1C, 416, 192),
                (0x0217A99C, 0x021CAC00, 416, 192),
                (0x0217A9A0, 0x021CAC0C, 416, 192),
                (0x0217A9A4, 0x021CAC14, 416, 192),
                (0x0217A9A8, 0x021CAC1C, 416, 192),
                (0x0217A9AC, 0x021CAC04, 416, 192),
                (0x0217A9B0, 0x02187B30, 416, 192),
                (0x0217A9B4, 0x021CAB78, 416, 192),
                (0x0217A9B8, 0x021CAB84, 416, 192),
                (0x0217A9BC, 0x021CABA8, 416, 192),
                (0x0217A9C0, 0x021CABCC, 416, 192),
                (0x0217A9C4, 0x02187B48, 416, 192),
                (0x0217A9C8, 0x021CABD8, 416, 192),
                (0x0217A9CC, 0x021CABD4, 416, 192),
                (0x0217A9D0, 0x021CABD0, 416, 192),
                (0x0217A9D4, 0x021CABDC, 416, 192),
                (0x0217A9D8, 0x02187B60, 416, 192),
                (0x0217A9DC, 0x021CABE8, 416, 192),
                (0x0217A9E0, 0x021CABE4, 416, 192),
                (0x0217A9E4, 0x021CABE0, 416, 192),
                (0x0217A9E8, 0x021CABEC, 416, 192),
                (0x0217A9EC, 0x02187B78, 416, 192),
                (0x0217A9F0, 0x021CAB98, 416, 192),
                (0x0217A9F4, 0x021CAB94, 416, 192),
                (0x0217A9F8, 0x021CAB90, 416, 192),
                (0x0217A9FC, 0x021CAB9C, 416, 192),
                (0x0217AA00, 0x02187B8C, 416, 192),
                (0x0217AA04, 0x021CAB80, 416, 192),
                (0x0217AA08, 0x021CABB4, 416, 192),
                (0x0217AA0C, 0x021CABB0, 416, 192),
                (0x0217AA10, 0x021CAB6C, 416, 192),
                (0x0217AA14, 0x02187BA4, 416, 192),
                (0x0217AA18, 0x021CAB4C, 416, 192),
                (0x0217AA1C, 0x021CAB70, 416, 192),
                (0x0217AA20, 0x021CAB50, 416, 192),
                (0x0217AA24, 0x021CABAC, 416, 192),
                (0x0217ACB8, 0x021CAB4C, 416, 192),
                (0x0217B5E8, 0x021CAB4C, 416, 192),
                (0x0217B5EC, 0x021878D0, 416, 192),
                (0x0217B638, 0x021CAB4C, 416, 192),
                (0x0217B63C, 0x021878FC, 416, 192),
                (0x0217B838, 0x021CAB4C, 416, 192),
                (0x0217B83C, 0x02187928, 416, 192),
                (0x0217B8C8, 0x021CAB4C, 416, 192),
                (0x0217B8CC, 0x021878A4, 416, 192),
                (0x0217B8D0, 0x02187954, 416, 192),
                (0x0217BCD8, 0x020B878C, 0, 128),
                (0x0217BFA0, 0x021CAB4C, 416, 192),
                (0x0217BFA4, 0x020B878C, 0, 128),
                (0x0217BFB0, 0x021CACC4, 416, 192),
                (0x0217BFB4, 0x0212406C, 0, 128),
                (0x0217CA00, 0x020B878C, 0, 128),
                (0x0217CA04, 0x020B9130, 0, 128),
                (0x0217CA0C, 0x020B9132, 0, 128),
                (0x0217CB4C, 0x021CAB4C, 416, 192),
                (0x0217CB50, 0x020B9130, 0, 128),
                (0x0217CB58, 0x020B9132, 0, 128),
                (0x0217CFA4, 0x021CAB4C, 416, 192),
                (0x0217CFA8, 0x021CACC4, 416, 192),
                (0x0217D080, 0x021235C0, 0, 128),
                (0x0217D084, 0x02187FC8, 416, 192),
                (0x0217D198, 0x020B7C8C, 0, 128),
                (0x0217D19C, 0x0215C64C, 192, 0),
                (0x0217D1A0, 0x021CAF8C, 416, 192),
                (0x0217D1A4, 0x021CAB4C, 416, 192),
                (0x0217D1A8, 0x020B8C8C, 0, 128),
                (0x0217D1AC, 0x0214CEF4, 0, 128),
                (0x0217D1B0, 0x0214E104, 0, 128),
                (0x0217D1B4, 0x0219155C, 128, 96),
                (0x0217E530, 0x0217D094, 416, 192),
                (0x0217F8F4, 0x0217D094, 416, 192),
            ],
        ),
    ],
)
def test_handoff_rejects_wrong_owner_or_missing_growth(module, start, padding, sites):
    peers = {f"ov{i:03}": (i, 0x0215CA40) for i in (29, 30, 32)}
    layout = expected_layout("shift-handoff", MODULES | peers)
    original = bytearray(sites[-1][0] - start + 4)
    shifted = bytearray(len(original) + padding)
    for site, target, delta, _ in sites:
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start + padding, target + delta)
    check_callbacks(module, start, original, shifted, layout)
    for site, target, _, wrong in sites:
        broken = shifted.copy()
        struct.pack_into("<I", broken, site - start + padding, target + wrong)
        with pytest.raises(SystemExit, match=f"{module} callback/data {site:#010x}"):
            check_callbacks(module, start, original, broken, layout)


def test_lp_bar_pointers_after_main_growth():
    layout = expected_layout("shift", {"ov021": (21, BASE)})
    original = bytearray(0x0215962C - BASE)
    shifted = original.copy()
    sites = {}
    for pool in (0x02159434, 0x02159620):
        for i, (target, delta) in enumerate(((0x0212406C, 128), (0x020B8FD8, 96), (0x0215D690, 128))):
            sites[pool + 4 * i] = target, delta
    for site, (target, delta) in sites.items():
        struct.pack_into("<I", original, site - BASE, target)
        struct.pack_into("<I", shifted, site - BASE, target + delta)
    check_callbacks("ov021", BASE, original, shifted, layout)
    for site in sites:
        broken = shifted.copy()
        broken[site - BASE] ^= 0x20
        with pytest.raises(SystemExit, match=f"ov021 callback/data {site:#010x}"):
            check_callbacks("ov021", BASE, original, broken, layout)


def test_duelist_import_after_main_growth():
    start = 0x0214C840
    layout = expected_layout("shift", {"ov007": (7, start)})
    original = bytearray(0x0215AF70 - start)
    shifted = bytearray(len(original))
    literals = (0x02160A68, 0x020B89AE, 0x020B7C8C)
    struct.pack_into("<3I", original, 0x0215AF64 - start, *literals)
    struct.pack_into("<3I", shifted, 0x0215AF64 - start, literals[0] + 192, literals[1] + 96, literals[2] + 96)
    check_callbacks("ov007", start, original, shifted, layout)
    for site in (0x0215AF64, 0x0215AF68, 0x0215AF6C):
        broken = shifted.copy()
        broken[site - start] ^= 0x20
        with pytest.raises(SystemExit, match=f"ov007 callback/data {site:#010x}"):
            check_callbacks("ov007", start, original, broken, layout)


@pytest.mark.parametrize("variant,menu,parent,local", [
    ("shift-ov035", 0, 0, 256),
    ("shift-menu", 96, 192, 256),
])
def test_menu_destination_growth(variant, menu, parent, local):
    start = 0x0215CA40
    modules = MODULES | {"ov018": (18, 0x0214C840), "ov035": (35, start)}
    layout = expected_layout(variant, modules)
    markers = {name: f"        {name.upper()}_TEXT_START = .;\n" for name in modules}
    script = "    __CODE_HI = ADDR(SPACE);\n    SPACE : ORIGIN = AFTER(OV031)\n{\n"
    linked = link_layout(script + "".join(markers.values()) + "}\n", variant)
    for name, size in (("ov018", menu), ("ov028", parent), ("ov031", 224 if parent else 0), ("ov035", local)):
        tail = linked.split(markers[name])[1].lstrip()
        if size:
            assert tail.startswith(f". = . + {size};")
        else:
            assert not tail.startswith(". = . +")
    assert layout.displacement("ov035", 0x021650C8) == parent + local
    assert layout.displacement("ov031", 0x0215F568) == (416 if parent else 0)

    # The outgoing callback refers back to 18, while the context belongs to 35.
    targets = (0x020B7C8C, 0x0215C64C, 0x02167B0C, 0x020B8C8C, 0x0214E104)
    deltas = (0, parent, parent + local, 0, menu)
    offset = 0x02165178 - start
    original = bytes(offset) + struct.pack("<5I", *targets)
    shifted = bytearray(offset + local) + struct.pack("<5I", *(x + d for x, d in zip(targets, deltas)))
    check_callbacks("ov035", start, original, shifted, layout)
    for i, target in enumerate(targets):
        broken = shifted.copy()
        wrong = parent if i == 2 else parent + local
        struct.pack_into("<I", broken, offset + local + i * 4, target + wrong)
        with pytest.raises(SystemExit, match=f"ov035 callback/data {0x02165178 + i * 4:#010x}"):
            check_callbacks("ov035", start, original, broken, layout)


def test_new_game_layout():
    script = """    __CODE_HI = ADDR(SPACE);
    SPACE : ORIGIN = AFTER(OV031)
{
        OV013_TEXT_START = .;
        OV018_TEXT_START = .;
}
"""
    linked = link_layout(script, "shift-setup")
    for module, size in (("OV013", 64), ("OV018", 160)):
        assert f"{module}_TEXT_START = .;\n        . = . + {size};" in linked


@pytest.mark.parametrize(
    "module,padding,ends,sites",
    [
        (
            "ov013",
            64,
            (0x021536A0, 0x02153784, 0x021539B0, 0x02153F50),
            [
                (0x0214CCF8, 0x02154180, 64),
                (0x0214CD08, 0x021D4180, 64),
                (0x0214CD0C, 0x021D41A8, 64),
                (0x0214CD10, 0x021D42E4, 64),
                (0x0214CD14, 0x021D4224, 64),
                (0x0214CD18, 0x021D42B0, 64),
                (0x0214CD1C, 0x02154104, 64),
                (0x0214CDB8, 0x021D4224, 64),
                (0x0214CDBC, 0x021D42B0, 64),
                (0x0214CDC0, 0x02154104, 64),
                (0x0214CEE0, 0x02154100, 64),
                (0x0214CEEC, 0x021D4224, 64),
                (0x0214CEF0, 0x021D42B0, 64),
                (0x0214CF4C, 0x02154104, 64),
                (0x0214CF50, 0x02153680, 64),
                (0x0214CF54, 0x0214E104, 160),
                (0x0214D064, 0x02153828, 64),
                (0x0214DF50, 0x021D4180, 64),
                (0x0214DF54, 0x02153778, 64),
                (0x0214E190, 0x021534E4, 64),
                (0x0214EA54, 0x021534E4, 64),
                (0x0214EB14, 0x021D41A8, 64),
                (0x0214EB18, 0x021D41C4, 64),
                (0x0214EB1C, 0x021D41C8, 64),
                (0x0214EB20, 0x0212406C, 0),
                (0x0214EB24, 0x02154104, 64),
                (0x0214EB70, 0x021D41A8, 64),
                (0x0214EB74, 0x021539A4, 64),
                (0x02151680, 0x0214C2C8, 0),
                (0x02151684, 0x02143EE0, 0),
                (0x021516DC, 0x02154104, 64),
                (0x021516E0, 0x0214C2C8, 0),
                (0x02151738, 0x02154104, 64),
                (0x0215173C, 0x0214C2C8, 0),
                (0x0215176C, 0x02019C65, 0),
                (0x02151770, 0x02154104, 64),
                (0x02151790, 0x02154104, 64),
                (0x02151794, 0x02019C85, 0),
                (0x02151884, 0x021D42B0, 64),
                (0x0215188C, 0x0214C2C8, 0),
                (0x02151890, 0x02151674, 64),
                (0x021518AC, 0x0214C2C8, 0),
                (0x021518C4, 0x0214C2C8, 0),
                (0x021519B0, 0x0214C2C8, 0),
                (0x02151BFC, 0x021D42C0, 64),
                (0x0215298C, 0x0214C22C, 0),
                (0x02152AC0, 0x021D42E4, 64),
                (0x02152AC4, 0x02153F44, 64),
                (0x02152D80, 0x0214C22C, 0),
                (0x02152E40, 0x0214C22C, 0),
                (0x02152E54, 0x0214C22C, 0),
                (0x02152E58, 0x02141730, 0),
                (0x02153680, 0x0214CADC, 64),
                (0x02153684, 0x0214DF08, 64),
                (0x02153688, 0x02152A70, 64),
                (0x0215368C, 0x0214EB28, 64),
                (0x02153690, 0x021469DC, 0),
                (0x02153694, 0x0214CC30, 64),
                (0x02153698, 0x0214CD20, 64),
                (0x0215369C, 0x0214CE60, 64),
                (0x02153778, 0x0214D340, 64),
                (0x0215377C, 0x0214DAD4, 64),
                (0x02153780, 0x0214DEA8, 64),
                (0x021539A4, 0x0214E194, 64),
                (0x021539A8, 0x0214E754, 64),
                (0x021539AC, 0x0214EA58, 64),
                (0x02153F44, 0x02151CF8, 64),
                (0x02153F48, 0x02152448, 64),
                (0x02153F4C, 0x021529A8, 64),
            ],
        ),
        (
            "ov018",
            160,
            (0x0215C0BC,),
            [
                (0x0214D83C, 0x020B98FC, 0),
                (0x0214D840, 0x0215E68C, 160),
                (0x0214D844, 0x020B8C8C, 0),
                (0x0214D850, 0x020B9130, 0),
                (0x0214D858, 0x020B9132, 0),
                (0x0214D85C, 0x020B7C8C, 0),
                (0x0214D860, 0x0215E680, 160),
                (0x0214D870, 0x0212406C, 0),
                (0x0214D874, 0x0215F348, 160),
                (0x0214D898, 0x022370EC, 160),
                (0x0214D8A4, 0x02236D40, 160),
                (0x0214D8A8, 0x02236450, 160),
                (0x0214D8AC, 0x020B8E8C, 0),
                (0x0214D8BC, 0x0214CF98, 160),
                (0x0214E08C, 0x02151FB8, 0),
                (0x0214E090, 0x021A369C, 0),
                (0x0214E094, 0x0219155C, 0),
                (0x0214E098, 0x02152150, 0),
                (0x0214E0BC, 0x0214D814, 0),
                (0x0214E1E4, 0x0215E68C, 160),
                (0x0214E1E8, 0x0215C0B0, 160),
                (0x0214E1EC, 0x0215E680, 160),
                (0x0214E1F0, 0x0215E740, 160),
                (0x0214EAB4, 0x0214C22C, 0),
                (0x0214F038, 0x0215E68C, 160),
                (0x02151E38, 0x0215E68C, 160),
                (0x02151E3C, 0x02236450, 160),
                (0x02151E48, 0x020B8F3C, 0),
                (0x02151E4C, 0x0215C5B0, 160),
                (0x02151E50, 0x0215C9D4, 160),
                (0x02151E54, 0x0215C9EC, 160),
                (0x02151E58, 0x0215CA04, 160),
                (0x02151E5C, 0x0215CA20, 160),
                (0x02151E60, 0x0215CA38, 160),
                (0x02151E64, 0x0215CA58, 160),
                (0x02151E68, 0x0215CA74, 160),
                (0x02151E6C, 0x0215CA94, 160),
                (0x02151E70, 0x0215CAB4, 160),
                (0x02151E74, 0x0215CAD4, 160),
                (0x02151E78, 0x0215CAF8, 160),
                (0x02151E7C, 0x0215E680, 160),
                (0x02151E80, 0x0215CB1C, 160),
                (0x02151E90, 0x0209B4B4, 0),
                (0x02151E98, 0x020B8E8C, 0),
                (0x02151E9C, 0x022370B0, 160),
                (0x0215686C, 0x02236D40, 160),
                (0x02156870, 0x0215CD38, 160),
                (0x02156874, 0x0215CD50, 160),
                (0x02156878, 0x0209B4B4, 0),
                (0x0215C0B0, 0x0214D8B0, 160),
                (0x0215C0B4, 0x0214D8C0, 160),
                (0x0215C0B8, 0x0214D950, 160),
                (0x0214D8E4, 0x02236450, 160),
                (0x0214D908, 0x0215E680, 160),
                (0x0214D94C, 0x0215E68C, 160),
                (0x0214E040, 0x0215E680, 160),
                (0x0214E044, 0x0215E68C, 160),
                (0x0214E04C, 0x02236450, 160),
                (0x0214E050, 0x020B8F38, 0),
                (0x0214E054, 0x020B913A, 0),
                (0x0214E058, 0x020B8C8C, 0),
                (0x0214E070, 0x0215F568, 0),
                (0x0214E100, 0x021650C8, 0),
                (0x0214EFEC, 0x0215E68C, 160),
                (0x0214EFF0, 0x0215C184, 160),
                (0x0214EFF8, 0x02236D40, 160),
                (0x0214EFFC, 0x0214EE78, 160),
                (0x0214F000, 0x0214EE94, 160),
                (0x021515E8, 0x0215C2D8, 160),
                (0x021547F0, 0x02236D40, 160),
                (0x021547F4, 0x0215E68C, 160),
                (0x021547F8, 0x020B9130, 0),
                (0x021547FC, 0x020B9132, 0),
                (0x02154804, 0x0217F7A4, 0),
                (0x02154808, 0x0215E680, 160),
                (0x02154814, 0x0215C5C0, 160),
                (0x02154818, 0x020B878C, 0),
                (0x02154820, 0x0215C178, 160),
                (0x02154824, 0x02236D80, 160),
                (0x02154828, 0x022370B0, 160),
                (0x02154D18, 0x0215E68C, 160),
                (0x02154D1C, 0x0215C5B0, 160),
                (0x02154D20, 0x020B2534, 0),
                (0x02154D28, 0x0212406C, 0),
                (0x02154D34, 0x020B8E8C, 0),
                (0x02154D3C, 0x0215E680, 160),
                (0x02154EE4, 0x0215E68C, 160),
                (0x02154EE8, 0x0212406C, 0),
                (0x02154EF0, 0x020B8E8C, 0),
                (0x02154EF8, 0x022370B0, 160),
                (0x02154EFC, 0x0215C5C0, 160),
                (0x02154F00, 0x0215C5B0, 160),
                (0x021552D8, 0x0215E68C, 160),
                (0x021552DC, 0x0215CD00, 160),
                (0x021552E0, 0x020B2534, 0),
                (0x0215554C, 0x0215E680, 160),
                (0x02155550, 0x0215CD20, 160),
                (0x02155554, 0x0215CA04, 160),
                (0x02155558, 0x020B2534, 0),
                (0x021556D4, 0x0212606C, 0),
                (0x021556E4, 0x0215E68C, 160),
                (0x021556E8, 0x0212406C, 0),
                (0x02155E34, 0x02236D40, 160),
                (0x02156D54, 0x0215CD6C, 160),
                (0x02156D58, 0x0215CD38, 160),
                (0x02156D5C, 0x020B2534, 0),
                (0x02156D60, 0x0215CD88, 160),
                (0x02156D64, 0x0215CDA4, 160),
                (0x021572B4, 0x020B878C, 0),
                (0x021572C0, 0x02156DB4, 160),
                (0x021572C4, 0x020B8F6C, 0),
                (0x021572C8, 0x020B8F1C, 0),
                (0x0214E0FC, 0x02019359, 0),
                (0x0215345C, 0x02236348, 160),
                (0x02153E38, 0x022370B0, 160),
                (0x02159384, 0x022370B0, 160),
                (0x02159388, 0x02236450, 160),
                (0x0215938C, 0x02236348, 160),
                (0x02159390, 0x020B8E8C, 0),
                (0x02159394, 0x0215E680, 160),
                (0x02159398, 0x0215CE6C, 160),
                (0x0215939C, 0x0212606C, 0),
                (0x021593A0, 0x0215CE8C, 160),
                (0x021593A4, 0x02158E68, 160),
                (0x021593A8, 0x0215CE08, 160),
                (0x021593AC, 0x0215CEAC, 160),
                (0x021593B0, 0x0215CEC8, 160),
                (0x02159494, 0x02236348, 160),
                (0x02159498, 0x0215E68C, 160),
                (0x0215949C, 0x0215E680, 160),
                (0x021594A0, 0x0215CE08, 160),
                (0x021594A4, 0x020B8E8C, 0),
                (0x02159618, 0x0212406C, 0),
                (0x0215961C, 0x0215E680, 160),
                (0x02159620, 0x02236348, 160),
                (0x02159624, 0x0215CE08, 160),
                (0x02159628, 0x02236450, 160),
                (0x02159D38, 0x02236348, 160),
                (0x02159D3C, 0x0215CE08, 160),
                (0x02159D40, 0x0214C22C, 0),
                (0x02159D44, 0x0215E680, 160),
                (0x02159D48, 0x020B878C, 0),
                (0x02159D4C, 0x0215C178, 160),
                (0x02159D50, 0x02236D40, 160),
                (0x02159E18, 0x02236D40, 160),
                (0x02159E20, 0x0215E680, 160),
                (0x02159EC8, 0x0215CE08, 160),
                (0x02159ECC, 0x020B2534, 0),
                (0x02159F44, 0x0212606C, 0),
                (0x0215C5D4, 0x0215C3A8, 160),
                (0x0215C5E8, 0x0215C498, 160),
                (0x0215C5FC, 0x0215C420, 160),
                (0x0215C610, 0x0215C524, 160),
                (0x0215C624, 0x0215C344, 160),
                (0x0215C638, 0x0215C308, 160),
            ],
        ),
    ],
)
def test_new_game_checks_local_and_shared_pointers(module, padding, ends, sites):
    start = 0x0214C840
    layout = expected_layout(
        "shift-setup", {"ov013": (13, start), "ov018": (18, start)}
    )
    last = max(*ends, *(site for site, _, _ in sites))
    original = bytearray(last - start + 4)
    shifted = bytearray(len(original) + padding)
    for site, target, delta in sites:
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start + padding, target + delta)
    check_callbacks(module, start, original, shifted, layout)
    for site, target, delta in sites:
        broken = shifted.copy()
        wrong = 0 if delta == padding else padding
        struct.pack_into("<I", broken, site - start + padding, target + wrong)
        with pytest.raises(SystemExit, match=f"{module} callback/data {site:#010x}"):
            check_callbacks(module, start, original, broken, layout)
    for end in ends:
        broken = shifted.copy()
        broken[end - start + padding] = 1
        with pytest.raises(SystemExit, match="terminator"):
            check_callbacks(module, start, original, broken, layout)


@pytest.mark.parametrize("variant,delta", [
    ("shift-ov000", 32), ("shift-ov006", 96), ("shift-handoff", 128),
])
def test_delayed_menu_exits_follow_overlay_six(variant, delta):
    start = 0x0214C840
    layout = expected_layout(variant, MODULES | {"ov018": (18, start), "ov035": (35, 0x0215CA40)})
    original = bytearray(0x0215C650 - start)
    shifted = original.copy()
    targets = (0x02151FB8, 0x021A369C, 0x0219155C, 0x02152150)
    for i, target in enumerate(targets):
        offset = 0x0214E08C - start + 4 * i
        struct.pack_into("<I", original, offset, target)
        struct.pack_into("<I", shifted, offset, target + delta)
    # Growing overlay 28 in shift-handoff moves both destination bases.
    for site, target, movement in (
        (0x0214E070, 0x0215F568, 416),
        (0x02154804, 0x0217F7A4, 416),
        (0x0214E100, 0x021650C8, 192),
    ):
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start, target + (movement if variant == "shift-handoff" else 0))
    check_callbacks("ov018", start, original, shifted, layout)
    for i, target in enumerate(targets):
        site = 0x0214E08C + 4 * i
        broken = shifted.copy()
        struct.pack_into("<I", broken, site - start, target)
        with pytest.raises(SystemExit, match=f"ov018 callback/data {site:#010x}"):
            check_callbacks("ov018", start, original, broken, layout)


def test_name_dispatch_moves_with_overlay_1_and_main():
    start = 0x02141700
    layout = expected_layout("shift", {"ov001": (1, start)})
    original = bytearray(0x0214BA98 - start)
    shifted = bytearray(len(original) + 64)
    sites = {
        0x02146A34: 0x0214C3B4,
        0x02146A38: 0x0214BA88,
        0x0214BA88: 0x02146458,
        0x0214BA8C: 0x02146950,
        0x0214BA90: 0x021469A0,
    }
    for site, target in sites.items():
        struct.pack_into("<I", original, site - start, target)
        struct.pack_into("<I", shifted, site - start + 64, target + 192)
    check_callbacks("ov001", start, original, shifted, layout)
    for site, target in sites.items():
        broken = shifted.copy()
        struct.pack_into("<I", broken, site - start + 64, target + 128)
        with pytest.raises(SystemExit, match=f"ov001 callback/data {site:#010x}"):
            check_callbacks("ov001", start, original, broken, layout)
    shifted[-4] = 1
    with pytest.raises(SystemExit, match="terminator"):
        check_callbacks("ov001", start, original, shifted, layout)
