// Estimate a hidden monster's battle stats from the AI's current perspective.
#pragma thumb on

#include "ov005/duel_ai_field_score.h"

#include "functions.h"

// Use the full participant ID from deck_participants.inc. Zero disables the cap.
// A smaller mode predicts higher stats. Keep any more cautious in-game choice.
#define DUEL_AI_ESTIMATE_PARTICIPANT 0
#define DUEL_AI_ESTIMATE_MODE_CAP 1

#if DUEL_AI_ESTIMATE_PARTICIPANT < 0 || DUEL_AI_ESTIMATE_PARTICIPANT > 0x7FFFFFFF
#error The estimate participant must be a nonnegative signed ID
#endif

#if DUEL_AI_ESTIMATE_MODE_CAP < 0 || DUEL_AI_ESTIMATE_MODE_CAP > 3
#error The estimate mode cap must be between 0 and 3
#endif

// Apply independent margins after the shared level and percentage adjustments.
#define DUEL_AI_HIDDEN_ATK_BONUS 0
#define DUEL_AI_HIDDEN_DEF_BONUS 0

#if DUEL_AI_HIDDEN_ATK_BONUS < 0 || DUEL_AI_HIDDEN_ATK_BONUS > 3000 \
    || DUEL_AI_HIDDEN_DEF_BONUS < 0 || DUEL_AI_HIDDEN_DEF_BONUS > 3000
#error Hidden battle bonuses must be between 0 and 3000
#endif

extern s32 data_ov003_0229912c[];

__declspec(noinline) s32 DuelAI_GetLevelEstimate(s32 level)
{
    s32 estimate = 0;
    s32 side = *(s16 *)data_ov003_0229deac;
    s32 mode = data_ov003_022c3dd8[side].estimateMode;

#if DUEL_AI_ESTIMATE_PARTICIPANT
    if (side == 1 && gDuelSetup.mode == 0 && !gDuelSetup.fourPlayers && gDuelSetup.playerSlot == 0
        && gDuelSetup.participantIds[0] == 0 && gDuelSetup.deckParticipants[1] == DUEL_AI_ESTIMATE_PARTICIPANT
        && mode > DUEL_AI_ESTIMATE_MODE_CAP) {
        mode = DUEL_AI_ESTIMATE_MODE_CAP;
    }
#endif
    switch (mode) {
    case 3:
        if (level <= 4) {
            estimate = 1300;
        } else if (level <= 6) {
            estimate = 2000;
        } else {
            estimate = 2400;
        }
        break;
    case 2:
        if (level <= 4) {
            estimate = 1600;
        } else if (level <= 6) {
            estimate = 2200;
        } else {
            estimate = 2600;
        }
        break;
    case 1:
        if (level <= 4) {
            estimate = 1800;
        } else if (level <= 6) {
            estimate = 2400;
        } else {
            estimate = 2800;
        }
        break;
    case 0:
        if (level <= 4) {
            estimate = 2000;
        } else if (level <= 6) {
            estimate = 2600;
        } else {
            estimate = 3000;
        }
        break;
    }
    return estimate;
}

__declspec(noinline) s32 DuelAI_AdjustEstimate(s32 base, s32 positiveStep, s32 positiveDelta, s32 negativeStep,
                                            s32 negativeDelta)
{
    s32 change = 0;
    s32 percent = data_ov003_0229912c[*(s16 *)data_ov003_0229deac];

    if (percent > 0) {
        if (percent >= 100) {
            percent = 100;
        }
        change = positiveDelta * percent / 100;
        if (change > 0) {
            change -= change % positiveStep;
        } else {
            change += -change % positiveStep;
        }
    } else if (percent < 0) {
        if (percent <= -100) {
            percent = -100;
        }
        change = negativeDelta * percent / -100;
        if (change > 0) {
            change -= change % negativeStep;
        } else {
            change += -change % negativeStep;
        }
    }
    return base + change;
}

__declspec(noinline) s32 DuelAI_EstimateMonsterStat(s32 level)
{
    s32 estimate = DuelAI_GetLevelEstimate(level);

    return DuelAI_AdjustEstimate(estimate, 100, -estimate, 100, 1000);
}

s32 DuelAI_EstimateHiddenAttack(s32 side, s32 level)
{
    return DuelAI_EstimateMonsterStat(level) + DUEL_AI_HIDDEN_ATK_BONUS;
}

s32 DuelAI_EstimateHiddenDefense(s32 side, s32 level)
{
    s32 defense = DuelAI_EstimateMonsterStat(level);

    // CID 0x0E30 has no entry in the European card name table.
    if (Duel_CountActiveFieldCopies(side, 0x0E30, -1)) {
        defense *= 2;
    }
    return defense + DUEL_AI_HIDDEN_DEF_BONUS;
}

s32 DuelAI_AdjustBattleThreshold(s32 value)
{
    return DuelAI_AdjustEstimate(value, 100, 1000, 100, -800);
}
