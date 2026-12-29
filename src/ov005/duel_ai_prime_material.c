// Prime Material Dragon and Falcon share the same response rule.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

#define PRIME_MATERIAL_DRAGON 0x1D8F
#define PRIME_MATERIAL_FALCON 0x1FCC
#define DUEL_AI_FALCON_ZONE_CHECK 0

extern DuelAIRuleCallback func_ov005_02315879_unk;

s32 DuelAI_CheckPrimeMaterial(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    s32 side = card->side ^ card->sideXor;
    s32 delta = DuelAI_GetFieldScoreDelta(side);
    BOOL respond = delta < 0;

    if (!respond && delta > 0) {
        return FALSE;
    }
    if (!respond && side == (other->side ^ other->sideXor)) {
        return FALSE;
    }
    if (!respond) {
        respond = func_ov005_02310d3c(card, other, 0);
    }
    if (!respond && (card->cid == PRIME_MATERIAL_DRAGON
                     || (DUEL_AI_FALCON_ZONE_CHECK && card->cid == PRIME_MATERIAL_FALCON))) {
        // The mask uses the physical side even when the score uses the opposite side.
        respond = (DuelAI_GetCandidateFieldMask(other) & (1u << (card->zone + card->side * 16))) != 0;
    }
    if (respond && func_ov005_02315879_unk(card, other, 0)) {
        return TRUE;
    }
    return FALSE;
}
