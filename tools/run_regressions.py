#!/usr/bin/env python3
"""Run the BYYP regression matrix on stable builds from the repository root.

Use python tools/run_regressions.py --suite full --list to inspect the plan.
See docs/testing.md for prerequisites and the scope of each suite.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from link_layout import PROBES

BASE = "build/eur"
ROM = "yugioh2011_eur.nds"
LINKS = (BASE, f"{BASE}/mod", *(f"{BASE}/{name}" for name in sorted(PROBES)))
PLAY = (BASE, f"{BASE}/shift-ov003", f"{BASE}/shift-handoff")
TRANSITIONS = (*PLAY, f"{BASE}/shift", f"{BASE}/shift-setup", f"{BASE}/shift-transition")
STORY = (BASE, f"{BASE}/shift-ov031", f"{BASE}/shift-handoff")
LANGUAGES = ("story_scenes", "story_credits", "story_maps")
BATCHED = (
    "tasks", "adhoc", "link_queue", "slot2_serial", "save_notices", "format", "duel_notice_exit",
    "duel_notice_link", "story_save", "story_save_menu", "replay_decks", "deck_redirect", "duel_ai", "race_edge",
    "story_race",
)
SINGLE = (
    "traps", "last_turn_battle", "replay_lp", "last_turn", "replay_turns", "replay_actions",
    "duel_cleanup", "story_dispatch", "story_milestones", "story_exit", "reward_exit", *LANGUAGES,
)


@dataclass(frozen=True)
class Job:
    name: str
    args: tuple[str, ...]
    links: tuple[str, ...] = ()
    emulator: bool = False


def cpu_jobs(smoke=False):
    yield Job("tests", ("-m", "pytest", "-q", "-rs", "tools"))
    yield Job("thumb_switches", ("tools/check_thumb_switches.py",))
    if smoke:
        for check in ("story_dispatch", "last_turn"):
            yield Job(f"{check}.eur", (f"tools/check_{check}.py", BASE), (BASE,))
        return

    yield Job("story_writes", ("tools/check_story_writes.py", *STORY, "--all-languages"), STORY)
    for start in range(0, len(LINKS), 4):
        batch = LINKS[start:start + 4]
        for check in BATCHED:
            yield Job(f"{check}.{Path(batch[0]).name}", (f"tools/check_{check}.py", *batch), batch)

    for link in LINKS:
        checks = list(SINGLE)
        if link in TRANSITIONS:
            checks.append("transition")
        if link in PLAY:
            checks.extend(("exchange_return", "replay_start", "replay_expiry", "rpg_paths"))
        else:
            checks.append("exchange_entry")
        for check in checks:
            flags = ("--all-languages",) if check in LANGUAGES else ()
            yield Job(f"{check}.{Path(link).name}", (f"tools/check_{check}.py", link, *flags), (link,))


def emulator_jobs(exe):
    def job(name, check, links, *flags):
        return Job(name, (f"tools/check_melonds_{check}.py", exe, *links, *flags), links, True)

    yield job("shop", "shop", (BASE,))
    yield job("race", "race", (BASE,))
    yield job("delete", "replays", (BASE,))
    yield job("decks", "replays", PLAY, "--decks")
    yield job("turns", "replays", PLAY, "--turns")
    yield job("boot", "boot", (BASE, f"{BASE}/shift", f"{BASE}/shift-setup", PLAY[2]))
    title = ("tools/check_melonds_title.py", exe, *(f"{link}/{ROM}" for link in PLAY), "--select")
    yield Job("title", title, PLAY, True)
    yield job("last-turn", "replays", PLAY, "--last-turn")
    yield job("last-turn-win", "replays", (BASE,), "--last-turn", "--last-turn-row", "3")
    yield job("last-turn-draw", "replays", (BASE,), "--last-turn", "--last-turn-row", "6")
    yield job("fiend-comedian", "replays", (BASE,), "--fiend-comedian")
    yield job("drop-off", "replays", PLAY, "--drop-off")
    for link in STORY:
        yield job(f"maps.{Path(link).name}", "credits", (link,), "--map-changes")
    yield job("credits", "credits", STORY)
    # Leave the timed walk to the save point until CPU load is likely to be lower.
    yield Job("trade", ("tools/check_exchange_entry.py", *PLAY, "--melonds", exe), PLAY, True)


def plan(suite, exe, only=(), first=None):
    jobs = []
    if suite != "melonds":
        jobs.extend(cpu_jobs(suite == "smoke"))
    if suite in ("full", "melonds"):
        jobs.extend(emulator_jobs(exe))
    names = {job.name for job in jobs}
    if len(names) != len(jobs):
        raise ValueError("duplicate job names")
    if only:
        unknown = set(only) - names
        if unknown:
            raise ValueError(f"unknown jobs in {suite}: {sorted(unknown)}")
        jobs = [job for job in jobs if job.name in only]
    if first:
        if first not in {job.name for job in jobs}:
            raise ValueError(f"job {first} is outside this selection")
        jobs.sort(key=lambda job: job.name != first)
    return jobs


def preflight(jobs, exe):
    if any(job.emulator for job in jobs) and (os.name != "nt" or not exe or not Path(exe).is_file()):
        raise ValueError("melonDS checks require Windows and --emulator PATH")
    try:
        import unicorn
    except ImportError as exc:
        raise ValueError("install tools/requirements.txt before running checks") from exc
    if unicorn.__version__ != "2.1.4":
        raise ValueError("expected Unicorn 2.1.4 from tools/requirements.txt")
    inputs = {Path(job.args[0]) for job in jobs if job.args[0] != "-m"}
    for job in jobs:
        for link in job.links:
            inputs.update((Path(link) / ROM, Path(link) / "arm9.o"))
    missing = sorted(path for path in inputs if not path.is_file())
    if missing:
        raise ValueError(f"missing {missing[0]} ({len(missing)} missing inputs), see docs/testing.md")


def output_error(job, output):
    if not output.strip() or "Traceback (most recent call last)" in output:
        return "missing output or traceback"
    if job.name == "tests":
        skipped = re.search(r"\b\d+ skipped\b|^SKIPPED ", output, re.MULTILINE)
        if not re.search(r"\b[1-9]\d* passed\b", output) or skipped:
            return "missing pytest results or skipped tests"
    elif job.emulator:
        battles = {
            "last-turn": "row 0, 1900 vs 1800, YOU LOSE and replay list, 183 free blocks",
            "last-turn-win": "row 3, 200 vs 1800, YOU WIN and replay list, 182 free blocks",
            "last-turn-draw": "row 6, 1800 vs 1800, Draw and replay list, 183 free blocks",
        }
        if job.name in battles:
            prefix = "melonDS OK: Continue, Records, turns 1-2, Last Turn, active side first, 1000 LP in log"
            expected_lines = [f"{link} {prefix}, {battles[job.name]}" for link in job.links]
            lines = [line for line in output.replace("\\", "/").splitlines() if "melonDS OK:" in line]
            if sorted(lines) != sorted(expected_lines):
                return f"unexpected Last Turn playback for {job.name}"
            return None
        markers = {
            "boot": ("first save matches",),
            "title": ("9579 menu pixels", "New Game:"),
            "trade": ("19 routes to black01", "one offer, reward index", "two boots, two field saves"),
            "shop": ("Narumi from car01, turn 1 after both hands, 9 opposing extra cards, trophy value 1330",),
            "race": ("Toru, course 1, rider advanced", "patch pixels left"),
            "delete": ("Guest2 through Guest6",),
            "decks": ("turn 100",),
            "fiend-comedian": (
                "turns 1-5, Fiend Comedian, heads, banished, deck 32, YOU LOSE and replay list, 182 free blocks",
                "turns 1-5, Fiend Comedian, tails, retained, deck 31, YOU LOSE and replay list, 182 free blocks",
            ),
            "drop-off": ("turns 1-2, Drop Off, six to five cards, YOU WIN and replay list",),
            "turns": ("YOU WIN and replay list",),
            "credits": ("pit01, pages", "both logos, automatic save, Continue and dae05"),
            "maps": ("7 views, original backgrounds", "7 views, edited backgrounds and actor paths"),
        }
        check = job.name.split(".")[0]
        expected = {"boot": 3, "decks": 6}.get(check, len(job.links))
        for marker in markers[check]:
            if output.count(marker) != expected:
                return f"expected {expected} results with {marker!r}"
        if check == "maps" and output.count("both logos, automatic save, Continue and dae05") != 2:
            return "missing Continue after map changes"
    elif job.links:
        markers = {
            "story_race": "crs01 courses 1 and 2, no and cancel skip the race, return path preserved, "
                          "180 s and 7 s displayed and expired, row 120 continues, story outcomes 1 and 2, "
                          "variable 79 changed only before victory line 103",
            "race_edge": "slot 5 row 35, off-road rejection, row 10 after widening, 42 links",
            "story_writes": "variable 79 restored from the credits save",
            "duel_ai": "Narumi activates Fossil Dig from slot 4, local side waits, hand searches and signed levels, "
                       "Fossil Dig first in both hand orders, both single-spell controls, "
                       "Fossil Dig parameter 0 across six deals, ordered deck targets through level 6",
            "deck_redirect": "6 story deals, row 22 redirected, player and row 23 unchanged, "
                             "shop cancellation, full intro, A and touch skips, value 1333 preserves hands",
            "link_queue": "send fragments, serial reassembly, receive wrap, two control targets, "
                          "assignment hidden at exact capacity",
            "adhoc": "receive queue wrap", "transition": "50 indices", "duel_cleanup": "3 deletion cases",
            "last_turn": "12 Last Turn records and replays, 10 discards, active side first",
            "last_turn_battle": "3 Last Turn battles and replays, 6 then 4 discards, "
                                "Garnet 1900 vs 1800: attacker wins, Ryko loses, Ranshin draws, trap blocked at 1001 LP, "
                                "both target sides and veto",
            "traps": "Drop Off discard and replay, 4 Fiend Comedian decisions, reserve 0, "
                     "both coin faces and choices, 2 five-turn Fiend Comedian replays, banish on match",
            "replay_lp": "4 LP headers", "replay_turns": "8 list answers", "replay_actions": "18 notice cases",
            "story_scenes": "49 scenes, 287 pages", "story_maps": "42 original and 42 edited map changes",
            "story_credits": "14 exits", "story_dispatch": "177 handlers, one stop, 20 actor positions and angles",
        }
        check = job.name.split(".")[0]
        lines = output.replace("\\", "/").splitlines()
        for link in job.links:
            marker = "literal backgrounds" if job.name.startswith("rpg_paths.") else " OK"
            if not any(line.startswith(link + " ") and marker in line and markers.get(check, "") in line
                       for line in lines):
                return f"missing result for {link}"
            if check == "race_edge" and lines.count(f"{link} OK: 81 placement points on roads across six courses") != 2:
                return f"missing original or edited road placements for {link}"
            if "--all-languages" in job.args and not any(
                line.startswith(link + " OK (jegfisk)") for line in lines
            ):
                return f"incomplete language coverage for {link}"
    return ""


def run_job(job, directory, timeout):
    log = directory / f"{job.name}.log"
    start = time.monotonic()
    with log.open("xb") as stream, subprocess.Popen(
        [sys.executable, "-u", *job.args], stdout=stream, stderr=subprocess.STDOUT,
        env=dict(os.environ, PYTHONUTF8="1"),
    ) as process:
        try:
            status = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # A timed-out Windows driver can leave its private emulator running.
            try:
                if job.emulator and os.name == "nt" and process.poll() is None:
                    taskkill = Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"
                    subprocess.run(
                        [taskkill, "/T", "/F", "/PID", str(process.pid)],
                        check=False, stdout=stream, stderr=subprocess.STDOUT, timeout=15,
                    )
            finally:
                process.kill()
            return time.monotonic() - start, f"timeout after {timeout}s"
    error = f"exit {status}" if status else output_error(job, log.read_text("utf-8", errors="replace"))
    return time.monotonic() - start, error


def run(jobs, workers, timeout, logs=None):
    if logs is not None:
        logs.mkdir(exist_ok=True, parents=True)
    directory = Path(tempfile.mkdtemp(prefix="byyp-regressions-", dir=logs))
    print(f"{len(jobs)} jobs, logs in {directory}", flush=True)
    failed = []
    with (directory / "results.tsv").open("x", encoding="utf-8") as results:
        print("job\tseconds\tresult", file=results)
        with ThreadPoolExecutor(workers) as cpu, ThreadPoolExecutor(1) as emulator:
            pending = {}
            for job in jobs:
                pool = emulator if job.emulator else cpu
                pending[pool.submit(run_job, job, directory, timeout)] = job
            for future in as_completed(pending):
                job = pending[future]
                seconds, error = future.result()
                if error:
                    failed.append(job.name)
                row = f"{job.name}\t{seconds:.1f}\t{error or 'OK'}"
                print(row, file=results, flush=True)
                print(row, flush=True)
    print(f"{len(jobs) - len(failed)}/{len(jobs)} passed", *failed)
    return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("smoke", "cpu", "melonds", "full"), default="smoke")
    parser.add_argument("--emulator", help="path to standalone Windows melonDS 1.1")
    parser.add_argument("--jobs", type=int, default=6, help="CPU workers, plus one serial melonDS worker")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds per job")
    parser.add_argument("--logs", type=Path, help="parent for a fresh log directory (default: system temp)")
    parser.add_argument("--list", action="store_true", help="print jobs without running checks")
    parser.add_argument("--only", action="append", help="select one job by name, repeat to select more")
    parser.add_argument("--first", help="prioritize one job within its worker pool")
    args = parser.parse_args()
    if args.jobs <= 0 or args.timeout <= 0:
        parser.error("--jobs and --timeout must be positive")
    try:
        jobs = plan(args.suite, args.emulator or "melonDS.exe", args.only, args.first)
        if args.list:
            for job in jobs:
                print(job.name, *job.args)
            return 0
        preflight(jobs, args.emulator)
    except ValueError as exc:
        parser.error(str(exc))
    return run(jobs, args.jobs, args.timeout, args.logs)


if __name__ == "__main__":
    sys.exit(main())
