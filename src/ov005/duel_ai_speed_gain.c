// Compare the current balance with the balance after a proposed gain.
#pragma thumb on

#include "ov005/duel_ai_speed_spell.h"

#include "card_archetype.h"

BOOL DuelAI_GainEnablesSpeedSpell(s32 side, s32 cid, s32 counters, s32 gain, s32 opponent)
{
    if (Archetype_IsSpeedSpell(cid)
        && !DuelAI_HasSpeedSpellCounters(side, cid, counters, opponent)
        && DuelAI_HasSpeedSpellCounters(side, cid, counters + gain, opponent)) {
        return TRUE;
    }
    return FALSE;
}
