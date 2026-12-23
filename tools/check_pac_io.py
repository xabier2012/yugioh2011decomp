"""Exercise the linked ARM9 PAC index cache and look up every member of a BYYP build."""

import argparse
import struct
from pathlib import Path

import pac
from check_display_cells import DEST, SOURCE, Machine, expect
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
)


class PacArchives:
    """Supply index blocks to the game and check the resulting cartridge reads."""

    def __init__(self, replay, files, folders):
        self.archives = {}
        self.members = {}
        self.opens = []
        # Separate, nonzero cartridge bases exercise index relocation on every PAC.
        for i, folder in enumerate(folders, 1):
            name = f"Data_arc_pac/{folder}.pac"
            archive = files[name]
            if len(archive) > 0x1000000:
                raise ValueError(f"{name} exceeds test cartridge window")
            self.archives[name.lower()] = (i << 24, archive)
            self.members[folder] = dict(pac.parse_pac(archive))
        for name in ("FS_InitFile", "FS_OpenFile", "FS_ReadFile", "FS_CloseFile"):
            pc = replay.addr[name]
            replay.cpu.hook_add(UC_HOOK_CODE, self.filesystem, name, begin=pc, end=pc)
        replay.call("Pac_Init", thumb=True)

    def filesystem(self, cpu, pc, size, name):
        file, dest, length = (cpu.reg_read(reg) for reg in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        result = 1
        if name == "FS_OpenFile":
            path = bytes(cpu.mem_read(dest, 128)).split(b"\0", 1)[0].decode("ascii").lstrip("/").lower()
            self.opens.append(path)
            base, self.archive = self.archives[path]
            self.cursor = 0
            cpu.mem_write(file + 0x24, struct.pack("<I", base))
        elif name == "FS_ReadFile":
            check("PAC index block", length, pac.CHUNK)
            block = self.archive[self.cursor:self.cursor + length]
            check("available index bytes", len(block), length)
            cpu.mem_write(dest, block)
            self.cursor += length
            result = length
        cpu.reg_write(UC_ARM_REG_R0, result)
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    def read(self, cpu, file, path, expected, length):
        offset, total, pos = struct.unpack("<III", cpu.mem_read(file, 12))
        folder = path.lstrip("/").rsplit("/", 1)[0]
        base, archive = self.archives[f"Data_arc_pac/{folder}.pac".lower()]
        start = offset - base
        if expected is None or total != len(expected) or pos + length > total or not 0 <= start <= len(archive) - total:
            raise SystemExit(f"{path}: invalid member read at {offset:#x}, size {total}, range {pos}+{length}")
        if archive[start:start + total] != expected:
            raise SystemExit(f"{path}: PAC lookup returned a different member")
        return pos, archive[start + pos:start + pos + length]


def lookup(replay, path, entry):
    """Call the lookup directly. Only the offset and size may change on a hit."""
    encoded = path.encode("ascii") + b"\0"
    if len(encoded) > 0x7F:
        raise ValueError(f"path too long for Pac_NormalizePath: {path}")
    guard = b"\xCC" * 12
    replay.cpu.mem_write(SOURCE, encoded)
    replay.cpu.mem_write(DEST, guard)
    check(path, replay.call("RomFile_Lookup", SOURCE, DEST), int(entry is not None))
    expected = guard if entry is None else struct.pack("<II", *entry) + guard[8:]
    expect(path, bytes(replay.cpu.mem_read(DEST, 12)), expected)


def check_indexes(root):
    files = pac.nitrofs_files((root / "yugioh2011_eur.nds").read_bytes())
    folders = [name.removeprefix("Data_arc_pac/").removesuffix(".pac") for name in files
               if name.startswith("Data_arc_pac/") and name.endswith(".pac")]
    replay = Machine(root, duel=False, hooks=())
    archives = PacArchives(replay, files, folders)
    counter = replay.addr["sPacCache"]
    check("initial PAC use counter", pac.u32(replay.cpu.mem_read(counter, 4), 0), 0)
    total = 0
    first = None
    for number, (folder, members) in enumerate(archives.members.items(), 1):
        key = f"Data_arc_pac/{folder}.pac".lower()
        base, data = archives.archives[key]
        # Independently derive each offset from the canonical aligned member order.
        used, names = pac.NAME_HEADER.unpack_from(data)
        tables = (len(members) + pac.PAIRS_PER_CHUNK - 1) // pac.PAIRS_PER_CHUNK
        start = (1 if used else names + tables) * pac.CHUNK
        cursor = start
        for name, payload in members.items():
            path = f"/{folder}/{name}"
            entry = (base + cursor, len(payload))
            lookup(replay, path, entry)
            if first is None:
                first = (path, entry)
            cursor += len(payload) + (-len(payload) % pac.CHUNK)
            total += 1
        check(key + " index bytes read", archives.cursor, start)
        check(key + " payload end", cursor, len(data))

        # BYYP compares only the stored length after checking the whole query's XOR.
        # One extra byte changes the XOR. A pair of identical bytes cancels out.
        name, payload = next(iter(members.items()))
        if name + "!" in members or name + "!!" in members:
            raise ValueError(f"suffix probe names in use in {key}")
        prefix = f"/{folder}/{name}"
        lookup(replay, prefix + "!", None)
        lookup(replay, prefix + "!!", (base + start, len(payload)))
        # Each cold index and each hit advance the counter. A miss does neither here.
        check(key + " use counter", pac.u32(replay.cpu.mem_read(counter, 4), 0), total + 2 * number)

    expected = [f"Data_arc_pac/{folder}.pac".lower() for folder in folders]
    expect("one open per archive", archives.opens, expected)
    # More than 32 distinct archives evict the oldest index. Its next use must reopen it.
    if first is None or len(folders) <= 32:
        raise ValueError("expected enough archives to exercise index eviction")
    lookup(replay, *first)
    expect("reload first archive", archives.opens, expected + expected[:1])
    check("reloaded PAC use counter", pac.u32(replay.cpu.mem_read(counter, 4), 0), total + 2 * len(folders) + 2)
    return len(folders), total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path, help="linked BYYP build directories")
    for root in parser.parse_args().roots:
        count, total = check_indexes(root)
        print(f"{root}: {count} PACs, {total} member offsets and sizes, suffix probes and index reload OK")


if __name__ == "__main__":
    main()
