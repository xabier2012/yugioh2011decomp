#!/usr/bin/env python3
"""Replay BYYP visibility selection and the draw decision with Unicorn.

python tools/check_yiva.py build/eur
python tools/check_yiva.py build/eur/mod --rom build/eur/pac/yugioh2011_eur.nds
"""

import argparse
import struct
from pathlib import Path

import lz
import narc
import pac
import yiva
from check_animation import FILE, MODEL, STACK, setup
from check_shift import check
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_SP

NODES = MODEL + 0x1000


def read_member(rom: bytes) -> bytes:
    archive = pac.nitrofs_files(rom)["Data_arc_pac/monmodel.pac"]
    packed = dict(pac.parse_pac(archive))["m6639.narc.lz"]
    return dict(narc.parse(lz.decompress(packed)))["m6639_visanm.bin"]


def run(root: Path, data: bytes) -> None:
    tracks = yiva.decode(data)
    allocations = [8, len(tracks) * 4, *([16] * len(tracks)), len(tracks) * 8]
    cpu, addresses, call, sizes = setup(root, data, allocations)
    animation = call("func_01ffb2cc", FILE)
    count, pointers = struct.unpack("<II", cpu.mem_read(animation, 8))
    check("track count", count, len(tracks))
    states = call("func_01ffb4c8", count)
    check("remaining allocations", len(list(sizes)), 0)
    cpu.mem_write(MODEL + 0xA4, struct.pack("<II", animation, states))
    cpu.mem_write(MODEL + 8, struct.pack("<I", NODES))
    for index in range(count):
        pointer = struct.unpack("<I", cpu.mem_read(pointers + index * 4, 4))[0]
        record = struct.unpack_from("<4I", data, 32 + index * 16)
        expected = struct.pack("<4I", *record[:2], FILE + record[2], FILE + record[3])
        if cpu.mem_read(pointer, 16) != expected:
            raise SystemExit(f"track {index}: loader did not resolve both arrays")
        # Give each synthetic node one draw item so only the visibility gate can skip it.
        cpu.mem_write(NODES + index * 0x68 + 0x44, b"\x01\x00")

    draw = addresses["func_01ffd3cc"]
    draw_item = draw + 0xA0
    skip = draw + 0x2EC

    def stop(uc, pc, size, unused):
        uc.emu_stop()

    cpu.hook_add(UC_HOOK_CODE, stop, begin=skip, end=skip)
    visible = 0
    for frame in range(yiva.FRAMES):
        check("seek result", call("func_01fff26c", MODEL, 6, frame, 1), 1)
        for index, keys in enumerate(tracks):
            key = max(i for i, (start, _) in enumerate(keys) if start <= frame)
            state = struct.unpack("<I", cpu.mem_read(states + index * 8 + 4, 4))[0]
            check(f"track {index} frame {frame} key", state & 0x3FF, key)
            cpu.reg_write(UC_ARM_REG_SP, STACK)
            cpu.reg_write(UC_ARM_REG_R0, MODEL)
            cpu.reg_write(UC_ARM_REG_R1, index)
            cpu.emu_start(draw, draw_item, count=100)
            show = keys[key][1]
            check(
                f"track {index} frame {frame} draw",
                cpu.reg_read(UC_ARM_REG_PC),
                draw_item if show else skip,
            )
            visible += show
    print(
        f"{root}: {count} tracks, {yiva.FRAMES} frames, {visible} visible node frames"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("root", type=Path)
    parser.add_argument(
        "--rom", type=Path, help="override the ROM supplying the animation"
    )
    args = parser.parse_args()
    run(
        args.root,
        read_member((args.rom or args.root / "yugioh2011_eur.nds").read_bytes()),
    )
