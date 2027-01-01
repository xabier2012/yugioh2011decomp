// Decide whether an extra Normal Summon warrants an immediate search.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

#include "ov003/duel_field_resolver.h"
#include "ov003/duel_summon_actions.h"
#include "ov005/duel_ai_field_score.h"
#include "ov005/duel_ai_summon.h"

#define CID_CHAIN_SUMMONING 0x1D20
#define AI_EXTRA_SUMMON_MINIMUM 1

#if AI_EXTRA_SUMMON_MINIMUM < 1 || AI_EXTRA_SUMMON_MINIMUM > 511
#error AI_EXTRA_SUMMON_MINIMUM must be between 1 and 511
#endif

BOOL func_ov005_02311188(DuelAICandidate *card, const DuelAICandidate *other, s32 mode);

s32 DuelAI_CheckDoubleSummon(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    if (card->cid != CID_CHAIN_SUMMONING && Duel_HasSlotEffect(card->side, 11, CID_CHAIN_SUMMONING)) {
        return FALSE;
    }

    if (func_ov005_02311188(card, other, 0) && !Duel_CountRemainingNormalSummons(card->side)
        && data_ov003_022c3dd8[card->side].extraSummonValue > AI_EXTRA_SUMMON_MINIMUM - 1) {
#if AI_PREVIEW_DOUBLE_SUMMON
        return DuelAI_PreviewExtraSummon(card->side, card, 0, -1);
#else
        return DuelAI_RunAutoSummonSearch(card->side, NULL, 0, -1);
#endif
    }
    return FALSE;
}
