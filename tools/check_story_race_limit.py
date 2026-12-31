"""Check a seven-second limit for Toru in the C handler with unchanged scripts."""

import argparse
import struct
from pathlib import Path

import pac
import race_road
import rpg_ws
from check_display_cells import expect
from check_race import check_archive
from check_rpg_paths import SOURCE, StoryReplay
from check_story_race import ARCHIVE, CALL, SCRIPT, Race, check_timer, ticks

ROM = "yugioh2011_eur.nds"
TORU = b"data/crs01.ws"


def records(files):
    """Read each literal pair of arguments to 0xA82, including the return path."""
    found = {}
    for member, blob in pac.parse_pac(files[ARCHIVE]):
        if not member.endswith(".lzws"):
            continue
        script = rpg_ws.parse(blob)
        prefix = (len(script.code) + 1) & 14
        for pc, (offset, _) in rpg_ws.race_calls(script.code, script.data).items():
            pointer, = struct.unpack_from("<H", script.code, pc - 2)
            if not prefix <= pointer < len(script.data) + prefix:
                raise ValueError(f"{member} at {pc:#x}: missing return path")
            name = script.data[pointer - prefix:].split(b"\0", 1)[0]
            found[member, pc] = struct.unpack_from("<4I", script.data, offset), name
    expect("direct races", len(found), 7)
    expect("Toru's race", found[SCRIPT, CALL], ((0, 0, 0, 180), TORU))
    return found


def prepare(replay, words, name):
    """Use a fresh sentinel around the shared 0x2B4-byte settings block."""
    cpu, addr = replay.cpu, replay.addr
    block = addr["data_020b6d90"]
    story = addr["gStorySave"] + 4
    cpu.mem_write(block, b"\xA5" * 0x2B8)
    cpu.mem_write(story, b"keep\0")
    cpu.mem_write(addr["gStoryVmBase"] + 0x28, struct.pack("<I", SOURCE))
    cpu.mem_write(SOURCE, struct.pack("<2I4I", 8, 24 if name else 0, *words) + name + b"\0")
    for key in ("gStoryVmStatus", "data_ov031_021bca0c"):
        cpu.mem_write(addr[key], bytes(4))
    replay.call("StoryCmd_PrepareRace", SOURCE)
    expected = (name or b"keep") + b"\0"
    expect("return script", cpu.mem_read(story, len(expected)), expected)
    expect("VM suspended", replay.word(addr["gStoryVmStatus"]), 2)
    expect("activity requested", replay.word(addr["data_ov031_021bca0c"]), 1)
    expect("end of settings", replay.word(block + 0x2B4), 0xA5A5A5A5)
    return cpu.mem_read(block, 0x2B4)


def compare(original, edited, files):
    cases = records(files)
    cases.update({
        "same course elsewhere": ((0, 0, 0, 180), b"data/sat01.ws"),
        "no path": ((0, 0, 0, 180), b""),
        "other course": ((1, 0, 0, 180), TORU),
        "other mode": ((0, 3, 0, 180), TORU),
        "shorter": ((0, 0, 0, 179), TORU),
        "longer": ((0, 0, 0, 181), TORU),
    })
    for label, (words, name) in cases.items():
        expected = prepare(original, words, name)
        expect(f"{label} original limit", struct.unpack_from("<Q", expected, 0x18)[0], ticks(words[3]))
        if label == (SCRIPT, CALL):
            struct.pack_into("<Q", expected, 0x18, ticks(7))
        actual = prepare(edited, words, name)
        expect(f"{label} complete settings", actual == expected, True)


def run(link, files, seconds, *, survival=False):
    config = Race(link, files).replay(1, seconds)

    def timer(cpu, addresses, loaded):
        check_timer(cpu, addresses, loaded, config, seconds, sweep=False, short=False,
                    start_life=70, beta_life=70, armor_life=30, survival=survival)

    check_archive(link, files[race_road.ARCHIVE], first_course=timer)
    outcome = "clear at 70 life" if survival else "timeout at 70 life"
    print(f"{link} OK: crs01 responses, course 1, {seconds} s clock, {outcome}, course 2 timeout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("edited", type=Path)
    parser.add_argument("--melonds", type=Path, help="also drive the selected races in Windows melonDS 1.1")
    parser.add_argument("--expiry", choices=("timeout", "survival"),
                        help="check only the seven-second race after comparing both requests")
    args = parser.parse_args()
    files = pac.nitrofs_files((args.base / ROM).read_bytes())
    expect("unchanged NitroFS", pac.nitrofs_files((args.edited / ROM).read_bytes()) == files, True)
    compare(StoryReplay(args.base, files), StoryReplay(args.edited, files), files)
    print("OK: Toru only, six other race records and six boundary controls unchanged")
    races = [(args.edited, 7)] if args.expiry else [(args.base, 180), (args.edited, 7)]
    survival = args.expiry == "survival"
    for link, seconds in races:
        run(link, files, seconds, survival=survival)
        if args.melonds:
            from check_melonds_race import check

            check(args.melonds, link, link / ROM, 1, seconds=seconds, survival=survival)


if __name__ == "__main__":
    main()
