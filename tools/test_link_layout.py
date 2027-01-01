"""Check mod-only placement of independent overlay routines."""

import pytest
from link_layout import MOVABLE_TEXT, move_resized_text, text_span

LAYOUT = """        OV003_TEXT_START = .;
        duel_effect_remove.o(.text)
        duel_effect_register.o(.text)
        duel_effect_links.o(.text)
        duel_move_effects.o(.text)
        duel_zone_filter.o(.text)
        duel_zone_check.o(.text)
        duel_apply_slot_effect.o(.text)
        duel_race_resolver.o(.text)
        duel_field_race.o(.text)
        duel_attribute_resolver.o(.text)
        duel_field_effect_monster.o(.text)
        duel_gemini_summon.o(.text)
        duel_field_attribute.o(.text)
        duel_slot_effect.o(.text)
        duel_field_transfer.o(.text)
        duel_target_transfer.o(.text)
        duel_hand_markers.o(.text)
        duel_hand_return.o(.text)
        duel_field_targets.o(.text)
        duel_destruction.o(.text)
        duel_destruction_callbacks.o(.text)
        duel_choice_queue.o(.text)
        duel_choice_effect.o(.text)
        duel_sanctity_check.o(.text)
        duel_designator_check.o(.text)
        duel_draw_count.o(.text)
        duel_draw_check.o(.text)
        duel_draw_discard.o(.text)
        duel_stat_effects.o(.text)
        duel_hand_request.o(.text)
        duel_hand_visibility.o(.text)
        duel_effect_choice.o(.text)
        duel_field_target.o(.text)
        duel_effect_target.o(.text)
        duel_effect_race.o(.text)
        duel_labeled_option.o(.text)
        duel_effect_attribute.o(.text)
        duel_oath.o(.text)
        duel_dreadmaster.o(.text)
        duel_target_reaction.o(.text)
        duel_race_request.o(.text)
        original.o(.text)
        . = ALIGN(4);
        OV003_TEXT_END = .;
        OV003_RODATA_START = .;
        OV005_TEXT_START = .;
        duel_ai_battle_result.o(.text)
        duel_ai_field_cid.o(.text)
        duel_ai_field_changes.o(.text)
        duel_ai_field_visibility.o(.text)
        duel_ai_battle_cache.o(.text)
        duel_ai_battle_status.o(.text)
        duel_ai_battle_preview.o(.text)
        duel_ai_attack_ties.o(.text)
        duel_ai_attack_compare.o(.text)
        duel_ai_attack_search.o(.text)
        duel_ai_attack_order.o(.text)
        duel_ai_attack_plan.o(.text)
        duel_ai_attacker.o(.text)
        duel_ai_effect_mode.o(.text)
        duel_ai_prime_material.o(.text)
        duel_ai_race_preferences.o(.text)
        duel_ai_selection.o(.text)
        duel_ai_effect_targets.o(.text)
        duel_ai_field_score.o(.text)
        duel_ai_field_delta.o(.text)
        duel_ai_battle_mask.o(.text)
        duel_ai_field_preview.o(.text)
        duel_ai_attack_targets.o(.text)
        duel_ai_hidden_stats.o(.text)
        duel_ai_candidate_mask.o(.text)
        duel_ai_field_refresh.o(.text)
        duel_ai_ominous.o(.text)
        duel_ai_alien.o(.text)
        duel_ai_effect_option.o(.text)
        duel_ai_preliminary.o(.text)
        duel_ai_declaration.o(.text)
        duel_ai_race_rank.o(.text)
        duel_ai_attribute_rank.o(.text)
        duel_ai_hand_guess.o(.text)
        ai.o(.text)
        . = ALIGN(4);
        OV005_TEXT_END = .;
        OV006_TEXT_START = .;
        peer_confirm.o(.text)
        peer_reward_dialog.o(.text)
        dialog_input.o(.text)
        peer.o(.text)
        . = ALIGN(4);
        OV006_TEXT_END = .;
        OV008_TEXT_START = .;
        card_list_view.o(.text)
        card_list_settings.o(.text)
        card_list_build.o(.text)
        card_list_filter.o(.text)
        card_list_sort.o(.text)
        card_list_match.o(.text)
        card_list_touch.o(.text)
        trade_rewards.o(.text)
        menu.o(.text)
        . = ALIGN(4);
        OV008_TEXT_END = .;
        OV011_TEXT_START = .;
        password_dialog.o(.text)
        password_message.o(.text)
        password_access.o(.text)
        keypad.o(.text)
        . = ALIGN(4);
        OV011_TEXT_END = .;
        OV029_TEXT_START = .;
        race_start.o(.text)
        race_input.o(.text)
        race.o(.text)
        . = ALIGN(4);
        OV029_TEXT_END = .;
"""


ANCHORS = {
    "OV003": "original.o", "OV005": "ai.o", "OV006": "peer.o",
    "OV008": "menu.o", "OV011": "keypad.o", "OV029": "race.o",
}


@pytest.mark.parametrize("name", MOVABLE_TEXT)
def test_resized_overlay_text(name):
    module, size = MOVABLE_TEXT[name]
    anchor = ANCHORS[module]
    assert move_resized_text(LAYOUT, name, size) == LAYOUT
    selector = f"{name}(.text)"
    for change in (-4, 24):
        linked = move_resized_text(LAYOUT, name, size + change)
        assert linked.count(selector) == 1
        body = linked.split(f"{module}_TEXT_START")[1].split(f"{module}_TEXT_END")[0]
        assert body.index(f". = . + {size};") < body.index(anchor) < body.index(selector)
    with pytest.raises(ValueError):
        move_resized_text(LAYOUT, name, 0)
    with pytest.raises(ValueError):
        move_resized_text(LAYOUT.replace(selector, "other.o(.text)"), name, size + 4)


def test_choice_queue_alignment():
    name = "duel_choice_queue.o"
    assert text_span([10, 192, 62]) == MOVABLE_TEXT[name][1] == 268
    assert move_resized_text(LAYOUT, name, text_span([10, 192, 62])) == LAYOUT
    assert move_resized_text(LAYOUT, name, text_span([14, 192, 62])) != LAYOUT


def test_combined_growth_preserves_code_order():
    linked = LAYOUT
    for name, (_, size) in MOVABLE_TEXT.items():
        linked = move_resized_text(linked, name, size + 16)
    for module, anchor in ANCHORS.items():
        body = linked.split(f"{module}_TEXT_START")[1].split(f"{module}_TEXT_END")[0]
        before, after = body.split(f"{anchor}(.text)")
        names = [name for name, (owner, _) in MOVABLE_TEXT.items() if owner == module]
        assert before.count(". = . +") == len(names)
        assert [line.strip() for line in after.splitlines() if ".o(" in line] == [
            f"{name}(.text)" for name in names
        ]
