// Scoring callback for the target search.
#pragma thumb on

#include "ov005/duel_ai_lists.h"
#include "ov005/duel_ai_target.h"

#include "ov003/duel_target_list.h"

#include "card.h"
#include "variables.h"

extern s32 func_ov005_0235ceb0(s32 index, s32 mode, DuelAITargetWork *work, void *scores,
                               s32 *attack, s32 *defense, s32 baseAttack, s32 baseDefense);
extern s32 DuelAI_ScoreMode1(s32 index, s32 mode, DuelAITargetWork *work, void *scores,
                            s32 *attack, s32 *defense);

// A nonnegative result from a mode handler overrides the general comparison.
s32 DuelAI_ScoreTargetStats(s32 index, s32 mode, DuelAITargetWork *work, void *scores, s32 attack, s32 defense)
{
    s32 score = 0;
    s32 side = (s8)work->side;
    s32 cid = DuelAI_GetTargetCid(index);
    s32 zone = Duel_GetTargetZone(index);
    s32 baseAttack = attack;
    s32 baseDefense = defense;

    switch (mode) {
    case 0:
        score = func_ov005_0235ceb0(index, mode, work, scores, &attack, &defense, baseAttack, baseDefense);
        break;
    case 1:
        score = DuelAI_ScoreMode1(index, mode, work, scores, &attack, &defense);
        break;
    }

    if (score < 0) {
        score = attack;
        if (attack < 0) {
            score = defense;
        }
        switch (cid) {
        case 0x1D03: // Gigaplant
            score += 5;
            break;
        case 0x2366: // Queen Angel of Roses
            score += 1;
            break;
        }
        if (mode == 0) {
            if (attack > 0 && work->damageOffset >= 0
                && work->damageOffset + gDuelState.players[(1 - side) & 1].lifePoints <= attack) {
                return score + 400000;
            }
            if (work->genreDamageOffset >= 0
                && work->genreDamageOffset + gDuelState.players[(1 - side) & 1].lifePoints <= attack) {
                // Darklord Edeh Arae uses the row's zone instead of genre bit 16.
                if (cid == 0x2061 ? zone == 14 : Card_HasGenre(cid, 16)) {
                    return score + 400000;
                }
            }
        }
        if (attack > 0 && work->attackThreshold < work->upperThreshold && attack > work->upperThreshold) {
            score += 300000;
        } else if (attack > 0 && attack > work->attackThreshold) {
            score += 200000;
        } else if (attack > 0 && attack == work->attackThreshold) {
            score += 150000;
        } else if (work->referenceStat >= work->attackThreshold) {
            score += 120000;
        } else if (defense >= 0 && DuelAI_IsDefenseCard(cid)) {
            score = defense + 110000;
        } else if (defense >= 0 && defense >= work->attackThreshold) {
            score = defense + 100000;
        }
        if (score < 1) {
            score = 1;
        }
    }
    return score;
}

s32 DuelAI_ScoreTarget(s32 index, s32 mode, DuelAITargetWork *work, void *scores)
{
    s32 attack;
    s32 defense;

    DuelAI_GetTargetStats((s8)work->side, index, mode, &attack, &defense);
    return DuelAI_ScoreTargetStats(index, mode, work, scores, attack, defense);
}
