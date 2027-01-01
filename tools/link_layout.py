#!/usr/bin/env python3
"""Prepare the CodeWarrior layout for the regular link, a mod or a shift test.

Run by tools/configure.py through Ninja. The original dsd LCF and configuration
are inputs only. All variant paths are relative to the generated configuration.
"""

import argparse
import os
import re
from pathlib import Path


def replace_once(text: str, marker: str, replacement: str) -> str:
    if text.count(marker) != 1:
        raise ValueError(f"Expected one {marker!r} in the dsd layout")
    return text.replace(marker, replacement)


# Each probe preserves 32-byte alignment. Use section symbols in overlays
# without compiled units so the probes survive changes to dsd gap numbering.
PROBES = {
    "shift": [
        ("deck_list.o(.text)", 64),
        ("card_lists.o(.rodata)", 32),
        ("deck_list.o(.bss)", 32),
        ("func_ov001_02141708.o(.text)", 64),
    ],
    "shift-ov003": [("OV003_RODATA_START = .;", 64)],
    "shift-ov005": [("OV005_TEXT_START = .;", 64)],
    "shift-ov047": [("OV047_TEXT_START = .;", 64)],
    "shift-ov049": [("OV049_RODATA_START = .;", 64)],
    "shift-shared": [("OV047_TEXT_START = .;", 64), ("OV049_RODATA_START = .;", 128)],
    "shift-ov000": [("OV000_TEXT_START = .;", 32)],
    "shift-ov002": [("OV002_TEXT_START = .;", 64)],
    "shift-ov006": [("OV006_TEXT_START = .;", 96)],
    "shift-ov016": [("OV016_TEXT_START = .;", 128)],
    "shift-ov028": [("OV028_TEXT_START = .;", 192)],
    "shift-ov031": [("OV031_TEXT_START = .;", 224)],
    "shift-ov035": [("OV035_TEXT_START = .;", 256)],
    "shift-setup": [("OV013_TEXT_START = .;", 64), ("OV018_TEXT_START = .;", 160)],
    "shift-transition": [
        ("OV000_TEXT_START = .;", 32),
        ("OV002_TEXT_START = .;", 64),
        ("OV016_TEXT_START = .;", 128),
        ("OV028_TEXT_START = .;", 192),
    ],
}
PROBES["shift-handoff"] = PROBES["shift-transition"] + PROBES["shift-ov006"] + PROBES["shift-ov031"]
PROBES["shift-menu"] = [
    ("OV018_TEXT_START = .;", 96),
    *PROBES["shift-ov028"],
    *PROBES["shift-ov031"],
    *PROBES["shift-ov035"],
]


def link_layout(script: str, shift: str | None) -> str:
    # mwldarm evaluates ADDR(SPACE) as zero before allocating the AFTER region.
    # Take the location counter in that region once all overlays have been laid out.
    script = replace_once(script, "    __CODE_HI = ADDR(SPACE);\n", "")
    body, end, trailing = script.rpartition("}")
    if not end or trailing.strip() or "SPACE : ORIGIN = AFTER(" not in body:
        raise ValueError("Missing final SPACE region in dsd layout")
    script = body.rstrip() + """

    .space : {
        __CODE_HI = .;
    } > SPACE
}
"""

    if shift:
        for marker, size in PROBES[shift]:
            line = f"        {marker}\n"
            script = replace_once(script, line, f"{line}        . = . + {size};\n")
    return script


# Only these units have been checked for external entries, incoming calls
# and fallthrough. Keep other code in place until the remaining calls
# across these units have relocations. This applies only to mod links.
MOVABLE_TEXT = {
    "duel_effect_remove.o": ("OV003", 0x170),
    "duel_effect_register.o": ("OV003", 0x12C),
    "duel_apply_slot_effect.o": ("OV003", 0x70),
    "duel_effect_links.o": ("OV003", 0xA0),
    "duel_move_effects.o": ("OV003", 0x88),
    "duel_zone_filter.o": ("OV003", 0x3C),
    "duel_zone_check.o": ("OV003", 0x40),
    "duel_race_resolver.o": ("OV003", 0x488),
    "duel_field_race.o": ("OV003", 0xD0),
    "duel_attribute_resolver.o": ("OV003", 0x45C),
    "duel_field_effect_monster.o": ("OV003", 0xB4),
    "duel_gemini_summon.o": ("OV003", 0x140),
    "duel_field_attribute.o": ("OV003", 0x100),
    "duel_slot_effect.o": ("OV003", 0x78),
    "duel_field_transfer.o": ("OV003", 0x5C),
    "duel_target_transfer.o": ("OV003", 0x98),
    "duel_hand_markers.o": ("OV003", 0x280),
    "duel_hand_return.o": ("OV003", 0x4C),
    "duel_field_targets.o": ("OV003", 0x30),
    "duel_destruction.o": ("OV003", 0xB0),
    "duel_destruction_callbacks.o": ("OV003", 0x18),
    "duel_choice_queue.o": ("OV003", 0x10C),
    "duel_choice_effect.o": ("OV003", 0x94),
    "duel_sanctity_check.o": ("OV003", 0xB4),
    "duel_designator_check.o": ("OV003", 0x20),
    "duel_draw_count.o": ("OV003", 0x2B4),
    "duel_draw_check.o": ("OV003", 0x1C),
    "duel_draw_discard.o": ("OV003", 0x170),
    "duel_stat_effects.o": ("OV003", 0x1D8),
    "duel_hand_request.o": ("OV003", 0x58),
    "duel_hand_visibility.o": ("OV003", 0x14C),
    "duel_effect_choice.o": ("OV003", 0x40),
    "duel_field_target.o": ("OV003", 0xD0),
    "duel_effect_target.o": ("OV003", 0xFC),
    "duel_effect_race.o": ("OV003", 0x90),
    "duel_labeled_option.o": ("OV003", 0xC0),
    "duel_effect_attribute.o": ("OV003", 0xD4),
    "duel_oath.o": ("OV003", 0xA0),
    "duel_dreadmaster.o": ("OV003", 0x104),
    "duel_target_reaction.o": ("OV003", 0x68),
    "duel_race_request.o": ("OV003", 0x10),
    "duel_ai_battle_result.o": ("OV005", 0x1FC),
    "duel_ai_field_cid.o": ("OV005", 0x1BC),
    "duel_ai_field_changes.o": ("OV005", 0xFC),
    "duel_ai_field_visibility.o": ("OV005", 0x48),
    "duel_ai_battle_cache.o": ("OV005", 0xDC),
    "duel_ai_battle_status.o": ("OV005", 0x30),
    "duel_ai_battle_preview.o": ("OV005", 0x9C),
    "duel_ai_attack_ties.o": ("OV005", 0x8C),
    "duel_ai_attack_compare.o": ("OV005", 0x604),
    "duel_ai_attack_search.o": ("OV005", 0x78),
    "duel_ai_attack_order.o": ("OV005", 0x410),
    "duel_ai_attack_plan.o": ("OV005", 0x354),
    "duel_ai_attacker.o": ("OV005", 0x28),
    "duel_ai_effect_mode.o": ("OV005", 0x40),
    "duel_ai_prime_material.o": ("OV005", 0x90),
    "duel_ai_race_preferences.o": ("OV005", 0x474),
    "duel_ai_selection.o": ("OV005", 0x1F4),
    "duel_ai_effect_targets.o": ("OV005", 0x1D4),
    "duel_ai_field_score.o": ("OV005", 0x60),
    "duel_ai_field_delta.o": ("OV005", 0x38),
    "duel_ai_battle_mask.o": ("OV005", 0x17C),
    "duel_ai_field_preview.o": ("OV005", 0x84),
    "duel_ai_attack_targets.o": ("OV005", 0x8C),
    "duel_ai_hidden_stats.o": ("OV005", 0x180),
    "duel_ai_candidate_mask.o": ("OV005", 0x38),
    "duel_ai_field_refresh.o": ("OV005", 0x1C0),
    "duel_ai_ominous.o": ("OV005", 0x18),
    "duel_ai_alien.o": ("OV005", 0xEC),
    "duel_ai_effect_option.o": ("OV005", 0x48),
    "duel_ai_preliminary.o": ("OV005", 0x370),
    "duel_ai_declaration.o": ("OV005", 0xD4),
    "duel_ai_race_rank.o": ("OV005", 0x1AC),
    "duel_ai_attribute_rank.o": ("OV005", 0xCC),
    "duel_ai_hand_guess.o": ("OV005", 0xD8),
    "peer_confirm.o": ("OV006", 0x220),
    "peer_reward_dialog.o": ("OV006", 0x20),
    "dialog_input.o": ("OV006", 0x3C4),
    "card_list_view.o": ("OV008", 0x11C),
    "card_list_settings.o": ("OV008", 0x170),
    "card_list_build.o": ("OV008", 0x330),
    "card_list_filter.o": ("OV008", 0x2D4),
    "card_list_sort.o": ("OV008", 0x26C),
    "card_list_match.o": ("OV008", 0x378),
    "card_list_touch.o": ("OV008", 0x4C),
    "trade_rewards.o": ("OV008", 0x2C),
    "password_dialog.o": ("OV011", 0x148),
    "password_message.o": ("OV011", 0x8E0),
    "password_access.o": ("OV011", 0xD8),
    "race_start.o": ("OV029", 0xF4),
    "race_input.o": ("OV029", 0x8C),
}


def move_resized_text(script: str, name: str, size: int) -> str:
    """Place a resized, independently callable unit at the end of its module's code."""
    module, original = MOVABLE_TEXT[name]
    if size == original:
        return script
    if not size:
        raise ValueError(f"Missing code in {name}")
    start = f"        {module}_TEXT_START = .;\n"
    end = f"        {module}_TEXT_END = .;\n"
    before, body = script.split(start)
    body, after = body.split(end)
    selector = f"        {name}(.text)\n"
    body = replace_once(body, selector, f"        . = . + {original};\n")
    return before + start + body + selector + "        . = ALIGN(4);\n" + end + after


def text_span(sizes) -> int:
    """MWLD aligns each Thumb function in these units to a four-byte boundary."""
    return sum((size + 3) & ~3 for size in sizes)


def include_new_sections(script: str, objects: Path) -> str:
    """Keep new globals in the same module as the compiled code that owns them."""
    from elftools.elf.elffile import ELFFile

    additions = {}
    selectors = {line.strip() for line in script.splitlines()}
    for line in objects.read_text(encoding="utf-8").splitlines():
        path = Path(line.strip('"').replace("\\", "/"))
        if "delinks" in path.parts:
            continue
        with path.open("rb") as stream:
            elf = ELFFile(stream)
            if path.name in MOVABLE_TEXT:
                size = text_span(s.data_size for s in elf.iter_sections() if s.name == ".text")
                script = move_resized_text(script, path.name, size)
            for section in elf.iter_sections():
                if section.name not in (".rodata", ".data", ".bss") or not section.data_size:
                    continue
                selector = f"{path.name}({section.name})"
                if selector in selectors:
                    continue
                # The LCF is authoritative even when a module directory is renamed.
                offset = script.index(f"        {path.name}(.text)\n")
                module = re.findall(r"(\w+)_TEXT_START = \.;", script[:offset])[-1]
                key = f"{module}_{section.name[1:].upper()}_END"
                additions.setdefault(key, []).append(selector)
    for key, entries in additions.items():
        # Insert before the final alignment, preserving all original object order.
        end = script.index(f"{key} = .;")
        offset = script.rindex("        . = ALIGN(", 0, end)
        script = script[:offset] + "".join(f"        {s}\n" for s in entries) + script[offset:]
    return script


def variant_config(source: Path, output: Path) -> None:
    """Share the extraction and the checked-in module descriptions, isolate all outputs."""
    def rebase(match: re.Match) -> str:
        prefix, key, value = match.groups()
        if key == "build_path":
            value = "."
        elif key == "delinks_path":
            value = "delinks"
        elif key == "object":
            value = f"build/{Path(value).name}"
        else:
            value = Path(os.path.relpath(source.parent / value, output.parent)).as_posix()
        return prefix + value

    keys = "build_path|delinks_path|object|rom_config|delinks|symbols|relocations"
    pattern = rf"^([ ]*({keys}): )(.+)$"
    config = re.sub(pattern, rebase, source.read_text(encoding="utf-8"), flags=re.MULTILINE)
    if "build_path: .\n" not in config or "object: build/arm9.bin\n" not in config:
        raise ValueError("Unexpected dsd configuration layout")
    output.write_text(config, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lcf", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--config", type=Path, help="generate an isolated variant from this config")
    parser.add_argument("--shift", choices=PROBES, nargs="?", const="shift")
    parser.add_argument("--objects", type=Path, help="lay out resized code and new data in a mod link")
    parser.add_argument("--course5-pitch", action="store_true", help="redirect the course 5 pitch call in a mod")
    args = parser.parse_args()
    script = link_layout(args.lcf.read_text(encoding="utf-8"), args.shift)
    if args.objects:
        script = include_new_sections(script, args.objects)
    if args.course5_pitch:
        if not args.objects or args.shift:
            parser.error("--course5-pitch requires a mod object list")
        from course5_pitch import pitch_layout

        script = pitch_layout(script, args.objects, args.output.parent)
    if args.config:
        variant_config(args.config, args.output.with_name("config.yaml"))
    args.output.write_text(script, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
