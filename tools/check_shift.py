#!/usr/bin/env python3
"""Check the BYYP shift, shift-duel, shift-aliases and shift-transitions fixtures."""

import argparse
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

from fix_header_crc import HEADER_CRC, SECURE_AREA_CRC, crc16, secure_crc

AI_TEXT_END = 0x02391590

# Original addresses, independent of the generated layouts and output maps.
INSERTIONS = {
    "shift": {
        "main": [(0x02018230, 64), (0x0209C56C, 32), (0x02111154, 32)],
        "ov001": [(0x02141728, 64)],
    },
    "shift-ov003": {"ov003": [(0x0226C210, 64)]},
    "shift-ov005": {"ov005": [(0x022C5900, 64)]},
    "shift-ov047": {"ov047": [(0x022DC640, 64)]},
    "shift-ov049": {"ov049": [(0x022DC640, 64)]},
    "shift-shared": {"ov047": [(0x022DC640, 64)], "ov049": [(0x022DC640, 128)]},
    "shift-ov000": {"ov000": [(0x02141700, 32)]},
    "shift-ov002": {"ov002": [(0x02151B00, 64)]},
    "shift-ov006": {"ov006": [(0x02151B00, 96)]},
    "shift-ov016": {"ov016": [(0x02151B00, 128)]},
    "shift-ov028": {"ov028": [(0x0214C840, 192)]},
    "shift-ov031": {"ov031": [(0x0215CA40, 224)]},
    "shift-ov035": {"ov035": [(0x0215CA40, 256)]},
    "shift-setup": {"ov013": [(0x0214C840, 64)], "ov018": [(0x0214C840, 160)]},
    "shift-transition": {
        "ov000": [(0x02141700, 32)],
        "ov002": [(0x02151B00, 64)],
        "ov016": [(0x02151B00, 128)],
        "ov028": [(0x0214C840, 192)],
    },
}
INSERTIONS["shift-handoff"] = {
    **INSERTIONS["shift-transition"],
    **INSERTIONS["shift-ov006"],
    **INSERTIONS["shift-ov031"],
}
INSERTIONS["shift-menu"] = {
    "ov018": [(0x0214C840, 96)],
    **INSERTIONS["shift-ov028"],
    **INSERTIONS["shift-ov031"],
    **INSERTIONS["shift-ov035"],
}
OVERLAY = struct.Struct("<8I")
OVERLAY_COUNT = 50


def word(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def check(label: str, actual: int, expected: int) -> None:
    if actual != expected:
        sys.exit(f"{label}: got {actual:#010x}, expected {expected:#010x}")


def overlays(rom: bytes) -> dict[str, tuple[int, ...]]:
    offset, size = struct.unpack_from("<II", rom, 0x50)
    check("ARM9 overlay table size", size, OVERLAY_COUNT * OVERLAY.size)
    entries = {f"ov{row[0]:03}": row for row in OVERLAY.iter_unpack(rom[offset:offset + size])}
    check("unique overlay IDs", len(entries), OVERLAY_COUNT)
    return entries


@dataclass
class Layout:
    variant: str
    bases: dict[str, int]

    def offset(self, module: str, address: int) -> int:
        """Bytes inserted before this address inside its own module."""
        changes = INSERTIONS[self.variant].get(module, ())
        return sum(size for start, size in changes if address >= start)

    def displacement(self, module: str, address: int) -> int:
        return self.bases.get(module, 0) + self.offset(module, address)


def expected_layout(variant: str, original: dict[str, tuple[int, ...]]) -> Layout:
    # Only the branches whose largest parent grows move to a new base.
    bases = {}
    for module, row in original.items():
        if variant == "shift":
            bases[module] = 192 if row[1] in (0x0214C840, 0x0215CA40) else 128
        elif "ov000" in INSERTIONS[variant] and row[1] == 0x02151B00:
            bases[module] = 32
        elif "ov028" in INSERTIONS[variant] and row[1] == 0x0215CA40:
            bases[module] = 192
        elif (
            (variant == "shift-ov003" and module in {"ov005", "ov041", "ov047", "ov048", "ov049"})
            or (variant in ("shift-ov047", "shift-shared") and module == "ov048")
        ):
            bases[module] = 64
        else:
            bases[module] = 0
    return Layout(variant, bases)


def destination(kind: str, address: int, value: int) -> int:
    """Decode ARMv5 B/BL/BLX and Thumb-1 BL/BLX, including the aligned BLX PC."""
    if kind in ("load", "overlay_id") or kind.startswith("link_time_const"):
        return value
    if kind in ("thumb_call", "thumb_call_arm"):
        offset = ((value & 0x7FF) << 12) | (((value >> 16) & 0x7FF) << 1)
        pc = address + 4
        if kind == "thumb_call_arm":
            pc &= ~3
        return pc + (offset ^ 0x400000) - 0x400000
    if kind in ("arm_call", "arm_call_thumb", "arm_branch"):
        offset = (value & 0xFFFFFF) << 2
        if kind == "arm_call_thumb":
            offset |= (value >> 23) & 2
        return address + 8 + (offset ^ 0x2000000) - 0x2000000
    raise ValueError(f"Unknown relocation kind {kind}")


def check_callbacks(module: str, start: int, original: bytes, shifted: bytes, layout: Layout) -> None:
    """Also check known pointers independently of relocs.txt, so omissions fail."""
    # Each tuple is (literal address, target module), including the New Game
    # callback and an indirect call in the country selection screen.
    sites = {
        "main": [
            (0x02015FC8, "ov002"),
            # Localized open, heap selection, LZ marker and the File_Free tail call.
            *[(site, "main") for site in range(0x020168DC, 0x020168E8, 4)],
            *[(site, "main") for site in range(0x02016A38, 0x02016A48, 4)],
            (0x02016AAC, "main"),
            *[(site, "main") for site in range(0x02016BF0, 0x02016C00, 4)],
            (0x02016C80, "main"),
            # Player profile subregions, first deck and opponent name language.
            *[(site, "main") for site in range(0x02017FC0, 0x02017FDC, 4)],
            (0x02017FF4, "main"),
            (0x020180CC, "main"),
            (0x020181E8, "main"),
            (0x02018224, "main"),
            # Saved and explicit player decks. Both literal pools move with the code.
            *[(site, "main") for site in range(0x02018714, 0x02018778, 4)],
            *[(site, "main") for site in range(0x02018804, 0x0201884C, 4)],
            # Partner and opponent slots. Skip masks, flag IDs and field offsets.
            (0x0201896C, "main"),
            *[(site, "main") for site in range(0x02018974, 0x020189B0, 4)],
            (0x020189B4, "main"),
            (0x02018B74, "main"),
            (0x02018B7C, "main"),
            (0x02018B80, "main"),
            *[(site, "main") for site in range(0x02018B94, 0x02018BAC, 4)],
            *[(site, "main") for site in range(0x02018BB0, 0x02018BD8, 4)],
            # Duelist transfers between setup slots and overlay records.
            *[(site, "main") for site in range(0x02018CBC, 0x02018CF4, 4)],
            *[(site, "main") for site in range(0x02018DC4, 0x02018DFC, 4)],
            # Story modes 8 and 9, including the Thumb reset wrapper.
            (0x02019098, "main"),
            (0x020190A0, "main"),
            (0x020190A4, "main"),
            *[(site, "main") for site in range(0x020190B0, 0x020190CC, 4)],
            *[(site, "main") for site in range(0x020190D4, 0x020190E0, 4)],
            (0x020190E4, "main"),
            (0x020191D0, "main"),
            *[(site, "main") for site in range(0x020191D8, 0x020191E4, 4)],
            (0x020191E8, "main"),
            *[(site, "main") for site in range(0x020191F0, 0x02019204, 4)],
            # Slot options, link timers and the three overlay 6 return callbacks.
            *[(site, "main") for site in range(0x02019224, 0x02019230, 4)],
            *[(site, "main") for site in range(0x02019284, 0x02019294, 4)],
            *[(site, "main") for site in range(0x020192D8, 0x020192E8, 4)],
            *[(site, "ov006") for site in range(0x02019320, 0x0201932C, 4)],
            # Duel stages, action log, Thumb restart and both opponent tables.
            *[(site, "main") for site in range(0x020195F8, 0x02019608, 4)],
            (0x02019608, "ov006"),
            *[(site, "main") for site in range(0x0201960C, 0x0201961C, 4)],
            (0x0201961C, "ov007"),
            (0x02019620, "main"),
            (0x02019624, "ov003"),
            (0x02019634, "ov003"),
            (0x02019638, "main"),
            (0x0201963C, "ov046"),
            (0x02019640, "main"),
            (0x02019644, "main"),
            (0x02019648, "ov040"),
            (0x0201964C, "main"),
            *[(site, "main") for site in range(0x02019870, 0x0201987C, 4)],
            (0x02019880, "main"),
            (0x02019888, "main"),
            (0x0201988C, "main"),
            (0x02019890, "ov040"),
            (0x02019894, "ov042"),
            (0x02019898, "main"),
            (0x0201989C, "ov008"),
            (0x020198A0, "ov006"),
            (0x020198A4, "ov007"),
            (0x02019C7C, "main"),
            (0x02019C9C, "main"),
            # Link duel setup fields and the two Thumb tail calls.
            (0x0201AF2C, "main"),
            (0x0201AF4C, "main"),
            (0x0201AF8C, "main"),
            (0x0201AF94, "main"),
            # Last palette size, shared by PALT and texture uploads.
            (0x0201B6FC, "main"),
            # Palette, transparency and packed-pixel tables in both tile expanders.
            (0x0201C57C, "main"),
            (0x0201C584, "main"),
            (0x0201C588, "main"),
            (0x0201C6C0, "main"),
            (0x0201CA74, "main"),
            (0x0201CA7C, "main"),
            (0x0201CA80, "main"),
            (0x0201CB9C, "main"),
            # Pixel shifts, ARM frame setter, object buffers and the sine/cosine table.
            (0x0201D090, "main"),
            (0x0201D0A4, "main"),
            (0x0201D1A0, "main"),
            (0x0201D3DC, "main"),
            (0x0201D3E0, "main"),
            (0x0201D6A0, "main"),
            (0x0201D8A8, "main"),
            (0x0201D970, "main"),
            # Save notices share the brightness state, profile, text page and palette.
            (0x0201DC18, "main"),
            (0x0201DC1C, "main"),
            (0x0201DC24, "main"),
            (0x0201DC28, "main"),
            (0x0201DD50, "main"),
            (0x0201DDE0, "main"),
            (0x0201E06C, "main"),
            (0x0201E070, "main"),
            (0x0201E078, "main"),
            (0x0201E07C, "main"),
            # Script backgrounds use the local pool and a Thumb load callback.
            (0x0201E0C8, "main"),
            (0x0201E0CC, "main"),
            (0x0201E114, "main"),
            (0x0201E15C, "main"),
            (0x0201E160, "main"),
            (0x0201EB24, "main"),
            # Script sprites share one pool, six path formats and a Thumb callback.
            (0x0201F01C, "main"),
            (0x0201F020, "main"),
            (0x0201F098, "main"),
            (0x0201F108, "main"),
            (0x0201F10C, "main"),
            (0x0201FA08, "main"),
            (0x0201FA0C, "main"),
            (0x0201FA80, "main"),
            (0x0201FA84, "main"),
            (0x0201FA88, "main"),
            *[(site, "main") for site in range(0x0201FC54, 0x0201FC64, 4)],
            (0x020200E8, "main"),
            (0x020200EC, "main"),
            (0x020200F0, "main"),
            # The two sub-screen icon paths used by duel notification 38.
            (0x02021CA4, "main"),
            (0x02021CA8, "main"),
            # PAC block chains, normalization, index cache and RomFile tail calls.
            (0x02024170, "main"),
            (0x0202418C, "main"),
            (0x02024190, "main"),
            (0x020241AC, "main"),
            (0x020241B0, "main"),
            (0x020241C8, "main"),
            (0x020241E0, "main"),
            *[(site, "main") for site in range(0x020242A8, 0x020242B4, 4)],
            (0x02024314, "main"),
            (0x02024350, "main"),
            *[(site, "main") for site in range(0x02024540, 0x02024554, 4)],
            *[(site, "main") for site in range(0x02024588, 0x02024598, 4)],
            (0x020246C4, "main"),
            (0x020246D0, "main"),
            (0x020246E0, "main"),
            # ScriptLoad_RunNext state and path markers. Skip the two numeric constants.
            (0x02025CD8, "main"),
            (0x02025CDC, "main"),
            *[(site, "main") for site in range(0x02025CE8, 0x02025CFC, 4)],
        ],
        "ov001": [
            (0x02146A34, "ov001"),
            (0x02146A38, "ov001"),
            *[(site, "ov001") for site in range(0x0214BA88, 0x0214BA94, 4)],
        ],
        "ov002": [
            (0x021522C8, "ov031"),
            (0x02152350, "ov002"),
            (0x02152354, "ov016"),
            (0x02152364, "ov002"),
            (0x02152368, "ov002"),
            (0x0215236C, "ov002"),
            (0x02152370, "ov002"),
        ],
        "ov003": [
            # Stage 1 graphics, including the start, LP select and phase 2 paths.
            *[(site, "ov003") for site in range(0x021421C0, 0x021421D4, 4)],
            *[(site, "ov003") for site in range(0x021421DC, 0x021421F8, 4)],
            (0x021421F8, "main"),
            *[(site, "ov003") for site in range(0x021421FC, 0x02142238, 4)],
            (0x02169DA4, "ov003"),
            (0x02169DAC, "ov003"),
            (0x02169F4C, "ov003"),
            (0x02169F54, "ov003"),
            (0x02169F58, "ov003"),
            # Phase graphics, selection, input, draw and the six asset stems.
            *[(site, "ov003") for site in range(0x0217E914, 0x0217E920, 4)],
            *[(site, "ov003") for site in range(0x0217EB64, 0x0217EB80, 4)],
            (0x0217ED34, "main"),
            *[(site, "ov003") for site in range(0x0217ED38, 0x0217ED44, 4)],
            (0x0217F058, "ov003"),
            (0x0217F05C, "main"),
            (0x0217F060, "ov003"),
            (0x0217F064, "ov003"),
            *[(site, "ov003") for site in range(0x0217F1E4, 0x0217F1FC, 4)],
            *[(site, "ov003") for site in range(0x02292A60, 0x02292A78, 4)],
            (0x0217F3A8, "main"),
            *[(site, "ov003") for site in range(0x0217F3AC, 0x0217F3B8, 4)],
            # Phase notifications, banner update, HUD counters and asset tables.
            (0x02146220, "ov003"),
            (0x02149A30, "main"),
            *[(site, "ov003") for site in range(0x02149A34, 0x02149A40, 4)],
            (0x02149A60, "main"),
            *[(site, "ov003") for site in range(0x02149A64, 0x02149A70, 4)],
            (0x02149A74, "ov003"),
            (0x02149A80, "ov003"),
            # Commands 20, 29 and 3 share active command, query and queue state.
            *[(site, "ov003") for site in range(0x021BB11C, 0x021BB128, 4)],
            (0x021BC24C, "ov003"),
            (0x021BC250, "ov003"),
            (0x021C1370, "ov003"),
            (0x021C1374, "ov003"),
            (0x021C1384, "ov003"),
            # Field notifications, view dispatch and the poll 24 field scan.
            (0x0214B454, "ov003"),
            (0x0214B470, "main"),
            (0x0214B478, "ov003"),
            (0x0214C00C, "ov003"),
            (0x0214C010, "main"),
            *[(site, "ov003") for site in range(0x0214C014, 0x0214C02C, 4)],
            (0x02160A1C, "main"),
            *[(site, "ov003") for site in range(0x02160A20, 0x02160A3C, 4)],
            (0x02160A40, "ov003"),
            (0x02160F84, "main"),
            (0x02160F88, "ov003"),
            *[(site, "ov003") for site in range(0x02160F90, 0x02160FB4, 4)],
            *[(site, "ov003") for site in range(0x02160FB8, 0x02160FC4, 4)],
            # Turn banner paths, owners, affine matrices and OAM manager.
            *[(site, "ov003") for site in range(0x02161324, 0x02161340, 4)],
            (0x02161344, "ov003"),
            (0x02161348, "ov003"),
            (0x02161740, "ov003"),
            (0x02161744, "ov003"),
            (0x0216174C, "ov003"),
            (0x02161750, "ov003"),
            (0x0216175C, "ov003"),
            (0x0216E710, "ov003"),
            *[(site, "ov003") for site in range(0x02184B24, 0x02184B2C, 4)],
            (0x02184C6C, "ov003"),
            (0x02185594, "main"),
            (0x02185598, "ov003"),
            (0x021855F8, "ov003"),
            # File wrappers, graphics owners and the four callback pairs.
            (0x02145788, "ov003"),
            (0x02145790, "ov003"),
            (0x02145798, "ov003"),
            (0x0214579C, "ov003"),
            (0x021457A4, "ov003"),
            # Mode 5 target callback, game state, counters and side.
            (0x021457EC, "ov003"),
            (0x0214C904, "main"),
            (0x0214C908, "ov003"),
            (0x0214C90C, "ov003"),
            (0x02146720, "main"),
            (0x02146738, "main"),
            (0x0214674C, "main"),
            # Four card backs, their palette and the shared thumbnail palette.
            (0x0214ECE8, "ov003"),
            (0x0214ECEC, "main"),
            (0x0214ECF0, "ov003"),
            (0x0214EDCC, "ov003"),
            (0x0214EDFC, "ov003"),
            (0x0214EE3C, "ov003"),
            (0x0214EE40, "ov003"),
            (0x0214EE44, "ov003"),
            (0x0214EF10, "ov003"),
            (0x0214EF18, "ov003"),
            (0x0214EF24, "ov003"),
            # Record placement, final movement update and side-specific coordinates.
            (0x0214F0BC, "ov003"),
            (0x0214F0C0, "ov003"),
            *[(site, "ov003") for site in range(0x0214F43C, 0x0214F450, 4)],
            (0x0216A8DC, "main"),
            (0x0216A9AC, "main"),
            (0x0216AE3C, "main"),
            *[(site, "ov003") for site in range(0x0216AE40, 0x0216AE4C, 4)],
            (0x0216B258, "ov003"),
            (0x0216B59C, "ov003"),
            (0x0216B5A4, "ov003"),
            (0x0216B5A8, "ov003"),
            (0x0216B608, "main"),
            (0x0216B610, "ov003"),
            # Card ID and flags selected by the field slot and subindex.
            (0x0219CBA4, "ov003"),
            (0x0219CD04, "ov003"),
            (0x0219CE0C, "ov003"),
            *[(site, "ov003") for site in range(0x0219CE20, 0x0219CE2C, 4)],
            (0x02169F8C, "ov003"),
            (0x02169FCC, "ov003"),
            (0x02169FD0, "ov003"),
            (0x02169FD4, "ov003"),
            (0x0216A25C, "ov003"),
            (0x0216A264, "ov003"),
            (0x0216A270, "ov003"),
            (0x02183430, "ov003"),
            (0x02183470, "ov003"),
            (0x02183474, "ov003"),
            (0x02183478, "ov003"),
            (0x021839AC, "main"),
            (0x021839D4, "ov003"),
            (0x021839F0, "ov003"),
            (0x021839FC, "ov003"),
            (0x0218CF7C, "ov003"),
            (0x0218CFBC, "ov003"),
            (0x0218CFC0, "ov003"),
            (0x0218CFC4, "ov003"),
            (0x0218D308, "ov003"),
            (0x0218D314, "ov003"),
            (0x0218D318, "ov003"),
            *[(site, "ov003") for site in range(0x021947C0, 0x021947EC, 4)],
            (0x0219CA24, "ov003"),
            *[(site, "ov003") for site in range(0x02291138, 0x02291140, 4)],
            *[(site, "ov003") for site in range(0x02291160, 0x02291178, 4)],
            *[(site, "ov003") for site in range(0x02292CBC, 0x02292CD4, 4)],
            # Draw response, query checks and field position order.
            (0x0224C3AC, "ov003"),
            (0x0224C3B4, "ov003"),
            (0x0224C3E8, "ov003"),
            (0x0224C440, "ov003"),
            (0x0224C444, "ov003"),
            (0x0224C468, "ov003"),
            # Phase availability, tutorial gate, selection reset and action record.
            (0x0224C4C8, "ov003"),
            (0x0224C4EC, "ov003"),
            (0x0224C4F0, "ov003"),
            # Response dispatcher, field scan and both Thumb callbacks in each of 60 rows.
            (0x02195BBC, "ov003"),
            (0x0219AAE8, "ov003"),
            (0x0219AAEC, "ov003"),
            (0x0223A1A8, "ov003"),
            (0x0223A1AC, "ov003"),
            (0x0223A1B0, "ov003"),
            (0x0223A1B4, "ov003"),
            (0x0223A1B8, "ov003"),
            (0x0223A1BC, "ov003"),
            (0x0223A1C0, "ov003"),
            # Response order, window state, query kind and turn player.
            (0x0223A294, "ov003"),
            (0x0223A298, "ov003"),
            (0x0223A2A0, "ov003"),
            (0x0223A2A4, "ov003"),
            (0x02243AA4, "ov003"),
            *[(site, "ov003") for site in range(0x02243DFC, 0x02243E08, 4)],
            (0x02243E38, "ov003"),
            *[(site, "ov003") for site in range(0x02243F28, 0x02243F34, 4)],
            *[(site, "ov003") for site in range(0x02243F98, 0x02243FA8, 4)],
            (0x02243FDC, "ov003"),
            (0x02244014, "ov003"),
            *[(site, "ov003") for site in range(0x02248238, 0x02248248, 4)],
            *[(site, "ov003") for site in range(0x0224C54C, 0x0224C55C, 4)],
            *[(site, "ov003") for site in range(0x0224C624, 0x0224C62C, 4)],
            *[(site, "ov003") for site in range(0x0224C630, 0x0224C63C, 4)],
            (0x0224C664, "ov003"),
            (0x0224C6BC, "ov003"),
            *[(site, "ov003") for site in range(0x0224C7A8, 0x0224C7B8, 4)],
            (0x0224C7BC, "ov003"),
            (0x0224C7D8, "ov003"),
            *[(site, "ov003") for site in range(0x0224CB18, 0x0224CB20, 4)],
            *[(site, "ov003") for site in range(0x0224CB24, 0x0224CB38, 4)],
            (0x0224CB3C, "ov003"),
            (0x0224CB44, "ov003"),
            (0x0224CB4C, "ov003"),
            (0x0224CB54, "ov003"),
            (0x0224CC70, "ov003"),
            *[(site, "ov003") for site in range(0x0224CC78, 0x0224CC84, 4)],
            (0x0224CD04, "ov003"),
            (0x0224CD38, "ov003"),
            *[(site, "ov003") for site in range(0x0224CD64, 0x0224CD6C, 4)],
            (0x022754CC, "ov003"),
            *[(row, "ov003") for row in range(0x02275510, 0x02275AB8, 8)],
            *[(row + offset, "ov003") for row in range(0x0228DDF8, 0x0228E1B8, 16) for offset in (8, 12)],
            (0x0224CD80, "ov003"),
            (0x0224CF58, "ov003"),
            (0x0224D290, "ov003"),
            (0x0224D2A4, "ov003"),
            (0x0224D428, "ov003"),
            *[(site, "ov003") for site in range(0x0219558C, 0x02195598, 4)],
            # Hand movements, card info refresh, summon effect and graveyard digits.
            *[(site, "ov003") for site in range(0x02149A44, 0x02149A50, 4)],
            (0x02149A54, "ov003"),
            (0x0214AACC, "ov003"),
            (0x0214AAD0, "ov003"),
            (0x0214AAE8, "ov003"),
            (0x0214B45C, "ov003"),
            (0x0214B464, "ov003"),
            *[(site, "ov003") for site in range(0x02152F10, 0x02152F28, 4)],
            # Field selection and query masks.
            *[(site, "ov003") for site in range(0x0216A354, 0x0216A36C, 4)],
            (0x0216A638, "ov003"),
            (0x0216A63C, "ov003"),
            (0x0216A640, "main"),
            *[(site, "ov003") for site in range(0x0216D22C, 0x0216D238, 4)],
            (0x0216D3E4, "ov003"),
            *[(site, "ov003") for site in range(0x0219CEC8, 0x0219CEE0, 4)],
            (0x0219D988, "ov003"),
            (0x0219DA18, "ov003"),
            (0x0219DA1C, "ov003"),
            (0x0224B82C, "ov003"),
            (0x0224B830, "ov003"),
            (0x0224B8A8, "ov003"),
            (0x0224B948, "ov003"),
            (0x0224B94C, "ov003"),
            (0x0224B954, "ov003"),
            (0x0224B958, "ov003"),
            (0x0224B96C, "ov003"),
            (0x0224BF38, "ov003"),
            (0x0224BF3C, "ov003"),
            *[(site, "ov003") for site in range(0x0224BF44, 0x0224BF54, 4)],
            (0x0224BF58, "ov003"),
            *[(site, "ov003") for site in range(0x0224C210, 0x0224C220, 4)],
            *[(site, "ov003") for site in range(0x0224C224, 0x0224C238, 4)],
            (0x0224C288, "ov003"),
            # Field input, control selection, draw queue and deck-to-hand transfer.
            (0x0216BACC, "ov003"),
            (0x0216BAD4, "ov003"),
            # Field input and the B path back to the response window.
            (0x0216CDF0, "ov003"),
            (0x0216CDF4, "ov003"),
            (0x0216CDF8, "main"),
            *[(site, "ov003") for site in range(0x0216CDFC, 0x0216CE28, 4)],
            (0x0216CE28, "main"),
            (0x0216CE2C, "ov003"),
            # Position lists, command records and the mode 7 display.
            (0x02163790, "ov003"),
            (0x02163794, "ov003"),
            (0x0216379C, "ov003"),
            (0x021637A8, "ov003"),
            (0x02164564, "ov003"),
            (0x02164574, "ov003"),
            # The effect renderer, sprite and affine callbacks, OAM manager and palette paths.
            (0x0215F930, "ov003"),
            (0x0215F934, "main"),
            (0x0215F948, "ov003"),
            (0x0215F94C, "main"),
            (0x0215F9B0, "ov003"),
            (0x0215F9B4, "ov003"),
            (0x0215FBA4, "ov003"),
            (0x0215FBA8, "ov003"),
            # Six file extensions and the NMAR completion callback.
            *[(site, "ov003") for site in range(0x021684C4, 0x021684E0, 4)],
            (0x02168640, "ov003"),
            # Effect draw and view dispatchers.
            (0x0216957C, "main"),
            *[(site, "ov003") for site in range(0x02169580, 0x02169590, 4)],
            (0x02169598, "ov003"),
            (0x0216CF24, "ov003"),
            (0x0216CF28, "ov003"),
            (0x0216D0AC, "ov003"),
            (0x0216D0B0, "ov003"),
            *[(site, "ov003") for site in range(0x0218E280, 0x0218E290, 4)],
            (0x0218E290, "main"),
            (0x0218E294, "main"),
            (0x0218E2A0, "ov003"),
            (0x0218E630, "ov003"),
            *[(site, "ov003") for site in range(0x0218EC0C, 0x0218EC34, 4)],
            (0x02191848, "ov003"),
            (0x0219184C, "ov003"),
            # Field record draws, cache, OAM and views 11 and 12.
            (0x0214F464, "ov003"),
            (0x0214F474, "ov003"),
            (0x0214FB60, "ov003"),
            (0x0214FB64, "main"),
            (0x0214FB68, "ov003"),
            (0x0214FB6C, "ov003"),
            (0x0214FB74, "ov003"),
            (0x0214FB78, "ov003"),
            (0x0214FB7C, "main"),
            (0x0214FB88, "ov003"),
            (0x0214FB94, "main"),
            # Selected hand card, queued target and palette work buffers.
            (0x0214FCF8, "ov003"),
            (0x0214FCFC, "ov003"),
            (0x0215F6E4, "ov003"),
            (0x0215F6E8, "ov003"),
            (0x0215F83C, "ov003"),
            (0x0215F840, "ov003"),
            *[(site, "ov003") for site in range(0x0214FE6C, 0x0214FE88, 4)],
            (0x0214FFD4, "ov003"),
            *[(site, "ov003") for site in range(0x0215014C, 0x02150158, 4)],
            (0x021506E4, "ov003"),
            (0x021506F0, "ov003"),
            # Field indicators, affected cards and the icon and digit sheets.
            (0x02150748, "ov003"),
            (0x02150994, "ov003"),
            (0x02150B04, "ov003"),
            (0x02150B08, "ov003"),
            (0x02150B48, "ov003"),
            (0x02150DE4, "ov003"),
            (0x02150DE8, "ov003"),
            (0x02150DF0, "ov003"),
            (0x02150DF4, "ov003"),
            (0x02150E34, "ov003"),
            (0x02150EE8, "ov003"),
            (0x02150EEC, "ov003"),
            (0x02150FBC, "ov003"),
            (0x0215107C, "ov003"),
            (0x02151128, "ov003"),
            (0x021511A0, "ov003"),
            (0x02151254, "ov003"),
            (0x02151350, "ov003"),
            (0x021514E4, "ov003"),
            # Viewer, hand size mode and the two players' card arrays.
            (0x021428A4, "main"),
            (0x021428A8, "main"),
            (0x021428AC, "ov003"),
            (0x02151698, "main"),
            (0x0215169C, "ov003"),
            (0x02151848, "ov003"),
            (0x0215184C, "ov003"),
            (0x02151918, "ov003"),
            (0x0215191C, "ov003"),
            *[(site, "ov003") for site in range(0x02151B94, 0x02151BA0, 4)],
            (0x02151BA0, "main"),
            (0x02151BA4, "ov003"),
            (0x02151BA8, "ov003"),
            (0x02151BB0, "ov003"),
            *[(site, "ov003") for site in range(0x02151E94, 0x02151EA0, 4)],
            (0x02151EA4, "main"),
            (0x02151EA8, "ov003"),
            (0x02151F90, "ov003"),
            # Marker hit test uses viewer flags and the X and Y fields of one table.
            *[(site, "ov003") for site in range(0x02171264, 0x02171270, 4)],
            (0x02152614, "ov003"),
            (0x02152618, "ov003"),
            *[(site, "ov003") for site in range(0x02152788, 0x0215279C, 4)],
            (0x0216EB8C, "ov003"),
            (0x0216F0A4, "ov003"),
            (0x0216F0AC, "ov003"),
            (0x0216F0B0, "ov003"),
            (0x0216F650, "ov003"),
            (0x0216F654, "ov003"),
            (0x0216F65C, "ov003"),
            (0x0216F660, "main"),
            (0x0216F668, "ov003"),
            (0x0216F670, "ov003"),
            (0x0216F9F0, "ov003"),
            (0x0216F9F4, "ov003"),
            (0x0216F9FC, "main"),
            (0x0216FB68, "ov003"),
            (0x0216FB6C, "main"),
            (0x0216FB70, "ov003"),
            (0x0216FC70, "ov003"),
            (0x021701FC, "ov003"),
            *[(site, "ov003") for site in range(0x02170204, 0x02170214, 4)],
            (0x02170218, "ov003"),
            (0x02170220, "ov003"),
            (0x0217022C, "main"),
            (0x02170234, "ov003"),
            (0x021706B0, "main"),
            (0x021706B4, "main"),
            (0x021706C0, "ov003"),
            (0x021706C4, "ov003"),
            (0x02170840, "ov003"),
            (0x02170844, "ov003"),
            (0x0217084C, "ov003"),
            (0x02170850, "main"),
            (0x02170854, "main"),
            (0x0217085C, "ov003"),
            (0x02191C70, "ov003"),
            (0x02191C74, "ov003"),
            (0x02194648, "ov003"),
            (0x0219C530, "ov003"),
            (0x0219CAD0, "ov003"),
            (0x0219CCA8, "ov003"),
            (0x021A23CC, "ov003"),
            (0x021BF864, "ov003"),
            (0x021BF868, "ov003"),
            (0x021BF874, "ov003"),
            (0x021BF878, "ov003"),
            (0x021C25CC, "ov003"),
            (0x021C25D4, "ov003"),
            (0x021C25D8, "ov003"),
            *[(site, "ov003") for site in range(0x021C261C, 0x021C2628, 4)],
            *[(site, "ov003") for site in range(0x021C2890, 0x021C28A0, 4)],
            (0x021C28B0, "ov003"),
            (0x0224BBC8, "ov003"),
            (0x0224BC08, "ov003"),
            (0x0224BC0C, "ov003"),
            (0x02256F34, "ov003"),
            *[(site, "ov003") for site in range(0x0225B27C, 0x0225B290, 4)],
            (0x0225B294, "ov003"),
            (0x02179308, "ov003"),
            (0x0217A5D0, "main"),
            (0x0217A5D4, "ov003"),
            (0x0216D570, "main"),
            *[(site, "ov003") for site in range(0x0216D574, 0x0216D57C, 4)],
            *[(site, "ov003") for site in range(0x0216D61C, 0x0216D624, 4)],
            *[(site, "ov003") for site in range(0x0216E3DC, 0x0216E3F0, 4)],
            (0x0216E3F4, "ov003"),
            *[(site, "main") for site in range(0x0216E3F8, 0x0216E400, 4)],
            *[(site, "ov003") for site in range(0x0216E400, 0x0216E41C, 4)],
            (0x02179BD8, "ov003"),
            (0x0217A144, "ov003"),
            (0x0217A21C, "ov003"),
            (0x0217A220, "ov003"),
            (0x0217A2D4, "ov003"),
            (0x0217A2D8, "ov003"),
            (0x0217A408, "ov003"),
            (0x0217A40C, "main"),
            (0x0217A410, "ov003"),
            (0x0217B4D8, "main"),
            (0x0217B4DC, "ov003"),
            (0x0217B4E0, "main"),
            *[(site, "ov003") for site in range(0x0217B4E4, 0x0217B4F8, 4)],
            (0x0217B4F8, "main"),
            *[(site, "ov003") for site in range(0x0217B4FC, 0x0217B508, 4)],
            (0x0217B508, "main"),
            *[(site, "ov003") for site in range(0x0217B50C, 0x0217B518, 4)],
            *[(site, "ov003") for site in range(0x021A7D10, 0x021A7D18, 4)],
            *[(site, "ov003") for site in range(0x021B2008, 0x021B2010, 4)],
            *[(site, "ov003") for site in range(0x021D0C7C, 0x021D0C90, 4)],
            (0x021D0C9C, "ov003"),
            (0x021D1018, "ov003"),
            (0x021D12A4, "ov003"),
            (0x021D12C8, "ov003"),
            (0x021D12D0, "ov003"),
            (0x0217A6EC, "main"),
            (0x0217A6F0, "ov003"),
            (0x0217A6F4, "ov003"),
            (0x0217A0E8, "ov003"),
            (0x0217A0EC, "main"),
            (0x0217A0F0, "ov003"),
            (0x0219E67C, "ov003"),
            (0x0219E680, "ov003"),
            (0x0214C058, "main"),
            (0x0214C0A4, "main"),
            (0x0214C0A8, "ov003"),
            (0x0219E95C, "ov003"),
            (0x0219E960, "ov003"),
            (0x021A1264, "ov003"),
            (0x021A145C, "ov003"),
            (0x0214C1B4, "main"),
            (0x0214C1B8, "ov003"),
            (0x0214C1BC, "main"),
            (0x0214C1C4, "ov003"),
            # Phase query, turn handlers, command dispatch and six phase wrappers.
            *[(site, "ov003") for site in range(0x0219D178, 0x0219D180, 4)],
            *[(site, "ov003") for site in range(0x0219D190, 0x0219D198, 4)],
            *[(site, "ov003") for site in range(0x0219D21C, 0x0219D228, 4)],
            (0x0219D22C, "ov003"),
            *[(site, "ov003") for site in range(0x0219D44C, 0x0219D464, 4)],
            (0x0219D46C, "ov003"),
            *[(site, "ov003") for site in range(0x0219DAFC, 0x0219DB04, 4)],
            # Turn loop and duel result, followed by the initial phase handler.
            (0x0226D2B0, "ov003"),
            (0x0226D2B4, "ov003"),
            (0x0226D2BC, "ov003"),
            # Stage 1 draw handler and its two literal pools.
            (0x0226D2C0, "ov003"),
            (0x02253D0C, "ov003"),
            (0x02253D14, "ov003"),
            (0x02253D24, "ov003"),
            (0x02253D3C, "ov003"),
            (0x02253D60, "ov003"),
            (0x02253D64, "ov003"),
            (0x02253EA8, "ov003"),
            (0x02253EB0, "ov003"),
            (0x02253EBC, "ov003"),
            (0x02253EC0, "ov003"),
            # Opposing field checks, effect dispatch and command 0x29.
            (0x021A2418, "ov003"),
            (0x021A3318, "ov003"),
            (0x021A331C, "ov003"),
            (0x021A36F4, "ov003"),
            (0x021A37B8, "ov003"),
            (0x021A37BC, "ov003"),
            (0x021A37C4, "ov003"),
            (0x021ABFFC, "ov003"),
            (0x021AC000, "ov003"),
            (0x021B9458, "ov003"),
            (0x021D2AA8, "ov003"),
            (0x021D329C, "ov003"),
            (0x021FE018, "ov003"),
            (0x02253984, "ov003"),
            (0x022539FC, "ov003"),
            (0x02253A00, "ov003"),
            (0x0228ABF8, "ov003"),
            (0x0228AC10, "ov003"),
            # Field effect dispatch, chain commands and linked records.
            (0x0219F038, "ov003"),
            (0x0219F21C, "ov003"),
            *[(site, "ov003") for site in range(0x0219F224, 0x0219F230, 4)],
            (0x021BE0A8, "ov003"),
            (0x021BE0B0, "ov003"),
            (0x021C01AC, "ov003"),
            (0x021C01B0, "ov003"),
            (0x021C01B8, "ov003"),
            (0x021C01BC, "ov003"),
            (0x021C01C8, "ov003"),
            (0x021C01CC, "ov003"),
            *[(site, "ov003") for site in range(0x021C1514, 0x021C1520, 4)],
            (0x021C1608, "ov003"),
            (0x021C160C, "ov003"),
            *[(site, "ov003") for site in range(0x021C166C, 0x021C1680, 4)],
            *[(site, "ov003") for site in range(0x021C1770, 0x021C1784, 4)],
            (0x021C1788, "ov003"),
            (0x021C178C, "ov003"),
            (0x021CF894, "ov003"),
            *[(site, "ov003") for site in range(0x021D4160, 0x021D4178, 4)],
            (0x021D417C, "ov003"),
            (0x021D4184, "ov003"),
            (0x021D4474, "ov003"),
            (0x021D4480, "ov003"),
            (0x021D4498, "ov003"),
            (0x021D449C, "ov003"),
            *[(site, "ov003") for site in range(0x021D47AC, 0x021D47BC, 4)],
            (0x021D47C0, "ov003"),
            (0x021D47C8, "ov003"),
            (0x021D49B8, "ov003"),
            *[(site, "ov003") for site in range(0x021D49C0, 0x021D49D4, 4)],
            *[(site, "ov003") for site in range(0x021D4CC4, 0x021D4CD4, 4)],
            (0x021D4CD8, "ov003"),
            (0x021D4CDC, "ov003"),
            (0x021D4CE4, "ov003"),
            (0x021D4CEC, "ov003"),
            (0x021D4CF8, "ov003"),
            (0x021D5048, "ov003"),
            (0x021D5050, "ov003"),
            (0x021D5054, "ov003"),
            (0x021D5064, "ov003"),
            (0x021D5070, "ov003"),
            (0x021D5370, "ov003"),
            (0x021D5378, "ov003"),
            (0x021D566C, "ov003"),
            (0x021D5670, "ov003"),
            (0x021D5678, "ov003"),
            (0x021D5684, "ov003"),
            (0x021D59A4, "ov003"),
            (0x021D59AC, "ov003"),
            (0x021D59B8, "ov003"),
            (0x021D59C4, "ov003"),
            (0x021D59D4, "ov003"),
            (0x021D59D8, "ov003"),
            (0x021D5D08, "ov003"),
            (0x021D5D0C, "ov003"),
            *[(site, "ov003") for site in range(0x021D5D14, 0x021D5D20, 4)],
            (0x021D6014, "ov003"),
            (0x021D601C, "ov003"),
            *[(site, "ov003") for site in range(0x021D62C8, 0x021D62D4, 4)],
            (0x021D6304, "ov003"),
            (0x021D6308, "ov003"),
            *[(site, "ov003") for site in range(0x021D6618, 0x021D6628, 4)],
            (0x021D6958, "ov003"),
            (0x021D6974, "ov003"),
            (0x021D6988, "ov003"),
            (0x021D699C, "ov003"),
            (0x021D6B0C, "ov003"),
            (0x021D6B10, "ov003"),
            (0x021D6B20, "ov003"),
            (0x021D6B40, "ov003"),
            *[(site, "ov003") for site in range(0x021D6C94, 0x021D6CA4, 4)],
            *[(site, "ov003") for site in range(0x021D6D88, 0x021D6D98, 4)],
            *[(site, "ov003") for site in range(0x0226D2C8, 0x0226D2D0, 4)],
            *[(site, "ov003") for site in range(0x0224B9BC, 0x0224B9C8, 4)],
            # Fengsheng Mirror, hand queries, field mask and cost predicates.
            (0x0219DAA0, "ov003"),
            (0x021B2334, "ov003"),
            (0x021D2D74, "ov003"),
            (0x022148F0, "ov003"),
            (0x022148F8, "ov003"),
            (0x022148FC, "main"),
            (0x02214900, "ov003"),
            (0x0224BA0C, "ov003"),
            (0x0224BA10, "ov003"),
            *[(site, "ov003") for site in range(0x02259800, 0x0225981C, 4)],
            *[(site, "ov003") for site in range(0x0225984C, 0x0225985C, 4)],
            (0x02259870, "ov003"),
            (0x02259874, "ov003"),
            (0x0225A2C4, "ov003"),
            (0x0225A2CC, "ov003"),
            (0x0225A2D0, "ov003"),
            (0x0225A3D4, "ov003"),
            (0x0225A3DC, "ov003"),
            *[(site, "ov003") for site in range(0x0225A3E4, 0x0225A3F0, 4)],
            (0x0225A53C, "ov003"),
            (0x0225A540, "ov003"),
            *[(site, "ov003") for site in range(0x0225A548, 0x0225A554, 4)],
            *[(site, "ov003") for site in range(0x0225A7D0, 0x0225A7E0, 4)],
            (0x0225A8A0, "ov003"),
            (0x0225A8A4, "ov003"),
            (0x0225BF2C, "ov003"),
            (0x0225C214, "ov003"),
            *[(site, "ov003") for site in range(0x0225C24C, 0x0225C25C, 4)],
            (0x0225D490, "ov003"),
            (0x0225D494, "ov003"),
            (0x02260EA4, "ov003"),
            (0x02260EAC, "ov003"),
            (0x02260F60, "ov003"),
            (0x02260F68, "ov003"),
            (0x02260FD0, "ov003"),
            (0x02260FD8, "ov003"),
            (0x02261028, "ov003"),
            (0x02261030, "ov003"),
            (0x02261260, "ov003"),
            (0x02261268, "ov003"),
            (0x02261318, "ov003"),
            (0x02261320, "ov003"),
            # Hand cost jobs, command packing, reveal and discard handlers.
            (0x021B108C, "ov003"),
            (0x021B1094, "ov003"),
            (0x021B208C, "ov003"),
            (0x021B2090, "ov003"),
            (0x021B9408, "ov003"),
            (0x021BC7D0, "ov003"),
            (0x021BC7D4, "ov003"),
            (0x021BC7DC, "ov003"),
            (0x021BC7E0, "ov003"),
            (0x021BC7FC, "ov003"),
            (0x021BC808, "ov003"),
            (0x021BC80C, "ov003"),
            (0x021BC90C, "ov003"),
            (0x021BC910, "ov003"),
            (0x021BE810, "ov003"),
            (0x021BE818, "ov003"),
            (0x021BE81C, "ov003"),
            (0x021BE820, "ov003"),
            (0x021BE828, "ov003"),
            (0x021BE82C, "ov003"),
            (0x021BE838, "ov003"),
            (0x021C1CD8, "ov003"),
            (0x021C1CDC, "ov003"),
            (0x021C1CE4, "ov003"),
            (0x021C1CEC, "ov003"),
            (0x021C6D48, "ov003"),
            (0x021C6E48, "ov003"),
            (0x022625B0, "ov003"),
            (0x022625D4, "ov003"),
            (0x02262874, "ov003"),
            (0x02262898, "ov003"),
            (0x0226289C, "ov003"),
            (0x022628A0, "ov003"),
            (0x022628A8, "ov003"),
            (0x022628AC, "ov003"),
            (0x022628B4, "ov003"),
            # Repeat prompts, summon dispatch and field stats.
            (0x0219A9AC, "ov003"),
            (0x0219A9B0, "ov003"),
            (0x0219AD88, "ov003"),
            (0x0219AD8C, "ov003"),
            (0x0219AF48, "ov003"),
            (0x0219AF4C, "ov003"),
            (0x0219EA20, "ov003"),
            (0x0219EA24, "ov003"),
            (0x021B47D0, "ov003"),
            (0x021B47D4, "ov003"),
            (0x021B47D8, "ov003"),
            (0x021B480C, "ov003"),
            (0x02261438, "ov003"),
            (0x0226143C, "ov003"),
            (0x02261468, "ov003"),
            (0x02265088, "ov003"),
            (0x0226508C, "ov003"),
            (0x02265090, "ov003"),
            (0x022651A0, "ov003"),
            (0x02268C30, "ov003"),
            (0x02268F70, "ov003"),
            (0x02268F74, "ov003"),
            (0x02268F7C, "ov003"),
            (0x022690CC, "ov003"),
            (0x022690D0, "ov003"),
            (0x022693BC, "ov003"),
            (0x022693C0, "ov003"),
            *[(site, "ov003") for site in range(0x022653D8, 0x022653EC, 4)],
            *[(site, "ov003") for site in range(0x02265418, 0x02265470, 4)],
            (0x02280768, "ov003"),
            (0x0224B340, "ov003"),
            (0x0224BA2C, "ov003"),
            (0x0224BA30, "ov003"),
            (0x0224BC3C, "ov003"),
            (0x02258FCC, "ov003"),
            (0x022590E4, "ov003"),
            (0x02265758, "ov003"),
            (0x02265764, "ov003"),
            (0x02267430, "ov003"),
            (0x02267D88, "ov003"),
            (0x02268F78, "ov003"),
            *[(site, "ov003") for site in range(0x02256C24, 0x02256C2C, 4)],
            (0x02256C30, "ov003"),
            *[(site, "ov003") for site in range(0x02256C3C, 0x02256C44, 4)],
            (0x02256C98, "ov003"),
            *[(site, "ov003") for site in range(0x02256F74, 0x02256F7C, 4)],
            (0x0225677C, "ov003"),
            *[(site, "ov003") for site in range(0x02256784, 0x02256790, 4)],
            *[(site, "ov003") for site in range(0x0225385C, 0x02253864, 4)],
            (0x0228E1B8, "ov003"),
            (0x0224E1EC, "ov003"),
            *[(site, "ov003") for site in range(0x021C3FA8, 0x021C3FB0, 4)],
            (0x021C3FB4, "ov003"),
            *[(site, "ov003") for site in range(0x021C11D0, 0x021C11E0, 4)],
            *[(site, "ov003") for site in range(0x021C11E8, 0x021C1230, 12)],
            # VBlank, duel state, buffers, Thumb return to main and tutorial cleanup.
            (0x02143154, "ov003"),
            (0x02143158, "ov003"),
            (0x0214317C, "ov003"),
            (0x0214318C, "ov003"),
            (0x021434D4, "main"),
            *[(site, "ov003") for site in range(0x021434D8, 0x021434F4, 4)],
            (0x02146234, "ov003"),
            (0x02146238, "ov003"),
            (0x02146298, "ov003"),
            (0x021464F0, "ov003"),
            (0x02146500, "ov003"),
            (0x02146518, "main"),
            (0x02195250, "ov003"),
            # Stage 2, the lesson callback, command queue, cursor and dialogue files.
            (0x02146200, "main"),
            (0x02146204, "ov003"),
            # Mode 9 duel start, background paths and final callbacks.
            (0x021457A0, "ov003"),
            (0x0214620C, "ov003"),
            (0x0215FBE0, "ov003"),
            (0x0215FEE8, "main"),
            (0x021603D4, "ov003"),
            (0x021603D8, "ov003"),
            (0x021603E0, "main"),
            (0x021607D0, "main"),
            (0x021607E4, "ov003"),
            (0x021607E8, "ov003"),
            (0x021607EC, "ov003"),
            # Timer owner, draw gate, tick counters, secondary OAM and player selection.
            (0x02146218, "ov003"),
            (0x021466E4, "ov003"),
            (0x02170EF4, "main"),
            (0x02170EF8, "ov003"),
            (0x02170EFC, "ov003"),
            (0x02170F14, "ov003"),
            (0x02170F18, "ov003"),
            *[(site, "ov003") for site in range(0x021BAE1C, 0x021BAE30, 4)],
            # BG0 controls, palette, duel mode and window state.
            (0x0214621C, "ov003"),
            (0x0217A05C, "main"),
            (0x0217A064, "main"),
            (0x0217A070, "main"),
            (0x02178B50, "main"),
            (0x0217C658, "ov003"),
            (0x0217C668, "ov003"),
            (0x0217C66C, "ov003"),
            (0x0217C674, "ov003"),
            (0x0217C678, "main"),
            (0x0217C680, "ov003"),
            (0x0217C684, "main"),
            (0x0217C6B0, "ov003"),
            (0x0217C6B4, "ov003"),
            # Rotation inputs, main OAM, matrix indices, mode, window and player.
            (0x0214F128, "main"),
            (0x0214F12C, "ov003"),
            (0x0214F130, "main"),
            (0x0214F134, "ov003"),
            (0x02151ECC, "main"),
            (0x0216E56C, "ov003"),
            (0x0216E570, "ov003"),
            # Window owner, active slot, close request and BG3 restoration.
            (0x02146210, "ov003"),
            (0x021468C0, "ov003"),
            (0x02153418, "ov003"),
            (0x02153AE0, "ov003"),
            (0x02153AE4, "ov003"),
            # Dialogue button names, path template, state and optional graphic.
            (0x02152FF8, "ov003"),
            (0x02152FFC, "ov003"),
            (0x02154D74, "main"),
            (0x02154D7C, "ov003"),
            (0x02154D8C, "ov003"),
            (0x02154DC8, "ov003"),
            # Cursor path, duel state, OAM manager, frame counter and card state OAM manager.
            (0x02153E68, "ov003"),
            (0x0215DA24, "ov003"),
            (0x0215DA30, "ov003"),
            (0x0215DA40, "main"),
            (0x0215EA04, "ov003"),
            # Text layout, profile, comparison string and font state.
            (0x0215795C, "main"),
            (0x02157960, "main"),
            (0x02157988, "ov003"),
            (0x02157990, "main"),
            # Continuation layout and its palette.
            (0x02157B30, "main"),
            (0x02157B34, "main"),
            # Border asset, hit testing, window position and input.
            (0x02156058, "ov003"),
            (0x02153098, "ov003"),
            (0x02153254, "ov003"),
            (0x02153258, "ov003"),
            (0x0215325C, "ov003"),
            # OK and right-arrow drawing, erasure and asset table entries.
            (0x02153590, "ov003"),
            (0x02153594, "ov003"),
            (0x02153598, "ov003"),
            (0x0215369C, "ov003"),
            (0x021536A0, "ov003"),
            (0x021536A4, "ov003"),
            (0x0226C460, "ov003"),
            (0x0226C500, "ov003"),
            (0x021585C8, "main"),
            (0x02158758, "main"),
            (0x0215875C, "ov003"),
            (0x02158760, "ov003"),
            (0x02158764, "ov003"),
            (0x02158768, "ov003"),
            (0x0215876C, "main"),
            (0x021588E8, "main"),
            (0x021588EC, "ov003"),
            (0x021588F0, "ov003"),
            (0x021588F4, "ov003"),
            (0x021588F8, "main"),
            (0x021588FC, "ov003"),
            (0x02159394, "ov003"),
            (0x02159E10, "main"),
            (0x02159E14, "ov003"),
            (0x02159E18, "ov003"),
            (0x02159E1C, "main"),
            (0x02159E20, "main"),
            (0x02159E24, "ov003"),
            (0x0215AE2C, "ov003"),
            (0x0215AE30, "ov003"),
            (0x0215AE34, "ov003"),
            (0x0215AE38, "main"),
            (0x0215AE3C, "ov003"),
            (0x0215AE44, "ov003"),
            (0x0214C1D0, "ov003"),
            (0x02195218, "ov003"),
            (0x021959D0, "ov003"),
            (0x02195BD4, "ov003"),
            *[(site, "ov003") for site in range(0x021962C8, 0x021962D4, 4)],
            (0x021962EC, "ov003"),
            (0x02196398, "ov003"),
            *[(site, "ov003") for site in range(0x02196420, 0x0219642C, 4)],
            (0x021964C8, "main"),
            *[(site, "ov003") for site in range(0x021964CC, 0x021964D8, 4)],
            (0x0219650C, "ov003"),
            (0x0219D508, "ov003"),
            (0x0219D50C, "ov003"),
            *[(site, "ov003") for site in range(0x021C4134, 0x021C414C, 4)],
            # Character offset path and participant slots in main.
            (0x0218A87C, "ov003"),
            (0x0218A8B0, "main"),
            # Battle effect path templates, CID lookup and field substitutions.
            (0x0218BD10, "ov003"),
            *[(site, "ov003") for site in range(0x0218BD18, 0x0218BD30, 4)],
            (0x0218BFC4, "ov003"),
            (0x0218C034, "ov003"),
            *[(site, "ov003") for site in range(0x0218C438, 0x0218C444, 4)],
            # Battle monster suffixes, path formats and game state.
            (0x0218C564, "ov003"),
            (0x0218C568, "ov003"),
            (0x0218C56C, "main"),
            *[(site, "ov003") for site in range(0x0218C570, 0x0218C580, 4)],
            # Graphics list, tutorial paths, field state and four command halfwords.
            (0x02145780, "ov003"),
            (0x02145784, "ov003"),
            (0x02145868, "main"),
            (0x02195074, "ov003"),
            (0x02195078, "ov003"),
            (0x0219507C, "ov003"),
            (0x02195088, "ov003"),
            (0x0219508C, "ov003"),
            (0x0219B4C8, "ov003"),
            (0x0219BBA0, "ov003"),
            *[(site, "ov003") for site in range(0x021C3C04, 0x021C3C1C, 4)],
            # Dispatcher state, stage table and four ARM targets in writable data.
            (0x02146564, "ov003"),
            (0x02146568, "ov003"),
            # Effect chain display gate, current mode, display state and reload path.
            *[(site, "ov003") for site in range(0x021466C4, 0x021466D4, 4)],
            *[(site, "ov003") for site in range(0x0228FAA8, 0x0228FAB8, 4)],
        ],
        "ov006": [
            # Duelist and named deck arrays, copy routines and per-slot state.
            *[(site, "ov006") for site in range(0x02156D4C, 0x02156DB0, 4)],
            (0x02156DBC, "ov006"),
            *[(site, "ov006") for site in range(0x02156E74, 0x02156E90, 4)],
            # Paired deck selections and the two profile decks.
            (0x02157F64, "main"),
            (0x0215ADD4, "main"),
            (0x02188618, "main"),
            (0x02159C7C, "ov006"),
            (0x02159C88, "ov006"),
            (0x02159C98, "ov006"),
            (0x02159CD0, "ov006"),
            (0x02159CE0, "ov006"),
            (0x02191794, "main"),
            (0x02191798, "ov031"),
            # Utility state and the Thumb callback installed for its first frame.
            (0x021B18F0, "ov006"),
            (0x021B18F4, "ov006"),
            (0x021B18F8, "ov006"),
            (0x021B1948, "ov006"),
            (0x021B1C74, "ov006"),
            # These local functions share addresses with overlay 2's dispatcher and table.
            (0x021CF230, "ov006"),
            (0x021CF240, "ov006"),
        ],
        "ov007": [
            (0x0215AF64, "ov007"),
            (0x0215AF68, "main"),
            (0x0215AF6C, "main"),
        ],
        "ov013": [
            (0x0214CCF8, "ov013"),
            (0x0214CD08, "ov013"),
            (0x0214CD0C, "ov013"),
            (0x0214CD10, "ov013"),
            (0x0214CD14, "ov013"),
            (0x0214CD18, "ov013"),
            (0x0214CD1C, "ov013"),
            (0x0214CDB8, "ov013"),
            (0x0214CDBC, "ov013"),
            (0x0214CDC0, "ov013"),
            (0x0214CEE0, "ov013"),
            (0x0214CEEC, "ov013"),
            (0x0214CEF0, "ov013"),
            (0x0214CF4C, "ov013"),
            (0x0214CF50, "ov013"),
            (0x0214CF54, "ov018"),
            (0x0214D064, "ov013"),
            (0x0214DF50, "ov013"),
            (0x0214DF54, "ov013"),
            (0x0214E190, "ov013"),
            (0x0214EA54, "ov013"),
            # Gender cleanup commits both appearance colors to the profile.
            *[(site, "ov013") for site in range(0x0214EB14, 0x0214EB20, 4)],
            (0x0214EB20, "main"),
            (0x0214EB24, "ov013"),
            (0x0214EB70, "ov013"),
            (0x0214EB74, "ov013"),
            # The VBlank callback in overlay 13 forwards to overlay 1.
            (0x02151680, "ov001"),
            (0x02151684, "ov001"),
            # The preview wrappers jump to two Thumb lookups in main.
            (0x021516DC, "ov013"),
            (0x021516E0, "ov001"),
            (0x02151738, "ov013"),
            (0x0215173C, "ov001"),
            (0x0215176C, "main"),
            (0x02151770, "ov013"),
            (0x02151790, "ov013"),
            (0x02151794, "main"),
            (0x02151884, "ov013"),
            (0x0215188C, "ov001"),
            (0x02151890, "ov013"),
            (0x021518AC, "ov001"),
            (0x021518C4, "ov001"),
            (0x021519B0, "ov001"),
            (0x02151BFC, "ov013"),
            (0x0215298C, "ov001"),
            (0x02152AC0, "ov013"),
            (0x02152AC4, "ov013"),
            # The region selector uses overlay 1's scroll state and update.
            (0x02152D80, "ov001"),
            (0x02152E40, "ov001"),
            (0x02152E54, "ov001"),
            (0x02152E58, "ov001"),
            *[(site, "ov001" if site == 0x02153690 else "ov013")
              for site in range(0x02153680, 0x021536A0, 4)],
            *[(site, "ov013") for site in range(0x02153778, 0x02153784, 4)],
            *[(site, "ov013") for site in range(0x021539A4, 0x021539B0, 4)],
            *[(site, "ov013") for site in range(0x02153F44, 0x02153F50, 4)],
        ],
        "ov016": [(0x02151B1C, "ov031")],
        "ov018": [
            (0x0214D83C, "main"),
            (0x0214D840, "ov018"),
            (0x0214D844, "main"),
            (0x0214D850, "main"),
            (0x0214D858, "main"),
            (0x0214D85C, "main"),
            (0x0214D860, "ov018"),
            (0x0214D870, "main"),
            (0x0214D874, "ov018"),
            (0x0214D898, "ov018"),
            (0x0214D8A4, "ov018"),
            (0x0214D8A8, "ov018"),
            (0x0214D8AC, "main"),
            (0x0214D8BC, "ov018"),
            # The four delayed submenu exits all enter overlay 6.
            *[(site, "ov006") for site in range(0x0214E08C, 0x0214E09C, 4)],
            (0x0214E0BC, "ov043"),
            (0x0214EAB4, "ov001"),
            *[(site, "ov018") for site in range(0x0214E1E4, 0x0214E1F4, 4)],
            (0x0214F038, "ov018"),
            (0x02151E38, "ov018"),
            (0x02151E3C, "ov018"),
            (0x02151E48, "main"),
            *[(site, "ov018") for site in range(0x02151E4C, 0x02151E84, 4)],
            (0x02151E90, "main"),
            (0x02151E98, "main"),
            (0x02151E9C, "ov018"),
            *[(site, "ov018") for site in range(0x0215686C, 0x02156878, 4)],
            (0x02156878, "main"),
            *[(site, "ov018") for site in range(0x0215C0B0, 0x0215C0BC, 4)],
            # Menu input, dialogs, cleanup and the two direct exits.
            (0x0214D8E4, "ov018"),
            (0x0214D908, "ov018"),
            (0x0214D94C, "ov018"),
            (0x0214E040, "ov018"),
            (0x0214E044, "ov018"),
            (0x0214E04C, "ov018"),
            (0x0214E050, "main"),
            (0x0214E054, "main"),
            (0x0214E058, "main"),
            (0x0214E070, "ov031"),
            (0x0214E100, "ov035"),
            (0x0214EFEC, "ov018"),
            (0x0214EFF0, "ov018"),
            (0x0214EFF8, "ov018"),
            (0x0214EFFC, "ov018"),
            (0x0214F000, "ov018"),
            (0x021515E8, "ov018"),
            (0x021547F0, "ov018"),
            (0x021547F4, "ov018"),
            (0x021547F8, "main"),
            (0x021547FC, "main"),
            (0x02154804, "ov031"),
            (0x02154808, "ov018"),
            (0x02154814, "ov018"),
            (0x02154818, "main"),
            (0x02154820, "ov018"),
            (0x02154824, "ov018"),
            (0x02154828, "ov018"),
            (0x02154D18, "ov018"),
            (0x02154D1C, "ov018"),
            (0x02154D20, "main"),
            (0x02154D28, "main"),
            (0x02154D34, "main"),
            (0x02154D3C, "ov018"),
            (0x02154EE4, "ov018"),
            (0x02154EE8, "main"),
            (0x02154EF0, "main"),
            (0x02154EF8, "ov018"),
            (0x02154EFC, "ov018"),
            (0x02154F00, "ov018"),
            # Submenu work area, graphics, text context and profile filters.
            (0x021552D8, "ov018"),
            (0x021552DC, "ov018"),
            (0x021552E0, "main"),
            (0x0215554C, "ov018"),
            (0x02155550, "ov018"),
            (0x02155554, "ov018"),
            (0x02155558, "main"),
            (0x021556D4, "main"),
            (0x021556E4, "ov018"),
            (0x021556E8, "main"),
            (0x02155E34, "ov018"),
            (0x02156D54, "ov018"),
            (0x02156D58, "ov018"),
            (0x02156D5C, "main"),
            (0x02156D60, "ov018"),
            (0x02156D64, "ov018"),
            (0x02156DD4, "ov018"),
            (0x021572B4, "main"),
            (0x021572C0, "ov018"),
            (0x021572C4, "main"),
            (0x021572C8, "main"),
            # Tutorial selector, yes/no prompt, saved lesson and direct main callback.
            (0x0214E0FC, "main"),
            (0x0215345C, "ov018"),
            (0x02153E38, "ov018"),
            *[(site, "main" if site in (0x02159390, 0x0215939C) else "ov018")
              for site in range(0x02159384, 0x021593B4, 4)],
            *[(site, "ov018") for site in range(0x02159494, 0x021594A4, 4)],
            (0x021594A4, "main"),
            (0x02159618, "main"),
            *[(site, "ov018") for site in range(0x0215961C, 0x0215962C, 4)],
            (0x02159D38, "ov018"),
            (0x02159D3C, "ov018"),
            (0x02159D40, "ov001"),
            (0x02159D44, "ov018"),
            (0x02159D48, "main"),
            (0x02159D4C, "ov018"),
            (0x02159D50, "ov018"),
            (0x02159E18, "ov018"),
            (0x02159E20, "ov018"),
            (0x02159EC8, "ov018"),
            (0x02159ECC, "main"),
            (0x02159F44, "main"),
            *[(site, "ov018") for site in range(0x0215C5D4, 0x0215C64C, 20)],
        ],
        "ov021": [
            # Both LP bar loaders read the profile, second duelist and NTBG path.
            (0x02159434, "main"),
            (0x02159438, "main"),
            (0x0215943C, "ov021"),
            (0x02159620, "main"),
            (0x02159624, "main"),
            (0x02159628, "ov021"),
        ],
        "ov028": [
            # Story heap, packed file reader and the shared model context.
            (0x0214C8DC, "main"),
            (0x0214C8E0, "ov028"),
            (0x0214C93C, "ov028"),
            (0x0214C960, "ov028"),
            (0x0214C964, "main"),
            (0x0214CA44, "ov028"),
            (0x0214CA48, "ov028"),
            (0x0214CA58, "ov028"),
            (0x0214FA48, "ov028"),
            (0x0214FA7C, "ov028"),
            *[(site, "ov028") for site in range(0x0214FE90, 0x0214FEB8, 4)],
            (0x0214FEBC, "ov028"),
            # Object, model and animation records, callbacks and allocator.
            (0x021503A0, "ov028"),
            (0x02150408, "ov028"),
            (0x021504A4, "ov028"),
            (0x02150570, "ov028"),
            (0x02150840, "ov028"),
            (0x021508B0, "ov028"),
            (0x0215095C, "ov028"),
            (0x02151628, "main"),
            (0x02151660, "main"),
            (0x021517E8, "ov028"),
            (0x021518CC, "ov028"),
            (0x02151938, "ov028"),
        ],
        "ov031": [
            # The display setup and teardown share the same two work buffers.
            (0x0215F394, "ov031"),
            (0x0215F3B4, "ov031"),
            # Menu destination: context and all fourteen jump-table actions.
            (0x0215F6FC, "main"),
            (0x0215F700, "ov028"),
            (0x0215F704, "ov031"),
            (0x0215F708, "main"),
            (0x0215F70C, "main"),
            (0x0215F710, "ov029"),
            (0x0215F714, "ov010"),
            (0x0215F718, "ov038"),
            (0x0215F71C, "ov030"),
            (0x0215F720, "ov023"),
            (0x0215F724, "ov032"),
            (0x0215F728, "ov025"),
            (0x0215F72C, "ov008"),
            (0x0215F730, "ov018"),
            (0x0215F734, "ov031"),
            (0x0215F738, "ov031"),
            (0x0215F73C, "ov031"),
            (0x0215F740, "ov008"),
            (0x0215F75C, "ov031"),
            # Story VM fetch, startup data, opcode dispatch, registrations and stop flag.
            (0x0215CD78, "ov031"),
            (0x0215F784, "ov031"),
            (0x0215F7A4, "ov031"),
            (0x0215F7D8, "ov031"),
            *[(site, "ov031") for site in range(0x02162AD0, 0x02162ADC, 4)],
            (0x02162B00, "ov031"),
            *[(site, "ov031") for site in range(0x02162B3C, 0x02162B48, 4)],
            (0x02162BC4, "ov031"),
            (0x02162BC8, "ov031"),
            (0x02162BF0, "ov031"),
            (0x02162C04, "ov031"),
            (0x02162C14, "ov031"),
            (0x02162C4C, "ov031"),
            (0x02162C68, "main"),
            (0x02162C6C, "ov031"),
            (0x02162C80, "main"),
            (0x02162C84, "ov031"),
            (0x02162DA8, "ov031"),
            # Map commands 0x82 through 0x85 and the Thumb variable setter.
            (0x02162DC4, "ov031"),
            (0x02162DDC, "ov031"),
            (0x02162DF0, "ov031"),
            (0x02162E0C, "ov031"),
            (0x02163A08, "ov031"),
            # Dialogue state and VM wait word for commands 0x882 and 0x883.
            *[(site, "ov031") for start in (0x02164800, 0x021648E0) for site in range(start, start + 12, 4)],
            (0x02164B64, "main"),
            (0x02164DFC, "ov031"),
            (0x02164E00, "ov031"),
            (0x02166644, "ov031"),
            # RPG path mode is in overlay 28. Prefixes and both wrappers move with 31.
            (0x02166A28, "ov028"),
            *[(site, "ov031") for site in range(0x02166A2C, 0x02166A44, 4)],
            (0x02166A5C, "ov031"),
            *[(site, "ov031") for site in range(0x02166A70, 0x02166A7C, 4)],
            *[(site, "ov031") for site in range(0x02166AB8, 0x02166AC4, 4)],
            # Title OAM managers, renderer callbacks and object dimensions.
            *[(site, "ov031") for site in range(0x02166B78, 0x02166B8C, 4)],
            (0x02166BAC, "ov031"),
            (0x02166BB0, "main"),
            (0x02166BC8, "ov031"),
            (0x02166BCC, "main"),
            (0x02166ECC, "main"),
            (0x02166ED0, "main"),
            *[(site, "ov031") for site in range(0x02166F50, 0x02166F64, 4)],
            *[(site, "ov031") for site in range(0x02166FA4, 0x02166FB0, 4)],
            # Sprite loader, minimap marker and the 0x550 portrait buffers.
            *[(site, "ov031") for site in range(0x0216727C, 0x02167294, 4)],
            (0x02167294, "main"),
            (0x02167298, "main"),
            (0x0216729C, "ov031"),
            (0x021672A0, "ov031"),
            # Command 0x380, multicell work table, six file types, draw and update.
            (0x021672C4, "ov031"),
            (0x021672D4, "ov031"),
            (0x02167300, "ov031"),
            (0x0216737C, "ov031"),
            (0x02167380, "ov031"),
            *[(site, "ov031") for site in range(0x02167618, 0x02167638, 4)],
            (0x02167638, "main"),
            (0x0216763C, "main"),
            (0x02167640, "ov031"),
            # Title multicells have separate tile and extended palette proxies.
            *[(site, "ov031") for site in range(0x02167930, 0x0216794C, 4)],
            (0x0216794C, "main"),
            (0x02167950, "main"),
            *[(site, "ov031") for site in range(0x02167954, 0x02167960, 4)],
            (0x02167CA0, "ov031"),
            (0x02167CA4, "ov031"),
            (0x02167CC4, "main"),
            (0x02167D04, "ov031"),
            (0x02167D08, "ov031"),
            *[(site, "ov031") for site in range(0x0216C188, 0x0216C19C, 4)],
            (0x0216C248, "ov031"),
            *[(site, "ov031") for site in range(0x0216C2EC, 0x0216C308, 4)],
            # Command 0x400, background file wrappers, context and extension table.
            (0x02167E38, "ov031"),
            (0x02167E44, "ov031"),
            (0x02167FEC, "ov031"),
            *[(site, "ov031") for site in range(0x021680D4, 0x021680E0, 4)],
            (0x02168180, "ov028"),
            *[(site, "ov031") for site in range(0x02168184, 0x02168190, 4)],
            # Map initialization and the callback shared with overlay 28.
            (0x021681FC, "main"),
            (0x02168200, "main"),
            (0x02168410, "ov031"),
            (0x02168414, "ov031"),
            # Title BG3 scene, folder and member stem.
            *[(site, "ov031") for site in range(0x021684EC, 0x021684F8, 4)],
            (0x02173528, "ov031"),
            (0x0217352C, "main"),
            (0x02173530, "main"),
            (0x02169EC0, "ov031"),
            (0x0216A0A8, "ov031"),
            (0x0216A0AC, "ov031"),
            *[(site, "ov031") for site in range(0x0216A0B4, 0x0216A0D4, 4)],
            (0x0216A0D4, "main"),
            (0x0216A0D8, "main"),
            (0x0216A0F0, "ov031"),
            # Story dispatcher, script cleanup and message extension.
            (0x0216AD80, "ov031"),
            (0x0216AEA4, "ov031"),
            (0x0216AEE0, "ov031"),
            (0x0216AFB0, "ov031"),
            (0x0216B410, "ov031"),
            (0x0216B414, "ov031"),
            # Story field setup, selector callbacks and both lookup tables.
            (0x021688B0, "ov031"),
            (0x021688F4, "ov031"),
            (0x02168938, "ov031"),
            (0x02168F30, "ov031"),
            (0x021690CC, "ov031"),
            (0x021690E0, "ov031"),
            (0x0216AC04, "ov031"),
            *[(site, "ov031") for site in range(0x0216BD2C, 0x0216BD48, 4)],
            (0x0216BD5C, "ov031"),
            (0x0216C368, "ov031"),
            (0x0216C3AC, "ov031"),
            (0x0216CB64, "ov031"),
            (0x0216D3F8, "ov031"),
            (0x0216D42C, "ov031"),
            (0x0216D458, "ov031"),
            (0x0216D4DC, "ov031"),
            (0x02170560, "ov031"),
            (0x02170564, "ov031"),
            *[(site, "ov031") for site in range(0x021714E4, 0x02171500, 4)],
            (0x02171508, "ov031"),
            (0x02171578, "ov031"),
            *[(site, "ov031") for site in range(0x021719EC, 0x02171A0C, 4)],
            (0x02171AC8, "ov031"),
            (0x02171ACC, "ov031"),
            (0x02172B7C, "ov031"),
            (0x02172E8C, "ov031"),
            (0x02172EEC, "ov031"),
            # Auxiliary map layer preparation and release.
            (0x02172FB8, "ov031"),
            (0x02172FC0, "ov031"),
            (0x02172FC4, "ov031"),
            (0x02173020, "ov031"),
            (0x02173040, "ov031"),
            (0x02173044, "ov031"),
            (0x02173234, "ov031"),
            *[(site, "ov031") for start in (0x02173408, 0x02173420, 0x02173450, 0x02173468, 0x02173480)
              for site in (start, start + 4)],
            (0x02174290, "main"),
            (0x021742AC, "ov031"),
            # Reward slot loading, release, sequence, movement and sub OAM.
            (0x0216430C, "ov031"),
            (0x02167AF4, "ov031"),
            *[(site, "ov031") for site in range(0x02167C34, 0x02167C4C, 4)],
            (0x02173660, "ov031"),
            *[(site, "ov031") for site in range(0x0217378C, 0x021737C4, 4)],
            *[(site, "ov031") for site in range(0x0217382C, 0x0217383C, 4)],
            *[(site, "ov031") for site in range(0x021738CC, 0x021738E0, 4)],
            *[(site, "ov031") for site in range(0x02173970, 0x02173980, 4)],
            (0x0217402C, "ov031"),
            (0x02174030, "ov031"),
            *[(site, "ov031") for site in (0x02174264, 0x02174268, 0x0217426C, 0x02174274, 0x02174278, 0x0217427C)],
            *[(site, "ov031") for site in range(0x02168F14, 0x02168F24, 4)],
            (0x0216D988, "ov028"),
            # Command 0x31C uses actor state, profile overrides and the RPG3D prefix.
            (0x021704C8, "ov031"),
            (0x021704CC, "main"),
            *[(site, "ov031") for site in range(0x021704D0, 0x021704E4, 4)],
            # Caption state, glyph buffer, buttons, control strings and Korean output.
            (0x0216C1A4, "ov031"),
            (0x02174514, "ov031"),
            (0x02174518, "main"),
            (0x021749F4, "ov028"),
            (0x02174B3C, "ov028"),
            (0x02174B40, "ov031"),
            (0x021751DC, "ov031"),
            (0x021751E0, "main"),
            *[(site, "ov031") for site in range(0x021751E4, 0x021751F8, 4)],
            (0x02175320, "main"),
            (0x02175324, "main"),
            (0x02175334, "ov031"),
            *[(site, "ov031") for site in range(0x02175AAC, 0x02175AB8, 4)],
            (0x02175C4C, "main"),
            *[(site, "ov031") for site in range(0x02175C50, 0x02175C60, 4)],
            # Name rendering, dialogue clears, localized paths and string buffers.
            (0x02174594, "main"),
            *[(site, "main") for start in (0x02174728, 0x02174BA4, 0x02174C10, 0x02174C84)
              for site in (start, start + 4)],
            *[(site, "ov031") for site in range(0x02175E08, 0x02175E24, 4)],
            (0x02175E24, "main"),
            *[(site, "ov031") for site in (0x0217621C, 0x02176220, 0x02176224, 0x02176230)],
            (0x02176234, "main"),
            # Warning VBlank pulse and EX cursor palette.
            (0x02178F80, "ov031"),
            (0x02178F84, "main"),
            (0x02178FEC, "ov031"),
            (0x02179034, "ov031"),
            (0x02179190, "ov031"),
            (0x02179194, "main"),
            # Copyright selection and the two cleanup paths.
            (0x0217922C, "main"),
            *[(site, "ov031") for site in range(0x02179230, 0x02179250, 4)],
            (0x02179284, "ov031"),
            (0x02179424, "ov031"),
            # Menu label positioning, draw, profile language and seven suffixes.
            (0x02179760, "ov031"),
            (0x02179764, "ov031"),
            *[(site, "ov031") for site in range(0x02179840, 0x02179854, 4)],
            # Wireless icon coordinates by profile language.
            (0x02179900, "main"),
            (0x02179904, "ov031"),
            (0x02179908, "ov031"),
            # New Game EX button and cursor images.
            (0x02179970, "ov031"),
            (0x021799DC, "ov031"),
            # New Game warning frame, font, VBlank callback and profile input.
            (0x02179D98, "ov031"),
            (0x02179DA4, "main"),
            (0x02179DA8, "ov031"),
            (0x02179DB0, "ov031"),
            (0x0217A4C0, "main"),
            *[(site, "ov031") for site in range(0x0217A4C4, 0x0217A4E0, 4)],
            (0x0217A968, "main"),
            *[(site, "ov031") for site in range(0x0217A96C, 0x0217AA28, 4)],
            (0x0217ACB8, "ov031"),
            (0x0217B5E8, "ov031"),
            (0x0217B5EC, "ov031"),
            (0x0217B638, "ov031"),
            (0x0217B63C, "ov031"),
            # Selection wing and wireless icon draws.
            (0x0217B838, "ov031"),
            (0x0217B83C, "ov031"),
            *[(site, "ov031") for site in range(0x0217B8C8, 0x0217B8D4, 4)],
            (0x0217BCD8, "main"),
            (0x0217BFA0, "ov031"),
            (0x0217BFA4, "main"),
            (0x0217BFB0, "ov031"),
            (0x0217BFB4, "main"),
            (0x0217CA00, "main"),
            (0x0217CA04, "main"),
            (0x0217CA0C, "main"),
            (0x0217CB4C, "ov031"),
            (0x0217CB50, "main"),
            (0x0217CB58, "main"),
            # Title cleanup, New Game EX story path and dispatcher state.
            (0x0217CFA4, "ov031"),
            (0x0217CFA8, "ov031"),
            (0x0217D080, "main"),
            (0x0217D084, "ov031"),
            (0x0217D198, "main"),
            (0x0217D19C, "ov028"),
            (0x0217D1A0, "ov031"),
            (0x0217D1A4, "ov031"),
            (0x0217D1A8, "main"),
            (0x0217D1AC, "ov013"),
            (0x0217D1B0, "ov018"),
            (0x0217D1B4, "ov006"),
            (0x0217E530, "ov031"),
            (0x0217F8F4, "ov031"),
        ],
        "ov035": [
            (0x02165178, "main"),
            (0x0216517C, "ov028"),
            (0x02165180, "ov035"),
            (0x02165184, "main"),
            (0x02165188, "ov018"),
        ],
    }
    for address, owner in sites.get(module, []):
        target = word(original, address - start)
        offset = address - start + layout.offset(module, address)
        check(f"{module} callback/data {address:#010x}", word(shifted, offset),
              target + layout.displacement(owner, target))

    terminators = {
        "ov001": (0x0214BA94,),
        "ov002": (0x02152374,),
        "ov003": (0x0228FAB8,),
        "ov013": (0x021536A0, 0x02153784, 0x021539B0, 0x02153F50),
        "ov018": (0x0215C0BC,),
    }
    for end in terminators.get(module, ()):
        check(f"{module} stage terminator", word(shifted, end - start + layout.offset(module, end)), 0)

    # These .rodata ranges contain word-aligned Thumb entry points with bit 0 set.
    tables = {"ov003": (0x0226C210, 0x0228F884), "ov005": (AI_TEXT_END, 0x0239A114)}
    if module in tables:
        for address in range(*tables[module], 4):
            target = word(original, address - start)
            if target % 4 != 1:
                continue
            if 0x02141700 <= target < 0x0226C210:
                owner = "ov003"
            elif 0x022C5900 <= target < AI_TEXT_END:
                owner = "ov005"
            else:
                continue
            offset = address - start + layout.offset(module, address)
            check(f"{module} table {address:#010x}", word(shifted, offset),
                  target + layout.displacement(owner, target))


# Literal sites verified from the consumers, independent of dsd's owner field.
# These overlays share a load address but grow by different amounts in the
# combined test link. Each tuple gives the original target and its literal sites.
SHARED_SITES = {
    "main": (
        (0x022DD760, (0x0200F698,)),
        (0x022DD79C, (0x0200F738,)),
        (0x022DD7D8, (0x0200F7F0,)),
        (0x022DD814, (0x0200F80C,)),
        (0x022DE620, (0x0200F6A4, 0x0200F6D0, 0x0200F744, 0x0200F7FC)),
        (0x022DE624, (0x0200F6A8, 0x0200F6D4, 0x0200F748, 0x0200F800)),
    ),
    "ov003": (
        (0x022DD760, (0x0218D31C,)),
        (0x022DD79C, (0x02183A00,)),
        (0x022DD7D8, (0x0214EF28,)),
        (0x022DD814, (0x0216A274,)),
        (0x022DE620, (0x0214EF20, 0x0216A26C, 0x021839F8, 0x0218D310)),
        (0x022DE624, (0x0214EF1C, 0x0216A268, 0x021839F4, 0x0218D30C)),
    ),
    "ov031": (
        (0x022DD760, (0x02169C2C,)),
        (0x022DD79C, (0x02169E58,)),
        (0x022DD7D8, (0x0216AB10,)),
        (0x022DD814, (0x021743FC,)),
        (0x022DE620, (0x02169C20, 0x02169E50, 0x0216AB08, 0x021743F4)),
        (0x022DE624, (0x02169C1C, 0x02169E4C, 0x0216AB04, 0x021743F0)),
    ),
    "ov047": (
        (0x022DCFBC, (0x022DE5D8,)),
        (0x022DCC9C, (0x022DE5E8,)),
        (0x022DD034, (0x022DE5F0,)),
    ),
    "itcm": ((0x022DC640, (0x01FFD700,)),),
}


def check_shared_sites(module: str, start: int, original: bytes, shifted: bytes, layout: Layout) -> None:
    """Check all 40 loads even if a relocation is missing or names the wrong overlay."""
    owner = "ov049" if module == "itcm" else "ov047"
    addend = 0x2100 if module == "ov047" else 0
    for target, sites in SHARED_SITES.get(module, ()):
        expected = target + layout.displacement(owner, target)
        for address in sites:
            label = f"{module} literal {address:#010x} for {owner}"
            offset = address - start
            check(label + " before shift", word(original, offset), target + addend)
            offset += layout.offset(module, address)
            check(label, word(shifted, offset), expected + addend)
    if module == "ov049":
        offset = layout.offset(module, start)
        if len(original) < 256 or shifted[offset : offset + 256] != original[:256]:
            sys.exit("ov049: command size table changed or misplaced")


GX_DMA_SITES = {
    "main": (
        0x02015F98, 0x0203FA60, 0x020434F0, 0x020438EC, 0x0204AA70, 0x02082D7C,
        0x0208328C, 0x020832C8, 0x02083308, 0x02083348, 0x0208338C, 0x020833C8, 0x02083408,
        *range(0x02083444, 0x02083885, 0x44),
        0x02083930, 0x02083958, 0x020839D4, 0x020839FC, 0x02083A50, 0x02083A78,
        0x02083ACC, 0x02083AF4, 0x02083BF8, 0x02083C24, 0x02083C90, 0x02083CB8,
    ),
    "ov001": (0x02142178,),
    "ov006": (0x02166D28, 0x02170DB8),
    "ov031": (0x02174BAC, 0x02174C18, 0x02174C8C, 0x021774B0),
    "ov035": (0x0216703C, 0x021670B0),
}


def check_gx_dma(module, start, original, shifted, layout):
    """Startup, GX and four overlays must still select the same DMA channel."""
    target = 0x020AEA38
    for site in GX_DMA_SITES.get(module, ()):
        offset = site - start
        moved = offset + layout.offset(module, site)
        check(f"{module} original GX DMA pointer {site:#010x}", word(original, offset), target)
        check(f"{module} GX DMA pointer {site:#010x}", word(shifted, moved),
              target + layout.displacement("main", target))


def check_caption_pointers(start: int, original: bytes, shifted: bytes, layout: Layout) -> None:
    """Track font state, sheet tables, the blitter, text callbacks and formatter across main growth."""
    for site in (
        0x020030EC, 0x02003188, 0x0200318C, 0x02003190, 0x020031A4, 0x020031A8,
        0x02003258, 0x0200325C, 0x02003260, 0x020032A0, 0x020032A4, 0x02003334,
        0x02003338, 0x0200333C, 0x02003340, 0x02003360, 0x02003364, 0x0200340C,
        0x02003410, 0x02003428, 0x02003434, 0x02003480, 0x0200382C, 0x02003838,
        0x02003B34, 0x02003B3C, 0x02003E04, 0x02003E14, 0x020042A8, 0x020042AC,
        0x020042B0, 0x020042B4, 0x02004604, 0x02004968, 0x02004C54, 0x02004C58,
        0x02004C5C, 0x02004C60, 0x02004FB0, 0x02005314, 0x02005600, 0x02005604,
        0x02005608, 0x0200560C, 0x0200595C, 0x02005CC0, 0x02005E9C, 0x02005F38,
        0x02005F84, 0x02005FB4, 0x02005FEC, 0x02006088, 0x02006270, 0x02006548,
        0x0200654C, 0x02006550, 0x02006554, 0x02006B78, 0x02006E3C, 0x02006E5C,
        0x02006E7C, 0x02006ED4, 0x02006ED8, 0x02006FA4, 0x02006FA8, 0x02006FE4,
        0x02006FE8, 0x020070B4, 0x020070B8, 0x020070D4, 0x02007270, 0x02007274,
        0x020072A4, 0x020072A8, 0x02007320, 0x02007324, 0x020073D8, 0x020073DC,
        0x020073E0, 0x02007410, 0x02007414, 0x02007420, 0x02007468, 0x020074AC,
        0x020074B0, 0x020074FC, 0x02007500, 0x02007568, 0x020075A4, 0x02007614,
        0x02007950,
    ):
        target = word(original, site - start)
        moved = site - start + layout.offset("main", site)
        check(f"main caption pointer {site:#010x}", word(shifted, moved),
              target + layout.displacement("main", target))


def check_main_oam(start: int, original: bytes, shifted: bytes, layout: Layout) -> None:
    """The upload table, its two callbacks and the object buffers move independently."""
    for site in (
        0x0203EFEC, 0x0203EFFC, 0x0203F0AC, 0x0203F0B0, 0x0203F0B4,
        0x0203F0BC, 0x0203F0C0, 0x0203F0C4, 0x0203F0C8, 0x0203F0CC, 0x0203F0D0,
        0x0203F234, 0x0203F23C, 0x0203F460, 0x0203F7F0, 0x0203F7F4,
        0x0203FA5C, 0x020ABE68, 0x020ABE6C,
    ):
        target = word(original, site - start)
        offset = site - start + layout.offset("main", site)
        check(f"main OAM pointer {site:#010x}", word(shifted, offset),
              target + layout.displacement("main", target))


def check_main_indices(start: int, original: bytes, shifted: bytes, layout: Layout) -> None:
    """Packed indices can look like BSS pointers, including into the sound buffer."""
    for address, size in ((0x020AAD50, 512), (0x020AE77C, 64)):
        offset = address - start
        moved = offset + layout.offset("main", address)
        for i in range(0, size, 4):
            check(f"main index table word {address + i:#010x}",
                  word(shifted, moved + i), word(original, offset + i))


def check_hand_calls(start: int, original: bytes, calls: dict[int, int]) -> None:
    """Find Thumb BLs that still work by accident when the entire text moves together."""
    targets = {
        0x021B2538, 0x021B2558, 0x021B25D4, 0x021D25E4, 0x021D2738,
        0x0219DA5C, 0x021B104C, 0x021B2010, 0x021B93CC, 0x021BAE30, 0x021BC4B8,
        0x021BE63C, 0x021C1C38, 0x021C6988, 0x021C69D0, 0x021C6B00, 0x021C6D58, 0x021C6D90,
        0x021C6DB4, 0x021C6DD8, 0x021C6E4C, 0x021C6E5C, 0x021C6E74,
        0x021C6E98, 0x021CDE04, 0x021E8C40, 0x021F0134, 0x021F0168, 0x021F069C, 0x021F5D84,
        0x02206304, 0x022065B8, 0x0224B9F0, 0x0224BA14, 0x0225985C, 0x02259878,
        0x022598A0, 0x02259994, 0x022599F8, 0x02259A0C, 0x02259A24, 0x02259A38, 0x0225BF24, 0x022651B8,
    }
    # Include outgoing calls in recovered functions, even to other targets.
    bodies = (
        (0x021BAE30, 0x021BAEC4), (0x021F069C, 0x021F06B8),
        (0x021C6DD8, 0x021C6E4C), (0x022625A4, 0x022628B8),
        (0x021CDE04, 0x021CDE44), (0x021E8C40, 0x021E8CB8),
        (0x021F0134, 0x021F0160), (0x021F0168, 0x021F01B8), (0x021F5D84, 0x021F5E30),
        (0x02206304, 0x02206574), (0x022065B8, 0x022065F4),
        (0x0220CA44, 0x0220CB8C), (0x02214860, 0x02214904),
        (0x0225A238, 0x0225A2E4),
        (0x0225A3F0, 0x0225A570), (0x0225C1F0, 0x0225C25C),
        (0x02260E48, 0x02260EB0), (0x02260F08, 0x02261034),
        (0x022611F4, 0x0226126C), (0x022612B4, 0x02261324),
    )
    end = min(len(original), 0x0226C210 - start)
    for offset in range(0, end - 3, 2):
        if original[offset + 1] & 0xF8 != 0xF0 or original[offset + 3] & 0xF8 != 0xF8:
            continue
        site = start + offset
        target = destination("thumb_call", site, word(original, offset))
        if target in targets or any(lo <= site < hi for lo, hi in bodies):
            check(f"ov003 hand BL {site:#010x}", calls.get(site, 0), target)


# Original overlay 3 ranges for the duel frame, clock, field, effect and controls.
# The decoded calls and RAM literals in these ranges have been checked against BYYP.
DUEL_FRAME_RANGES = (
    (0x02142444, 0x02142524), (0x02142540, 0x02142574),
    (0x02143268, 0x021434FC), (0x021456F4, 0x02145724),
    (0x02145FC0, 0x02146240), (0x0214B1E8, 0x0214B27C),
    (0x0214B6A4, 0x0214B6B0),
    # Overlay session setup, player checks and calls to the link transport.
    (0x0214C944, 0x0214CBB4), (0x0214CBBC, 0x0214CBC8),
    (0x0214CBD0, 0x0214CBE8), (0x0214CBF0, 0x0214CC08),
    (0x0214CC10, 0x0214CC40),
    (0x0214F0C4, 0x0214F138), (0x0214F478, 0x0214FB9C),
    (0x02153A6C, 0x02153AE0), (0x021546CC, 0x0215471C),
    (0x02155278, 0x021552AC), (0x02159F1C, 0x0215A1FC),
    (0x0215B540, 0x0215B5B0),
    (0x021688DC, 0x021695A0), (0x0216E41C, 0x0216E574),
    (0x0216FB74, 0x0216FC74), (0x0217023C, 0x02170F24),
    (0x02179780, 0x02179BB0), (0x02179D18, 0x02179E8C),
    (0x0217A6F8, 0x0217B51C), (0x0217B758, 0x0217C820),
)


def check_duel_frame_relocations(start, image, records, ranges=DUEL_FRAME_RANGES):
    """Require each immediate BL/BLX and each PC-relative RAM pointer, even for zero displacement."""
    for lo, hi in ranges:
        for pc in range(lo, hi, 4):
            opcode = word(image, pc - start)
            site = pc
            if opcode & 0xFE000000 == 0xFA000000:
                kind = "arm_call_thumb"
            elif opcode & 0x0F000000 == 0x0B000000:
                kind = "arm_call"
            elif opcode & 0x0F7F0000 == 0x051F0000:
                # Check the literal pool entry addressed by the LDR.
                offset = opcode & 0xFFF
                site = pc + 8 + (offset if opcode & 0x800000 else -offset)
                if not start <= site <= start + len(image) - 4:
                    sys.exit(f"ov003 duel frame {pc:#010x}: literal outside overlay")
                pointer = word(image, site - start)
                if not 0x02000000 <= pointer < 0x02400000:
                    continue
                kind = "load"
            else:
                continue
            target = destination(kind, pc, word(image, site - start))
            owner = "overlay(3)"
            if target < start:
                owner = "itcm" if target < 0x02000000 else "main"
            actual = records.get(site)
            if actual != (kind, target, owner):
                sys.exit(f"ov003 duel frame {site:#010x}: expected {kind} to {target:#010x} in {owner}, got {actual}")


# Thumb duel setup, expiry and opening functions, stopping before each literal pool.
DUEL_CLOCK_CODE = (
    # Archfiend's Oath and the two Deck reveal commands, up to their literal pools.
    (0x021C7628, 0x021C764E), (0x021D2624, 0x021D2656), (0x0221939C, 0x02219430),
    # Drop Off and Fiend Comedian. Skip Fiend Comedian's five signed switch offsets.
    (0x021C7098, 0x021C7100), (0x021D2094, 0x021D212A),
    (0x021D2138, 0x021D2146), (0x021D2148, 0x021D2168),
    (0x021F591C, 0x021F5966), (0x021F596C, 0x021F59C8),
    (0x02214DC0, 0x02214DE6), (0x02214DE8, 0x02214E02),
    (0x02214E0C, 0x02214EC6), (0x02259B88, 0x02259BC8),
    # Spell/trap destruction, spell/trap return and Major Riot. Each mask follows its callback.
    (0x021DB3BC, 0x021DB3C6), (0x021DB3CC, 0x021DB3D6), (0x021DB3DC, 0x021DB3E6),
    # Field transfer request and four single-slot wrappers. Exclude their literal pools.
    (0x021CDD4C, 0x021CDD92), (0x021CF374, 0x021CF39C),
    (0x021CF3A0, 0x021CF3DE), (0x021CF3E8, 0x021CF408),
    # Revalidate and queue one or more destruction targets, then the two table callbacks.
    (0x02204674, 0x022046B4), (0x022046B8, 0x0220471A),
    (0x02204898, 0x022048A2), (0x022048A4, 0x022048AE),
    # Last Turn callbacks, effect lookup, field scans and selected card.
    # Skip the inline switch tables and the lookup's two internal literal pools.
    (0x021CF75C, 0x021CF768), (0x021D2FC4, 0x021D3148),
    (0x021D32A0, 0x021D340A), (0x021DE730, 0x021DE73A),
    (0x021F59D4, 0x021F5A0A), (0x02214EE4, 0x02214F04),
    (0x02214F10, 0x02214FEC), (0x0224A118, 0x0224A134),
    (0x0224A13C, 0x0224A396), (0x0224A3E0, 0x0224A6A8),
    (0x0224A6BC, 0x0224A86E), (0x0224AD94, 0x0224AE48),
    (0x0224AEB8, 0x0224AF08), (0x0224B094, 0x0224B16A),
    (0x0224BA34, 0x0224BA4E),
    (0x02256CA0, 0x02256CE6), (0x02256CF4, 0x02256D3A),
    (0x02256D4C, 0x02256D68), (0x02256D7C, 0x02256F0E),
    (0x0226925C, 0x0226930C),
    # Dialogue poll, list constructor, selection limits and ranked entries.
    (0x0219AF00, 0x0219AF48), (0x0219C430, 0x0219C49C),
    (0x0219C4B0, 0x0219C500), (0x0219C504, 0x0219C50C),
    (0x0219C510, 0x0219C520), (0x0219C88C, 0x0219C8B0),
    (0x0219C8B8, 0x0219C8C4), (0x0219C908, 0x0219C934),
    (0x0219B020, 0x0219B17C), (0x0219B1AC, 0x0219B1BA),
    (0x0219B1BC, 0x0219B210), (0x0219B21C, 0x0219B258),
    (0x0219B264, 0x0219B2AC), (0x0219B2C4, 0x0219B2D6),
    (0x0219B2D8, 0x0219B330), (0x0219B33C, 0x0219B34A),
    (0x0219C964, 0x0219C97C), (0x0219C98C, 0x0219C99A),
    # Notification wrapper after its byte jump table.
    (0x0219CA14, 0x0219CA20),
    (0x0219CEE0, 0x0219CF28), (0x0219D230, 0x0219D304),
    (0x0219D320, 0x0219D44C), (0x0219D470, 0x0219D508),
    # Action recording and playback. Skip two byte tables and three halfword tables.
    (0x0219E59C, 0x0219E5D8), (0x0219E5EA, 0x0219E65E),
    (0x0219E662, 0x0219E67C), (0x0219E684, 0x0219E6E2),
    (0x0219E6F4, 0x0219E704), (0x0219E714, 0x0219E858),
    (0x0219E868, 0x0219E95C), (0x0219E964, 0x0219EA20),
    # Turn stage zero, adjacent card check and the stage's tail-call wrapper.
    (0x022567A8, 0x022568AC), (0x022568C0, 0x0225693A),
    (0x0226B93C, 0x0226B944),
    # Main phase controller. Skip eleven switch offsets and the literal island.
    (0x0225694C, 0x0225699A), (0x022569B0, 0x02256C24), (0x02256C48, 0x02256C98),
    (0x0224BBCC, 0x0224BC06), (0x02256F24, 0x02256F34), (0x02256F38, 0x02256F74),
    # Linked command and acknowledgement. Skip the message type tables and unrelated handlers.
    (0x0219EA68, 0x0219EACA), (0x0219EAEA, 0x0219EB04),
    (0x0219EB08, 0x0219EB5E), (0x0219EB9E, 0x0219EBBA),
    (0x0219EF50, 0x0219EF66), (0x0219EFCC, 0x0219EFF8),
    (0x0219F004, 0x0219F01C), (0x021A7B7C, 0x021A7BB8),
    (0x021A804C, 0x021A8284), (0x021C0E08, 0x021C1004),
    (0x021C18B4, 0x021C1920), (0x021C3C1C, 0x021C3C34),
    # Dispatch entries for commands 5 and 9.
    (0x021C3D48, 0x021C3D4C), (0x021C3D60, 0x021C3D64),
    # Pending and local command dispatchers.
    (0x021C3FB8, 0x021C4018), (0x021C4028, 0x021C4134),
)


def check_duel_clock_relocations(start, image, records, ranges=DUEL_CLOCK_CODE):
    """Require the Thumb calls and RAM pointers used during setup, expiry and the opening deal."""
    for lo, hi in ranges:
        for pc in range(lo, hi, 2):
            opcode, = struct.unpack_from("<H", image, pc - start)
            if opcode & 0xF800 == 0xF000:
                if pc + 4 > hi:
                    sys.exit(f"ov003 duel clock {pc:#010x}: truncated Thumb call")
                second, = struct.unpack_from("<H", image, pc + 2 - start)
                suffix = second & 0xF800
                if suffix not in (0xE800, 0xF800):
                    sys.exit(f"ov003 duel clock {pc:#010x}: invalid Thumb call")
                site = pc
                kind = "thumb_call_arm" if suffix == 0xE800 else "thumb_call"
            elif opcode & 0xF800 == 0x4800:
                site = ((pc + 4) & ~3) + (opcode & 0xFF) * 4
                if site + 4 > start + len(image):
                    sys.exit(f"ov003 duel clock {pc:#010x}: literal outside overlay")
                if not 0x02000000 <= word(image, site - start) < 0x02400000:
                    continue
                kind = "load"
            else:
                continue
            target = destination(kind, site, word(image, site - start))
            owner = "main" if target < start else "overlay(3)"
            if records.get(site) != (kind, target, owner):
                sys.exit(f"ov003 duel clock {site:#010x}: expected {kind} to {target:#010x} in {owner}")


EFFECT_TABLES = ((0x02275C04, 698), (0x02279D74, 777), (0x0227E64C, 1307), (0x022860D4, 1334))


def check_effect_tables(start, image, records, tables=EFFECT_TABLES):
    """Check all four sorted CID ranges selected by the lookup at 0x0224A118."""
    for base, count in tables:
        previous = 0
        for row in range(base, base + count * 24, 24):
            cid = word(image, row - start)
            if not previous <= cid < 0x4000 or not cid:
                sys.exit(f"ov003 effect row {row:#010x}: invalid or out-of-order CID {cid:#x}")
            previous = cid
            for site in range(row + 4, row + 24, 4):
                target = word(image, site - start)
                if not target:
                    continue
                if not (target & 1 and start <= target < base) or records.get(site) != ("load", target, "overlay(3)"):
                    sys.exit(f"ov003 effect pointer {site:#010x}: expected Thumb load to {target:#010x}")


def check_target_rules(start, image, records, base=0x022713C4, count=1389):
    """Duel_FindTargetRule searches sorted CIDs with two special trailing keys."""
    previous = 0
    for i in range(count):
        row = base + 12 * i
        cid = word(image, row - start) & 0xFFFF
        if i >= count - 2:
            if cid != 0x10000 - (count - i):
                sys.exit(f"ov003 target rule {i}: invalid special key {cid:#x}")
        elif not previous <= cid < 0x4000 or not cid:
            sys.exit(f"ov003 target rule {i}: invalid or out-of-order CID {cid:#x}")
        previous = cid
        callback = word(image, row + 4 - start)
        if not (start <= callback < 0x0226C210 and callback & 1):
            sys.exit(f"ov003 target rule {i}: invalid Thumb callback")
        if records.get(row + 4) != ("load", callback, "overlay(3)"):
            sys.exit(f"ov003 target rule {i}: missing pointer to {callback:#010x}")


# Physical tables consumed by DuelAI_CountRules and DuelAI_GetRule.
AI_TABLES = (
    (0x02391820, 2), (0x023918A0, 4), (0x023918C0, 5), (0x023918E8, 6),
    (0x02391970, 9), (0x023919B8, 12), (0x02391AA0, 21), (0x02391B48, 27),
    (0x02391C20, 28), (0x02391EE4, 75), (0x0239213C, 101), (0x0239286C, 188),
    (0x02392E4C, 267), (0x023936A4, 487), (0x023945DC, 1240),
)
AI_SCAN_CALLERS = (
    0x0233C03C, 0x0233C06C, 0x0233C0B6, 0x0233C322, 0x0233C608, 0x0233C650,
    0x023411E8, 0x02341206, 0x023422CA, 0x023430D0, 0x0234313E, 0x023431CC,
    0x023432C6, 0x02343498, 0x02343562, 0x023877F8,
)

# Thumb calls across the end of duel_ai_candidate.c during Narumi's opening.
AI_HAND_CALLS = (
    (0x022E1E6C, 0x023539D4), (0x022E1EB4, 0x02347EF4), (0x022E1FAE, 0x02347F5C),
    (0x022E2EB0, 0x0235A718), (0x022E3386, 0x02349EC4), (0x0230EB4A, 0x02355ED8),
    (0x02314036, 0x023511FC), (0x02314092, 0x02352480), (0x0234189A, 0x0235B374),
    (0x02342094, 0x02355D80), (0x02342296, 0x02384944), (0x023422A6, 0x023849C8),
    (0x0234238E, 0x02347318), (0x02343272, 0x02355B68), (0x0234733A, 0x0230EC04),
    (0x02347352, 0x0230EC04), (0x0234736A, 0x0230EC04), (0x02347382, 0x0230EC04),
    (0x02356070, 0x022C5AA4), (0x023565FE, 0x022DBF88), (0x02356610, 0x0230EC04),
    (0x02356632, 0x022C5A8C), (0x0235670E, 0x022CCA9C), (0x02384A18, 0x0230A4AC),
    (0x02384D6A, 0x022D6F80), (0x02385506, 0x022DAB80), (0x02385560, 0x022DBF40),
    (0x0238563A, 0x022D72B0), (0x0238576A, 0x022D72B0), (0x02386726, 0x023430B0),
    (0x02386976, 0x023431AC), (0x02386994, 0x0234174C), (0x023869A6, 0x02341768),
    (0x023869F2, 0x0230A4AC), (0x02386A6C, 0x022C5AA4), (0x0238715E, 0x0234174C),
    (0x02387170, 0x02341768), (0x02387190, 0x023431AC), (0x023871A4, 0x02343260),
    (0x023871B6, 0x0234326C), (0x0238720A, 0x02343260), (0x0238727C, 0x0234326C),
    (0x023872AE, 0x0233F188), (0x02387878, 0x0230EB00),
)


# All these sites follow DuelAI_ScoreTarget and call back across its end.
AI_PRIORITY_CALLS = (
    (0x023629FC, 0x0235C464), (0x02362A06, 0x0235C2DC),
    (0x02362A1C, 0x022DA7A8), (0x02362A2A, 0x023481BC),
)
AI_SCORE_CALLS = AI_PRIORITY_CALLS + (
    (0x0235E034, 0x0235DDD4), (0x0235E992, 0x0235DDD4), (0x0235E9AA, 0x0235DDD4),
    (0x0235EA90, 0x0235C344), (0x02361132, 0x0235DF74), (0x0236121A, 0x0235DDD4),
    (0x0236136A, 0x0235C344), (0x023613B0, 0x0235DDD4), (0x02361502, 0x0235DF74),
    (0x02361544, 0x0235DF74), (0x02364F5E, 0x0235DF74), (0x02364F7E, 0x0235DF74),
    # Calls across the same boundary during Dragon Ravine's first turn.
    (0x0236CD48, 0x022D7A8C), (0x0236CE4C, 0x022D3D68), (0x0236CE74, 0x022C9A34),
    (0x0236CEA2, 0x02355F60), (0x02380F0C, 0x02347B8C), (0x02382BFE, 0x022C5AA4),
    (0x02382C5C, 0x0230EC04), (0x02382C90, 0x0230EC04), (0x02382CA8, 0x0230EC04),
    (0x02389CB6, 0x022DAEF0), (0x02389D94, 0x02310904),
    # Salida keeps making decisions after the two-target Future Fusion reveal.
    (0x0236AC2C, 0x022CEA44), (0x0236DF36, 0x022CCA50), (0x02384972, 0x022C5AA4),
    (0x02386710, 0x02355ED8), (0x02386738, 0x02355ED8), (0x02386762, 0x02355ED8),
    (0x023867F4, 0x02355ED8), (0x02386806, 0x023430F8), (0x02386812, 0x02343104),
    (0x02386822, 0x0234174C), (0x02386830, 0x02341768), (0x02386848, 0x02351294),
    (0x02386A7C, 0x02355D80), (0x02386A8A, 0x02355DB8), (0x02386AF6, 0x0230AC18),
    (0x02387022, 0x0234ECB0), (0x02387358, 0x0234174C), (0x02387368, 0x02341768),
    (0x0238737E, 0x02343260), (0x02387390, 0x0234326C), (0x023873C4, 0x02355ED8),
    (0x023876BC, 0x02356C94), (0x023876D2, 0x022C64B0), (0x023878B0, 0x0230AC18),
    # Adjacent decisions in the same AI turn.
    (0x023867D2, 0x0230A4AC), (0x02386890, 0x02343260), (0x0238689A, 0x0234326C),
    (0x023868B2, 0x023431AC), (0x023868E4, 0x0230A4AC),
    (0x0238EBC6, 0x02355B68), (0x0238EBEE, 0x02355B88),
)
AI_SCORE_POINTERS = (0x02362564, 0x023628D0)


def check_ai_score_calls(start, image, growth, records=None, *, wrapper_growth=0, base_delta=0):
    """Check Thumb calls and callback pointers after the scoring function grows."""
    for site, target in AI_SCORE_CALLS:
        if records is not None and records.get(site) != ("thumb_call", target, "overlay(5)"):
            sys.exit(f"ov005 scoring {site:#010x}: expected call to {target:#010x}")
        moved = site + base_delta + growth
        pair = word(image, moved - start)
        check(f"AI scoring BL at {moved:#010x}", pair & 0xF800F800, 0xF800F000)
        # Editing the evaluator moves the wrapper too. Editing just the wrapper leaves its entry fixed.
        expected = target + wrapper_growth if target == 0x0235DF74 else target
        check(f"AI scoring destination at {moved:#010x}", destination("thumb_call", moved, pair), expected + base_delta)
    for site in AI_SCORE_POINTERS:
        if records is not None and records.get(site) != ("load", 0x0235DF75, "overlay(5)"):
            sys.exit(f"ov005 scoring {site:#010x}: expected Thumb pointer")
        moved = site + base_delta + growth
        check(f"AI scoring callback at {moved:#010x}", word(image, moved - start),
              0x0235DF75 + base_delta + wrapper_growth)


def check_ai_hand_calls(start, image, growth):
    """Check a size change just after the linked hand candidate unit."""
    for site, target in AI_HAND_CALLS:
        if site >= 0x023468E4:
            site += growth
        if target >= 0x023468E4:
            target += growth
        pair = word(image, site - start)
        check(f"AI hand BL at {site:#010x}", pair & 0xF800F800, 0xF800F000)
        check(f"AI hand destination at {site:#010x}", destination("thumb_call", site, pair), target)


AI_FUSION_CALLS = (
    (0x02313A34, 0x02310CA8), (0x02313A40, 0x02310888), (0x02313A52, 0x0230EC04),
    (0x02313A5E, 0x0230F2FC), (0x02313A74, 0x0230EC04), (0x02313A90, 0x022D72B0),
    (0x02313AC4, 0x022DBF64), (0x02313AD2, 0x022DBF64), (0x02313ADC, 0x0238064C),
    (0x02313AF2, 0x023108D8), (0x02313B7C, 0x02368724), (0x02313BA0, 0x02310A4C),
    (0x02313BA6, 0x02380698),
    # Later field decisions in the same duel, before the score edit in the image.
    (0x023421EC, 0x023808A0), (0x02342214, 0x02380908),
)


def check_ai_fusion_calls(start, image, score_growth=0, records=None, *, base_delta=0):
    """The evaluator and field decisions stay put. Their downstream callees move."""
    for site, target in AI_FUSION_CALLS:
        if records is not None and records.get(site) != ("thumb_call", target, "overlay(5)"):
            sys.exit(f"ov005 fusion {site:#010x}: expected call to {target:#010x}")
        site += base_delta
        pair = word(image, site - start)
        check(f"AI fusion BL at {site:#010x}", pair & 0xF800F800, 0xF800F000)
        moved = target + score_growth if target >= 0x0235DF74 else target
        check(f"AI fusion destination at {site:#010x}", destination("thumb_call", site, pair), moved + base_delta)


# Verified Thumb call ranges in Salida's turn dispatch and the large AI selector.
AI_TURN_RANGES = ((0x02386A00, 0x0238784C, 59), (0x0238B2A8, 0x0238E3E0, 216))


def check_ai_turn_calls(original, image, growth, records=None, *, base_delta=0, ranges=AI_TURN_RANGES):
    """Check calls back across the score edit, independently of the relocation inventory."""
    start = 0x022C5900
    for first, end, expected in ranges:
        count = 0
        for site in range(first, end - 2, 2):
            pair = word(original, site - start)
            if pair & 0xF800F800 != 0xF800F000:
                continue
            target = destination("thumb_call", site, pair)
            if not start <= target < 0x0235DF74:
                continue
            if records is not None and records.get(site) != ("thumb_call", target, "overlay(5)"):
                sys.exit(f"ov005 turn {site:#010x}: expected call to {target:#010x}")
            moved = site + growth + base_delta
            after = word(image, site - start + growth)
            check(f"AI turn BL at {moved:#010x}", after & 0xF800F800, 0xF800F000)
            check(f"AI turn destination at {moved:#010x}", destination("thumb_call", moved, after), target + base_delta)
            count += 1
        check(f"AI turn calls from {first:#010x}", count, expected)


AI_LIST_CALL_COUNTS = {
    0x023914B8: 1,
    0x022CC6B4: 13, 0x022CC6E0: 5, 0x022CC6EC: 1,
    0x022DA6EC: 2, 0x022DA7A8: 13, 0x022DBF2C: 43,
    0x022DC804: 218, 0x022DC814: 2, 0x022DC82C: 21, 0x022DC848: 11, 0x022DC858: 17,
    0x022DC870: 1, 0x022DC880: 2, 0x022DC89C: 3, 0x022DC8A8: 5, 0x022DC8C4: 11,
    0x022DC8D8: 26, 0x022DC90C: 4, 0x022DC91C: 3, 0x022DC938: 13, 0x022DC948: 2,
    0x022DC970: 1, 0x022DC984: 4, 0x022DC9D4: 3,
    0x022E0050: 229,
    0x022F0524: 12, 0x022F1C44: 3,
    0x02308478: 2, 0x0230B590: 3, 0x0230C068: 6, 0x0230C104: 1, 0x0230C15C: 2, 0x0230C1EC: 2,
    0x0230C764: 2, 0x0230C8D4: 24, 0x0230C9A4: 1,
    0x0230E448: 2, 0x0230E808: 3, 0x0230E8CC: 2,
    0x0230AC70: 1, 0x0230AC88: 2, 0x0230ACC8: 6, 0x0230ACE4: 9,
    0x023108D8: 20, 0x02310904: 57,
    0x023139D0: 1, 0x02313BFC: 1, 0x02313C28: 2,
    0x02316978: 2, 0x0234719C: 4,
    0x02347DD4: 133, 0x02347DF4: 5,
    0x02350CC8: 62,
    0x023511FC: 239, 0x0235122C: 12,
    0x0235125C: 6,
    0x023512D4: 3, 0x02351484: 3, 0x02351498: 2,
    0x02352638: 4, 0x02352678: 19,
    0x02358008: 11,
    0x0235A9D8: 3, 0x0235A9EC: 4, 0x0235AA14: 2, 0x0235AA28: 1,
    0x0235C2DC: 109, 0x0235C2EC: 1, 0x0235C310: 11, 0x0235C320: 23,
    0x023830F4: 15,
}


FIELD_CALL_COUNTS = {
    0x021A1238: 7, 0x021A1268: 5, 0x021A129C: 2, 0x021A1430: 680, 0x021A1460: 1, 0x021A14B4: 157,
    0x021AD334: 3, 0x021AD380: 15, 0x021AD3C8: 8, 0x021B0828: 5, 0x021B0838: 9, 0x021B0848: 20,
    0x021ABFA8: 114, 0x021AC620: 4, 0x021AC720: 2, 0x021AC72C: 4,
    0x021AC75C: 2, 0x021AC768: 5, 0x021B1EE8: 34,
    0x021B88F0: 5, 0x021B8D78: 3, 0x021B8D90: 29, 0x021B8E30: 154,
    0x021BE254: 1, 0x021C479C: 362, 0x021C47CC: 65, 0x021C7CAC: 54, 0x021C7CDC: 5,
    0x021C750C: 2, 0x021D2AD8: 19, 0x021D2B38: 88, 0x021D2B88: 28, 0x021D2BC8: 112,
    0x02234634: 9, 0x0223473C: 6, 0x022347B0: 30, 0x02234880: 20, 0x02235604: 7,
    0x022078FC: 10, 0x02207908: 7, 0x022079C8: 5, 0x022087B4: 1, 0x022345F4: 20, 0x0225BE1C: 4,
}


def check_thumb_call_counts(start, image, records, counts, owner):
    """Check original Thumb calls, including ones whose displacement stays constant."""
    seen = dict.fromkeys(counts, 0)
    for offset in range(0, len(image) - 2, 2):
        pair = word(image, offset)
        if pair & 0xF800F800 != 0xF800F000:
            continue
        site = start + offset
        target = destination("thumb_call", site, pair)
        if target in seen:
            if records.get(site) != ("thumb_call", target, owner):
                sys.exit(f"{owner} {site:#010x}: expected call to {target:#010x}")
            seen[target] += 1
    for target, count in counts.items():
        check(f"{owner} calls to {target:#010x}", seen[target], count)


HAND_OPTIONS_END = 0x022DCD6C
GEMINI_END = 0x0230C8D4
HAND_END = 0x0230EA28
IMMEDIATE_END = 0x0230EAE8
AUTO_END = 0x0230EB00
SUMMON_CROSSINGS = {
    HAND_OPTIONS_END: 5430, GEMINI_END: 4907, HAND_END: 4875, IMMEDIATE_END: 4876, AUTO_END: 4883,
}


def summon_crossings(start, text, boundary):
    """Decode original Thumb calls across one summon search boundary in either direction."""
    count = 0
    for offset in range(0, len(text) - 2, 2):
        pair = word(text, offset)
        if pair & 0xF800F800 != 0xF800F000:
            continue
        site = start + offset
        target = destination("thumb_call", site, pair)
        if not start <= target < start + len(text) or (site < boundary) == (target < boundary):
            continue
        yield site, target
        count += 1
    check(f"AI summon calls across {boundary:#010x}", count, SUMMON_CROSSINGS[boundary])


def check_summon_crossings(start, text, records):
    """A uniform overlay shift alone cannot expose a missing internal relocation."""
    for boundary in SUMMON_CROSSINGS:
        for site, target in summon_crossings(start, text, boundary):
            if records.get(site) != ("thumb_call", target, "overlay(5)"):
                sys.exit(f"ov005 summon search {site:#010x}: expected call to {target:#010x}")


def check_ai_rules(start, image, records, tables=AI_TABLES):
    """Same-overlay calls can keep their displacement even with a missing relocation."""
    check_ai_hand_calls(start, image, 0)
    check_ai_score_calls(start, image, 0, records)
    check_ai_fusion_calls(start, image, records=records)
    for site, target in AI_HAND_CALLS:
        if records.get(site) != ("thumb_call", target, "overlay(5)"):
            sys.exit(f"ov005 hand {site:#010x}: expected call to {target:#010x}")
    for site in (*AI_SCAN_CALLERS, 0x02346F94):
        target = 0x02346D64 if site == 0x02346F94 else 0x02346F78
        if records.get(site) != ("thumb_call", target, "overlay(5)"):
            sys.exit(f"ov005 scan {site:#010x}: expected call to {target:#010x}")
        check("AI scan destination", destination("thumb_call", site, word(image, site - start)), target)
    for base, count in tables:
        for site in range(base + 4, base + 8 * count, 8):
            callback = word(image, site - start)
            if not (start <= callback < AI_TEXT_END and callback & 1):
                sys.exit(f"ov005 rule {site:#010x}: invalid Thumb callback")
            if records.get(site) != ("load", callback, "overlay(5)"):
                sys.exit(f"ov005 rule {site:#010x}: expected pointer to {callback:#010x}")


def check_module(folder: Path, build: Path, layout: Layout, arena: int) -> int:
    module = "main" if folder.name == "arm9" else folder.name
    stem = "arm9" if module == "main" else module
    if module.startswith("ov"):
        stem = f"arm9_{module}"
    path = Path("build") / f"{stem}.bin"
    original = (build / path).read_bytes()
    shifted = (build / layout.variant / path).read_bytes()
    sections = (folder / "delinks.txt").read_text()
    start = int(re.search(r"start:(\w+)", sections)[1], 0)
    base = start + layout.bases.get(module, 0)
    check_callbacks(module, start, original, shifted, layout)
    check_shared_sites(module, start, original, shifted, layout)
    check_gx_dma(module, start, original, shifted, layout)
    if module == "main":
        check_caption_pointers(start, original, shifted, layout)
        check_main_oam(start, original, shifted, layout)
        check_main_indices(start, original, shifted, layout)
    count = 0
    calls = {}
    frame_records = {}
    for line in (folder / "relocs.txt").read_text().splitlines():
        if not line.startswith("from:"):
            continue
        fields = dict(item.split(":", 1) for item in line.split())
        address = int(fields["from"], 0)
        kind = fields["kind"]
        if module in ("ov003", "ov005") and kind in ("arm_call", "arm_call_thumb", "thumb_call", "thumb_call_arm", "load"):
            target = int(fields["to"], 0) + int(fields.get("add", "0"), 0)
            frame_records[address] = kind, target, fields.get("module", "main")
        if module == "ov003" and kind == "thumb_call":
            callee = int(fields["to"], 0)
            if fields.get("module") == ("main" if callee < start else "overlay(3)"):
                calls[address] = callee
        moved = address + layout.displacement(module, address)
        before = word(original, address - start)
        after = word(shifted, moved - base)
        label = f"{module} {address:#010x} {kind}"
        if kind.startswith("thumb_call"):
            check(label + " instruction", after & 0xF800F800, before & 0xF800F800)
        elif kind.startswith("arm_"):
            mask = 0xFE000000 if kind == "arm_call_thumb" else 0xFF000000
            check(label + " instruction", after & mask, before & mask)
        target = destination(kind, address, before)
        if kind == "overlay_id":
            # The literal moves with its caller, but the ID is independent of the overlay base.
            expected = int(fields["to"], 0)
            check(label + " original ID", target, expected)
            if fields.get("module") != f"overlay({expected})" or not 0 <= expected < OVERLAY_COUNT:
                sys.exit(f"{label}: invalid overlay ID or owner")
        elif kind == "link_time_const(__CODE_HI)":
            expected = arena
        else:
            owner = fields.get("module", "main")
            symbol = int(fields["to"], 0) if "to" in fields else target
            if owner == "none":
                sys.exit(f"{label}: unresolved target")
            owners = [owner]
            if owner.startswith("overlay"):
                owners = [f"ov{int(number):03}" for number in re.findall(r"\d+", owner)]
            deltas = {layout.displacement(name, symbol) for name in owners}
            if len(deltas) != 1:
                sys.exit(f"{label}: {owner} targets move by different amounts")
            expected = target + deltas.pop()
        check(label, destination(kind, moved, after), expected)
        count += 1
    if module == "ov003":
        check_hand_calls(start, original, calls)
        check_duel_frame_relocations(start, original, frame_records)
        check_duel_clock_relocations(start, original, frame_records)
        check_effect_tables(start, original, frame_records)
        check_target_rules(start, original, frame_records)
        check_thumb_call_counts(start, original[:0x0226C210 - start], frame_records, FIELD_CALL_COUNTS, "overlay(3)")
    elif module == "ov005":
        check_ai_rules(start, original, frame_records)
        check_ai_turn_calls(original, original, 0, frame_records)
        text = original[:AI_TEXT_END - start]
        check_summon_crossings(start, text, frame_records)
        check_thumb_call_counts(start, text, frame_records, AI_LIST_CALL_COUNTS, "overlay(5)")
        # The last function used to be classified as read-only data, hiding all seven calls.
        tail = text[0x023914B8 - start:]
        check_thumb_call_counts(0x023914B8, tail, frame_records, {0x021B25D4: 1, 0x0219C98C: 3}, "overlay(3)")
        check_thumb_call_counts(0x023914B8, tail, frame_records, {
            0x0202ABB8: 1, 0x02029E60: 1, 0x02022FC8: 1,
        }, "main")
        check_thumb_call_counts(start, text, frame_records, {
            0x021A1238: 3, 0x021A1268: 1, 0x021A1430: 156, 0x021A1460: 1, 0x021A14B4: 18,
            0x021ABFA8: 23, 0x021AD334: 15, 0x021AD380: 22, 0x021AD3C8: 15,
            0x021B0838: 4, 0x021B0848: 2, 0x021B1EE8: 34,
        }, "overlay(3)")
    return count


def main(version: str, variant: str) -> None:
    build = Path("build") / version
    name = f"yugioh2011_{version}.nds"
    original = (build / name).read_bytes()
    shifted = (build / variant / name).read_bytes()
    check("header CRC", struct.unpack_from("<H", shifted, HEADER_CRC)[0], crc16(shifted[:HEADER_CRC]))
    check("secure CRC", struct.unpack_from("<H", shifted, SECURE_AREA_CRC)[0], secure_crc(original, shifted))

    old = overlays(original)
    new = overlays(shifted)
    layout = expected_layout(variant, old)
    for module, row in old.items():
        delta = layout.bases[module]
        growth = layout.offset(module, row[1] + row[2])
        for index, field in enumerate(("base", "size", "bss", "ctor start", "ctor end", "file ID"), 1):
            change = (delta, growth, 0, delta + growth, delta + growth, 0)[index - 1]
            check(f"{module} {field}", new[module][index], row[index] + change)
    arena = max(row[1] + row[2] + row[3] for row in new.values())
    info = word(shifted, 0x20) + 0xB88
    bss = 0x020AF120
    check("BSS start", word(shifted, info + 12), bss + layout.offset("main", bss))
    check("BSS end", word(shifted, info + 16), new["ov001"][1])
    arm9 = (build / variant / "build/arm9.bin").read_bytes()
    check("main arena low", word(arm9, 0x51ED8 + layout.offset("main", 0x02051ED8)), arena)
    files = sorted((Path("config") / version / "arm9").rglob("relocs.txt"))
    check("ARM9 modules", len(files), OVERLAY_COUNT + 3)
    count = sum(check_module(path.parent, build, layout, arena) for path in files)
    print(f"{variant} OK: {len(files)} modules, {count} relocations, main arena at {arena:#010x}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("variant", choices=INSERTIONS, nargs="?", default="shift")
    args = parser.parse_args()
    main(args.version, args.variant)
