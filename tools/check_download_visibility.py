"""Check download visibility, partner lookup and result storage on sparse save IDs."""

import argparse
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_download_results import (
    COUNTS,
    DATA,
    TAG,
    cartridge,
    record,
    reload_records,
    request_download,
    resolve,
    seed,
)
from check_rpg_paths import STACK
from check_shift import overlays
from unicorn.arm_const import (
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R8,
    UC_ARM_REG_R10,
    UC_ARM_REG_SP,
)


def downloads(all_marked):
    records = []
    for slot, kind in ((0, 0), (4, 1), (189, 0)):
        image = bytearray(record(kind, slot + 1, 100 + slot, (8 + slot, 9, 10), identifier=slot))
        image[DATA + 0x7C] = kind
        if slot == 0 or all_marked:
            image[DATA + 0x37] |= 0x80  # Bit 31 of appearance.
        records.append(bytes(image))
    return records


def check_partner(save, records):
    """The four-player view must still locate the marked partner in slot zero."""
    cpu, addr = save.cpu, save.addr
    view = addr["data_ov007_021610a0"]
    build = addr["func_ov007_02159180"]
    save.store(addr["data_020b8f3c"], 0x2003)
    save.store(save.profile + 0x2440, 0x8000)
    cpu.reg_write(UC_ARM_REG_R0, view)
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    save.replay.run(build, build + 0xB0, limit=2000000)
    save.check_io("partner list")
    expect("partner count", save.word(view + 0x54) & 0xFFFF, len(records))
    expect("partner IDs", cpu.mem_read(view + 0x5C, len(records)), bytes(row[0] for row in records))

    # Resume after the default player setup and inspect the replacement call.
    cpu.reg_write(UC_ARM_REG_R4, save.word(save.profile + 0x2440) & 0xFFFF)
    cpu.reg_write(UC_ARM_REG_R6, view)
    cpu.reg_write(UC_ARM_REG_R8, 2)
    save.replay.run(build + 0x428, addr["DuelSetup_SetDuelist"])
    expect("partner slot", cpu.reg_read(UC_ARM_REG_R0), 2)
    expect("partner pointer", cpu.reg_read(UC_ARM_REG_R1), view + 0x11C)
    expect("partner deck", cpu.reg_read(UC_ARM_REG_R2), view + 0x11C + 0x64)
    expect("partner data", cpu.mem_read(view + 0x11C, TAG - DATA) == records[0][DATA:TAG], True)


def check_profile(save, records):
    """Overlay 25 excludes marked downloads even on the original link."""
    cpu, addr = save.cpu, save.addr
    start = addr["func_ov025_0214cfec"]
    cpu.reg_write(UC_ARM_REG_SP, STACK)
    cpu.reg_write(UC_ARM_REG_R5, 0)
    save.replay.run(start + 0x68, start + 0x98, limit=2000000)
    save.check_io("profile list")
    expect("profile count", save.word(addr["data_ov025_02163708"]) & 0xFFFF, 2)
    expect("profile IDs", cpu.mem_read(addr["data_ov025_0215415c"], 2), bytes((4, 189)))
    for index, row in enumerate(records[1:]):
        entry = addr["data_ov025_0215421c"] + (TAG - DATA) * index
        expect("profile data", cpu.mem_read(entry, TAG - DATA) == row[DATA:TAG], True)
        expiry = addr["data_ov025_02162f9c"] + 8 * index
        expect("profile expiry", cpu.mem_read(expiry, 8), row[4:DATA])

    # The second visible row is written to the profile as a tagged save ID.
    confirm = addr["func_ov025_0214df18"]
    view = addr["data_ov025_02153c8c"]
    save.store(view + 0x34, 0x8001)
    save.store(save.profile + 0x2440, 0x12340000)
    cpu.reg_write(UC_ARM_REG_R5, save.profile + 0x2440)
    cpu.reg_write(UC_ARM_REG_R10, view)
    save.replay.run(confirm + 0x178, confirm + 0x1C4, limit=2000000)
    save.check_io("profile selection")
    expect("selected profile ID", save.word(save.profile + 0x2440), 0x123480BD)


def verify(root, hide_marked):
    table = overlays((root / "yugioh2011_eur.nds").read_bytes())
    for module, all_marked in (("ov007", False), ("ov007", True), ("ov025", False)):
        with ExitStack() as hooks:
            save = cartridge(root, hooks)
            save.cpu.mem_write(table[module][1], (root / f"build/arm9_{module}.bin").read_bytes())
            records = downloads(all_marked)
            seed(save, records)
            before = save.backup.copy()
            if module == "ov025":
                check_profile(save, records)
            else:
                first, other, last = records
                if hide_marked:
                    regular = [] if all_marked else [(1, last)]
                    alternate = [] if all_marked else [(0, other)]
                else:
                    regular = [(0, first), (2, last)]
                    alternate = [(1, other)]
                request_download(save, 0x2002, alternate)
                request_download(save, 0x2001, regular)
                if all_marked:
                    check_partner(save, records)
            expect("read-only lists", save.backup == before, True)
            if module == "ov007" and not all_marked:
                # A fresh load must preserve both neighbors and the selected deck.
                target = 2 if hide_marked else 0
                resolve(save, 1, 7, records[target][0])
                changed = bytearray(records[target])
                changed[COUNTS] += 1
                records[target] = bytes(changed)
                reload_records(root, save.backup, records, 6)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("links", type=Path, nargs="+")
    parser.add_argument("--hide-marked", action="store_true", help="exclude marked opponents for actions 0x2001 and 0x2002")
    args = parser.parse_args()
    for link in args.links:
        verify(link, args.hide_marked)
        print(f"{link} OK: result to ID {189 if args.hide_marked else 0}, marked partner, profile ID 189")
