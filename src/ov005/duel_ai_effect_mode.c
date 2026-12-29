#pragma thumb on

#include "ov005/duel_ai_rules.h"
#include "ov005/duel_ai_effect.h"
#include "ov003/duel_hand_search.h"

// Decline the default Reinforcement rule while Future Fusion is in the same hand.
#define AI_WAIT_FOR_FUTURE_FUSION 0

enum { ZONE_HAND = 11, REINFORCEMENT_OF_THE_ARMY = 5328, FUTURE_FUSION = 6782 };

s32 DuelAI_EvaluateEffectMode(const DuelAICandidate *card, s32 mode, const s32 *argument)
{
    s32 value = argument ? *argument : DuelAI_GetEffectArgument(card);
    return DuelAI_RunEffectCheck(card->side ^ card->sideXor, mode, card->cid, value, 0, NULL, NULL);
}

s32 DuelAI_CheckEffectMode(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    if (AI_WAIT_FOR_FUTURE_FUSION && param == 0 && card->cid == REINFORCEMENT_OF_THE_ARMY &&
        card->zone == ZONE_HAND && Duel_FindHandName(card->side, FUTURE_FUSION) >= 0) {
        param = 39;
    }
    // The rule parameter selects a mode. Values below six use the default.
    if (param < 6) {
        param = 6;
    }
    return DuelAI_EvaluateEffectMode(card, param, NULL);
}
