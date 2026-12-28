// Scoring callback for the target search.
#pragma thumb on

#include "ov005/duel_ai_target.h"

extern s32 DuelAI_ScoreTargetStats(s32 index, s32 mode, DuelAITargetWork *work, void *scores, s32 attack, s32 defense);

s32 DuelAI_ScoreTarget(s32 index, s32 mode, DuelAITargetWork *work, void *scores)
{
    s32 attack;
    s32 defense;

    DuelAI_GetTargetStats((s8)work->side, index, mode, &attack, &defense);
    return DuelAI_ScoreTargetStats(index, mode, work, scores, attack, defense);
}
