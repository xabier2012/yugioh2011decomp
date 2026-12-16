"""Shared Unicorn setup for the linked model animation readers."""

import re
from functools import lru_cache
from pathlib import Path

import lz
import narc
import pac
from check_shift import check
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

# Leave 256 KiB for the file. The largest BYYP model animation takes 183,660 bytes.
FILE = 0x02300000
MODEL = 0x02340000
HEAP = 0x02350000
STACK = 0x023F0000
RETURN = 0x023F8000


@lru_cache(maxsize=1)
def text_addresses(path: Path, mtime_ns: int) -> dict[str, int]:
    """Parse the link map once per build, even when replaying many members."""
    symbols = path.read_text(encoding="utf-8", errors="replace")
    return {
        name: int(address, 16)
        for address, name in re.findall(
            r"^\s*([0-9A-F]{8}) [0-9A-F]{8} \.text\s+(\w+)\s", symbols, re.MULTILINE
        )
    }


def setup(root: Path, data: bytes, allocations: list[int]):
    if len(data) > MODEL - FILE or sum(allocations) > STACK - HEAP - 0x1000:
        raise ValueError("animation exceeds replay memory")
    path = (root / "arm9.o.xMAP").resolve()
    addresses = text_addresses(path, path.stat().st_mtime_ns)
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    cpu.mem_map(0x01FF8000, 0x408000)
    cpu.mem_write(0x01FF8000, (root / "build/itcm.bin").read_bytes())
    cpu.mem_write(0x02000000, (root / "build/arm9.bin").read_bytes())
    cpu.mem_write(FILE, data)
    cpu.mem_write(HEAP, b"\xcc" * 0x1000)
    sizes = iter(allocations)
    next_ptr = HEAP

    def allocate(uc, pc, size, unused):
        nonlocal next_ptr
        amount = uc.reg_read(UC_ARM_REG_R0)
        check("allocation size", amount, next(sizes, -1))
        check("alignment", uc.reg_read(UC_ARM_REG_R1), 4)
        check("heap", uc.reg_read(UC_ARM_REG_R2), 5)
        uc.reg_write(UC_ARM_REG_R0, next_ptr)
        next_ptr += amount
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def call(name, *args, limit=100000, thumb=False):
        cpu.reg_write(UC_ARM_REG_SP, STACK)
        cpu.reg_write(UC_ARM_REG_LR, RETURN)
        for reg, value in zip(
            (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args
        ):
            cpu.reg_write(reg, value)
        cpu.emu_start(addresses[name] | int(thumb), RETURN, count=limit)
        check(name + " return", cpu.reg_read(UC_ARM_REG_PC), RETURN)
        return cpu.reg_read(UC_ARM_REG_R0)

    alloc = addresses["Heap_Alloc"]
    cpu.hook_add(UC_HOOK_CODE, allocate, begin=alloc, end=alloc)
    return cpu, addresses, call, sizes


def replay(root: Path, rom: Path | None, suffix: str, expected: int, label: str, run):
    """Run a linked check on every matching model and effect resource in the ROM."""
    files = pac.nitrofs_files((rom or root / "yugioh2011_eur.nds").read_bytes())
    total = keys = samples = 0
    for stem in ("monmodel", "effect"):
        for member, packed in pac.parse_pac(files[f"Data_arc_pac/{stem}.pac"]):
            if not member.endswith(".narc.lz"):
                continue
            for name, blob in narc.parse(lz.decompress(packed)):
                if name.endswith(suffix):
                    try:
                        count, checked = run(root, blob)
                    except (ValueError, SystemExit) as exc:
                        raise SystemExit(f"{member}/{name}: {exc}") from exc
                    keys += count
                    samples += checked
                    total += 1
    check(f"BYYP {label}", total, expected)
    print(f"{root}: {total} {label}, {keys} keys, {samples} samples")
