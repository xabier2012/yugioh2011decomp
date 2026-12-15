#!/usr/bin/env python3
"""Compare the first BYYP save written by isolated Windows melonDS 1.1 boots."""

import argparse
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def boot(emulator: Path, link: Path, seconds: int) -> bytes:
    rom = link / "yugioh2011_eur.nds"
    with rom.open("rb") as stream:
        if stream.read(16)[12:] != b"BYYP":
            raise SystemExit(f"{rom} is not BYYP")

    # Start with a new portable configuration and no save for each ROM.
    with tempfile.TemporaryDirectory(prefix="byyp-") as tmp:
        root = Path(tmp)
        exe = root / "melonDS.exe"
        shutil.copyfile(emulator, exe)
        shutil.copyfile(rom, root / "test.nds")
        (root / "melonDS.toml").touch()
        env = dict(
            os.environ,
            APPDATA=tmp,
            LOCALAPPDATA=tmp,
            USERPROFILE=tmp,
            HOME=tmp,
            QT_QPA_PLATFORM="offscreen",
            QT_OPENGL="software",
            SDL_AUDIODRIVER="dummy",
        )
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = subprocess.SW_HIDE
        try:
            result = subprocess.run(
                [exe, "test.nds"],
                check=False,
                cwd=root,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                startupinfo=startup,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=seconds,
            )
        except subprocess.TimeoutExpired as exc:
            # There is no automatic shutdown at the title screen.
            log = exc.stdout or b""
        else:
            raise SystemExit(f"{link} exited early with status {result.returncode}")

        save = root / "test.sav"
        if b"Game is now booting" not in log or not save.is_file():
            raise SystemExit(f"{link} missing boot message or save after {seconds}s")
        data = save.read_bytes()
        if len(data) != 65536 or len(set(data)) <= 1:
            raise SystemExit(f"{link} incomplete or blank save after {seconds}s")
        return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("emulator", type=Path, help="standalone melonDS.exe")
    parser.add_argument("reference", type=Path, help="matching BYYP build directory")
    parser.add_argument(
        "links", type=Path, nargs="+", help="build directories to compare"
    )
    parser.add_argument("--seconds", type=int, default=14, help="boot time per link")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("this test uses the standalone Windows build of melonDS")
    if args.seconds <= 0:
        parser.error("--seconds must be positive")

    reference = boot(args.emulator, args.reference, args.seconds)
    print(
        f"{args.reference} first save SHA-256 {hashlib.sha256(reference).hexdigest()}"
    )
    for link in args.links:
        data = boot(args.emulator, link, args.seconds)
        if data != reference:
            offset = next(i for i, value in enumerate(data) if value != reference[i])
            raise SystemExit(f"{link} first save differs at {offset:#x}")
        print(f"{link} first save matches ({len(data)} bytes)")


if __name__ == "__main__":
    main()
