#pragma thumb on

#include "ov005/duel_ai_rules.h"

extern s32 func_ov005_023685b0(s32 side, s32 mode, s32 cid, s32 argument, s32 arg4,
                              void *out1, void *out2);

s32 DuelAI_EvaluateEffectMode(const DuelAICandidate *card, s32 mode, const s32 *argument)
{
    s32 value = argument ? *argument : DuelAI_GetEffectArgument(card);
    return func_ov005_023685b0(card->side ^ card->sideXor, mode, card->cid, value, 0, NULL, NULL);
}

s32 DuelAI_CheckEffectMode(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    // The rule parameter selects a mode. Values below six use the default.
    if (param < 6) {
        param = 6;
    }
    return DuelAI_EvaluateEffectMode(card, param, NULL);
}
