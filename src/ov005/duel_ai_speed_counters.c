// Check available Speed Counters before considering a Speed Spell.
#pragma thumb on

#include "ov005/duel_ai_speed_spell.h"

#include "card_archetype.h"
#include "card_lists.h"

// Set to 1 to keep the last Speed Counter when considering a paid spell.
#define AI_KEEP_SPEED_COUNTER 0
#if AI_KEEP_SPEED_COUNTER != 0 && AI_KEEP_SPEED_COUNTER != 1
#error "Choose 0 or 1 for AI_KEEP_SPEED_COUNTER"
#endif

extern s32 func_ov003_021a3054(s32 side, s32 slot, s32 counter);

BOOL DuelAI_HasSpeedSpellCounters(s32 side, s32 cid, s32 counters, s32 opponent)
{
    s32 cost;

    if (Archetype_IsSpeedSpell(cid)) {
        if (counters > 12) {
            counters = 12;
        }
        if (opponent > 12) {
            opponent = 12;
        }
        if (Card_GetSpeedSpellMinimumCounters(cid) > counters) {
            return FALSE;
        }
        cost = Card_GetSpeedSpellCounterCost(cid);
        if (cost > counters || (AI_KEEP_SPEED_COUNTER && cost > 0 && cost == counters)) {
            return FALSE;
        }
#if AI_KEEP_SPEED_COUNTER
        // Share the opponent lookup so the edited code fits the same space.
        if (cid == 0x0DAF || cid == 0x0DBD) {
            if (opponent < 0) {
                opponent = func_ov003_021a3054(1 - side, 11, 14);
            }
            if (cid == 0x0DAF) {
                return counters - opponent >= 7 || opponent - counters >= 7;
            }
            return opponent <= 5;
        }
#else
        switch (cid) {
        case 0x0DAF: // Gap Storm
            if (opponent < 0) {
                opponent = func_ov003_021a3054(1 - side, 11, 14);
            }
            if (counters - opponent < 7 && opponent - counters < 7) {
                return FALSE;
            }
            break;
        case 0x0DBD: // Accelerator Draw
            if (opponent < 0) {
                opponent = func_ov003_021a3054(1 - side, 11, 14);
            }
            if (opponent > 5) {
                return FALSE;
            }
            break;
        }
#endif
        return TRUE;
    }
    return FALSE;
}
