// Main-rule predicates. A zero parameter still requires one choice.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

extern s32 DuelAI_GetEffectArgument(const DuelAICandidate *card);
extern s32 DuelAI_CountEffectTargets(s32 side, s32 cid, s32 argument);
extern s32 DuelAI_CountEffectOptions(s32 side, s32 cid);

s32 DuelAI_HasEnoughEffectTargets(DuelAICandidate *card, const DuelAICandidate *other, u16 param) {
    if (param == 0) {
        param = 1;
    }
    if (DuelAI_CountEffectTargets(card->side ^ card->sideXor, card->cid, DuelAI_GetEffectArgument(card)) >= param) {
        return TRUE;
    }
    return FALSE;
}

s32 DuelAI_HasEnoughEffectOptions(DuelAICandidate *card, const DuelAICandidate *other, u16 param) {
    if (param == 0) {
        param = 1;
    }
    if (DuelAI_CountEffectOptions(card->side ^ card->sideXor, card->cid) >= param) {
        return TRUE;
    }
    return FALSE;
}
