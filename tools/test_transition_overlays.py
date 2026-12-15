"""Independent expectations for BYYP's overlay 2 -> 16 -> 31 transitions."""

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
    original = struct.pack("<I", target)
    shifted = bytes(padding) + struct.pack("<I", target + delta)
    check_callbacks(module, site, original, shifted, layout)
    with pytest.raises(SystemExit, match=module):
        check_callbacks(module, site, original, bytes(padding) + original, layout)


@pytest.mark.parametrize(
    "module,start,padding,sites",
    [
        (
            "ov006",
            BASE,
            96,
            [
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
                (0x0215F734, 0x0217D094, 416, 192),
                (0x0216D988, 0x02151434, 192, 0),
                (0x0217A9B0, 0x02187B30, 416, 192),
                (0x0217A9C4, 0x02187B48, 416, 192),
                (0x0217A9D8, 0x02187B60, 416, 192),
                (0x0217A9EC, 0x02187B78, 416, 192),
                (0x0217BFA0, 0x021CAB4C, 416, 192),
                (0x0217BFA4, 0x020B878C, 0, 128),
                (0x0217D19C, 0x0215C64C, 192, 0),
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
    layout = expected_layout("shift-handoff", MODULES)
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
