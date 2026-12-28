"""Check regression coverage and failure handling without a game image."""

from pathlib import Path

import pytest
import run_regressions as runs


def test_full_matrix():
    jobs = runs.plan("full", "emu")
    assert len(runs.LINKS) == len(set(runs.LINKS)) == 19
    assert len(jobs) == 395
    writes, = [job for job in jobs if job.name == "story_writes"]
    assert writes.links == runs.STORY and "--all-languages" in writes.args
    assert runs.output_error(writes, "\n".join(f"{link} OK (jegfisk)" for link in writes.links))
    assert len({job.args for job in jobs}) == len(jobs)
    assert sum(job.emulator for job in jobs) == 17
    assert jobs[-1].name == "trade"
    for check in (*runs.BATCHED, *runs.SINGLE):
        group = [job for job in jobs if job.name.startswith(check + ".")]
        assert [link for job in group for link in job.links] == list(runs.LINKS)
        if check in runs.LANGUAGES:
            assert all("--all-languages" in job.args for job in group)
    for check in ("replay_start", "replay_expiry", "exchange_return", "rpg_paths"):
        assert {job.links[0] for job in jobs if job.name.startswith(check + ".")} == set(runs.PLAY)
    assert {job.links[0] for job in jobs if job.name.startswith("transition.")} == set(runs.TRANSITIONS)
    assert {job.links[0] for job in jobs if job.name.startswith("maps.")} == set(runs.STORY)


def test_select_and_prioritize():
    full = runs.plan("full", "emu", first="last-turn")
    assert full[0].name == "last-turn"
    assert set(full) == set(runs.plan("cpu", "emu") + runs.plan("melonds", "emu"))
    assert set(runs.plan("smoke", "emu")) < set(full)
    assert runs.plan("full", "emu", ["last-turn"]) == full[:1]
    with pytest.raises(ValueError, match="unknown"):
        runs.plan("cpu", "emu", ["boot"])
    with pytest.raises(ValueError, match="outside"):
        runs.plan("full", "emu", ["tests"], "boot")


def test_missing_artifact(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="missing"):
        runs.preflight(runs.plan("smoke", None), None)


def test_ai_requires_original_target_filter_on_every_link():
    job = next(job for job in runs.cpu_jobs() if job.name == "duel_ai.eur")
    rows = [f"{link} OK: Narumi activates Fossil Dig from slot 4, local side waits, hand searches and signed levels, "
            "Fossil Dig first in both hand orders, both single-spell controls, "
            "Fossil Dig parameter 0 across six deals, ordered deck targets through level 6" for link in job.links]
    assert not runs.output_error(job, "\n".join(rows))
    rows[-1] = rows[-1].replace("level 6", "level 5")
    assert runs.output_error(job, "\n".join(rows))


def test_race_edge_requires_both_placement_checks():
    job = next(job for job in runs.cpu_jobs() if job.name == "race_edge.eur")
    rows = []
    for link in job.links:
        rows.append(f"{link} OK: slot 5 row 35, off-road rejection, row 10 after widening, 42 links")
        rows.extend([f"{link} OK: 81 placement points on roads across six courses"] * 2)
    assert not runs.output_error(job, "\n".join(rows))
    assert runs.output_error(job, "\n".join(rows[:-1]))


def test_last_turn_requires_the_original_order_on_each_link():
    jobs = {job.name: job for job in runs.plan("full", "emu")}
    job = jobs["last-turn"]
    prefix = "melonDS OK: Continue, Records, turns 1-2, Last Turn, active side first, 1000 LP in log"
    marker = "row 0, 1900 vs 1800, YOU LOSE and replay list, 183 free blocks"
    lines = [f"{link} {prefix}, {marker}" for link in runs.PLAY]
    output = "\n".join(lines)
    assert not runs.output_error(job, output)
    assert runs.output_error(job, output.replace("active side", "trap owner", 1))
    assert runs.output_error(job, output.replace(lines[2], lines[1]))
    for name, row, attack, label, free in (("win", 3, 200, "YOU WIN", 182), ("draw", 6, 1800, "Draw", 183)):
        extra = jobs["last-turn-" + name]
        assert extra.args[-2:] == ("--last-turn-row", str(row))
        line = f"{runs.BASE} {prefix}, row {row}, {attack} vs 1800, {label} and replay list, {free} free blocks"
        assert not runs.output_error(extra, line)
        assert runs.output_error(extra, lines[0])
        assert runs.output_error(extra, line.replace(label, "YOU LOSE"))
        assert runs.output_error(extra, line.replace(str(free), "184"))
        assert runs.output_error(extra, line + "\n" + line)
    for name, result, original, edited in (
        ("last_turn", "12 Last Turn records and replays, 10 discards, active side first", "active", "inactive"),
        ("last_turn_battle", ("3 Last Turn battles and replays, 6 then 4 discards, "
                              "Garnet 1900 vs 1800: attacker wins, Ryko loses, Ranshin draws, trap blocked at 1001 LP, "
                              "both target sides and veto"),
         "6 then 4", "4 then 6"),
    ):
        arm = jobs[name + ".eur"]
        line = f"build/eur OK: {result}"
        assert not runs.output_error(arm, line)
        assert runs.output_error(arm, line.replace(original, edited))
        if name == "last_turn_battle":
            assert runs.output_error(arm, line.removesuffix(", both target sides and veto"))


def test_coin_replays_require_both_calls_and_original_effects():
    job, = runs.plan("melonds", "emu", ["fiend-comedian"])
    assert job.links == (runs.BASE,) and "--fiend-comedian" in job.args
    heads = "turns 1-5, Fiend Comedian, heads, banished, deck 32, YOU LOSE and replay list, 182 free blocks"
    tails = "turns 1-5, Fiend Comedian, tails, retained, deck 31, YOU LOSE and replay list, 182 free blocks"
    assert not runs.output_error(job, heads + "\n" + tails)
    for result in (heads, tails, heads + heads, heads + tails.replace("31", "32"), heads.replace("182", "183") + tails):
        assert runs.output_error(job, result)


def test_incomplete_results():
    jobs = {job.name: job for job in runs.plan("full", "emu")}
    traps = jobs["traps.eur"]
    result = ("build/eur OK: Drop Off discard and replay, 4 Fiend Comedian decisions, reserve 0, "
              "both coin faces and choices, 2 five-turn Fiend Comedian replays, banish on match")
    assert not runs.output_error(traps, result)
    assert runs.output_error(traps, result.replace("reserve 0", "reserve 1"))
    assert runs.output_error(traps, result.replace("Drop Off discard and replay, ", ""))
    assert runs.output_error(traps, result.replace("on match", "on miss"))
    assert runs.output_error(traps, result.replace("2 five-turn Fiend Comedian replays, ", ""))
    drop = jobs["drop-off"]
    assert drop.links == runs.PLAY and "--drop-off" in drop.args
    output = "\n".join(f"{link} turns 1-2, Drop Off, six to five cards, YOU WIN and replay list" for link in drop.links)
    assert not runs.output_error(drop, output)
    assert runs.output_error(drop, output.replace("six to five cards", "", 1))
    assert not runs.output_error(jobs["tests"], "12 passed")
    for result in ("", "0 passed", "12 passed, 1 skipped", "SKIPPED module\n12 passed"):
        assert runs.output_error(jobs["tests"], result)
    assert runs.output_error(jobs["boot"], "first save matches\n" * 2)
    assert not runs.output_error(jobs["boot"], "first save matches\n" * 3)
    assert runs.output_error(jobs["story_scenes.eur"], "build/eur OK (e): 49 scenes, 287 pages")
    assert runs.output_error(jobs["race"], "Toru, course 1, rider advanced 16 pixels")
    queues = jobs["link_queue.eur"]
    message = "send fragments, serial reassembly, receive wrap, two control targets, assignment hidden at exact capacity"
    report = "\n".join(f"{link} OK: {message}" for link in queues.links)
    assert not runs.output_error(queues, report)
    assert runs.output_error(queues, report.replace("hidden", "preserved", 1))
    races = jobs["story_race.eur"]
    result = "crs01 courses 1 and 2, no and cancel skip the race, return path preserved"
    assert runs.output_error(races, "\n".join(f"{link} OK: {result}" for link in races.links))
    result += ", 180 s and 7 s displayed and expired"
    assert runs.output_error(races, "\n".join(f"{link} OK: {result}" for link in races.links))
    result += ", row 120 continues, story outcomes 1 and 2"
    assert runs.output_error(races, "\n".join(f"{link} OK: {result}" for link in races.links))
    result += ", variable 79 changed only before victory line 103"
    assert not runs.output_error(races, "\n".join(f"{link} OK: {result}" for link in races.links))
    shop = jobs["shop"]
    assert runs.output_error(shop, "Narumi from car01")
    report = "Narumi from car01, turn 1 after both hands, 9 opposing extra cards, trophy value 1330"
    assert not runs.output_error(shop, report)
    assert runs.output_error(shop, report.replace("9 opposing", "0 opposing"))
    decks = jobs["deck_redirect.eur"]
    result = "6 story deals, row 22 redirected, player and row 23 unchanged"
    assert runs.output_error(decks, "\n".join(f"{link} OK: {result}" for link in decks.links))
    result += ", shop cancellation, full intro, A and touch skips, value 1333 preserves hands"
    report = "\n".join(f"{link} OK: {result}" for link in decks.links)
    assert not runs.output_error(decks, report)
    assert runs.output_error(decks, report.replace("row 23 unchanged", "done", 1))
    batch = jobs["tasks.eur"]
    lines = [f"{Path(link)} OK: done" for link in batch.links]
    assert not runs.output_error(batch, "\n".join(lines))
    assert runs.output_error(batch, "\n".join(lines[1:]))
    assert runs.output_error(batch, "\n".join([*lines, "Traceback (most recent call last)"]))


def test_job_failure_and_fresh_logs(tmp_path):
    good = runs.Job("probe", ("-c", "print('done')"))
    bad = runs.Job("probe", ("-c", "raise SystemExit(7)"))
    assert runs.run([good], 1, 15, tmp_path) == 0
    assert runs.run([bad], 1, 15, tmp_path) == 1
    results = [path.read_text("utf-8") for path in tmp_path.glob("*/results.tsv")]
    assert len(results) == 2
    assert any("exit 7" in result for result in results)


def test_timeout(tmp_path):
    job = runs.Job("slow", ("-c", "import time; time.sleep(20)"))
    _, error = runs.run_job(job, tmp_path, 0.1)
    assert "timeout" in error
