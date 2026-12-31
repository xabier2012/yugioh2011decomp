"""Verify the player direction across activity returns and consecutive story saves."""

import argparse
import struct
from contextlib import ExitStack
from pathlib import Path

from check_display_cells import expect
from check_rpg_paths import Replay
from check_story_dp import DUEL_POINTS
from check_story_save import LOCK, STORY_SIZE, StorySave
from check_story_save_menu import restore_actors, seed_actors, watch_save


def resume(save, events, live, facing):
    """Check all actors and four matrices, then undo the stale-coordinate probe."""
    restore_actors(save, live, events, 0, player_facing=facing)
    player = save.addr["data_ov031_021bd348"]
    save.cpu.mem_write(player, bytes(live[0x390:0x394]))
    # A pending movement target must not replace the live position during capture.
    save.cpu.mem_write(player + 0x100, b"\xA5" * 12)


def manual_save(save, events, live, step):
    """Call the field's save handler and read the alternating copy back."""
    events.clear()
    before = save.backup.copy()
    save.call("func_ov031_021644d8", thumb=False)
    expect("save sequence", events, [
        "func_ov031_021644d8", ("Save_SetVariable", 1, 1, 0),
        "Save_CommitStory", ("Save_SetVariable", 1, 0, 4),
    ])
    after = save.cpu.mem_read(save.story, STORY_SIZE)
    expect("saved positions, angles and variables", after[4:-4] == live[4:-4], True)
    saved = after.copy()
    struct.pack_into("<H", saved, 0x26, 1)
    save.check_commit(step, 100, before, saved_story=saved)
    save.cpu.mem_write(save.story, bytes(STORY_SIZE))
    save.load_copy((step + 1) & 1, 100, False)
    expect("reloaded story", save.cpu.mem_read(save.story, STORY_SIZE) == saved, True)
    return after


def exercise(link, path, mode, facing):
    with ExitStack() as hooks:
        save = StorySave(Replay(link), hooks)
        save.store(save.addr["gSaveLockId"], LOCK)
        save.call("Save_ResetDirectory")
        save.store(save.profile + DUEL_POINTS, 100)
        save.cpu.mem_write(save.story + 4, (path + b"\0").ljust(32, b"\xA5"))
        live = seed_actors(save, save.cpu.mem_read(save.story, STORY_SIZE))
        # A nonzero starting angle distinguishes a fixed direction from a relative turn.
        save.cpu.mem_write(save.addr["data_ov031_021bd348"] + 12, b"\x0F\xC0")
        live[0x480:0x482] = b"\x0F\xC0"
        events = watch_save(save, hooks)
        if mode == 1:
            live = manual_save(save, events, live, 0)
        else:
            save.call("Story_SaveActorPositions", mode, thumb=False)
            expect("activity capture", events, [("Save_SetVariable", 1, mode, 0)])
            expect("activity transfers", save.transfers, [])
        resume(save, events, live, facing)
        if mode == 1:
            if facing is not None:
                struct.pack_into("<H", live, 0x480, facing << 14)
            live = manual_save(save, events, live, 1)
            resume(save, events, live, facing)
        angle = struct.unpack_from("<H", live, 0x480)[0]
        print(f"{path.decode()} mode {mode}: {angle:#06x}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("link", type=Path)
    parser.add_argument("--bik01-facing", type=int, choices=range(4),
                        help="absolute quarter turn for actor 0 on manual resume in bik01")
    args = parser.parse_args()
    exercise(args.link, b"data/bik01.ws", 1, args.bik01_facing)
    for mode in (2, 3):
        exercise(args.link, b"data/bik01.ws", mode, None)
    for path in (b"data/bik02.ws", b"data/bik01.ws.bak"):
        exercise(args.link, path, 1, None)
    print(f"{args.link} OK: three double saves and two activity returns")


if __name__ == "__main__":
    main()
