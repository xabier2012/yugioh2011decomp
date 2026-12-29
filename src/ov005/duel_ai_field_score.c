// The AI keeps two signed evaluations for each side of the field.
#pragma thumb on

#include "ov005/duel_ai_rules.h"
#include "ov005/duel_ai_field_score.h"

s32 DuelAI_GetFieldScore(s32 side)
{
    if (!func_ov003_0226969c(FIELD_SCORES_SKIP_REFRESH)) {
        DuelAI_RefreshFieldScores(FALSE);
    }
    return FIELD_WORK->sides[side].score;
}

s32 DuelAI_GetSecondaryFieldScore(s32 side)
{
    if (!func_ov003_0226969c(FIELD_SCORES_SKIP_REFRESH)) {
        DuelAI_RefreshFieldScores(FALSE);
    }
    return FIELD_WORK->sides[side].secondaryScore;
}
