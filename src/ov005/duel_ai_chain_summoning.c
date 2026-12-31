// Chain Summoning reuses Double Summon's search only on the candidate's turn.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

#include "variables.h"

s32 DuelAI_CheckChainSummoning(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    if (gDuelState.activeSide != card->side) {
        return FALSE;
    }
    return DuelAI_CheckDoubleSummon(card, other, 0);
}
