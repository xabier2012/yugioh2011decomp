// Compare the current field with the score saved before the candidate.
#pragma thumb on

#include "ov005/duel_ai_rules.h"
#include "ov005/duel_ai_field_score.h"

#define DUEL_AI_BREAK_MINUS_ONE_TIES 0

s32 DuelAI_GetFieldScoreDelta(s32 side)
{
    // The base already includes the side stride, so sides[0] is the requested side.
    const DuelAIFieldWork *work =
        (const DuelAIFieldWork *)(data_ov003_0229deac + side * sizeof(DuelAIFieldScores));
    // The primary reader may refresh both pairs. Save its baseline before calling it.
    s32 initial = work->sides[0].initialScore;
    s32 delta = DuelAI_GetFieldScore(side) - initial;

    if (delta == 0 && (initial == -2 || (DUEL_AI_BREAK_MINUS_ONE_TIES && initial == -1))) {
        delta = DuelAI_GetSecondaryFieldScore(side) - work->sides[0].initialSecondaryScore;
    }
    return delta;
}
