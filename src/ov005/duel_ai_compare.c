// Compare simulation snapshots. Each caller chooses which improvements count.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

enum {
    NO_GAIN = 1,
    MORE_MONSTERS = 2,
    HIGHER_VALUE = 4,
    LESS_OPPONENT_LP = 8,
    BOTH_LOSE_MONSTERS = 0x10,
    FIELD_ADVANTAGE = 0x20,
    DAMAGE_WITHOUT_FIELD_LOSS = 0x40,
    HIGHER_SCORE = 0x80,
    WIN = 0x100
};

// Use MORE_MONSTERS to give a value gain the same weight as a larger field.
#define AI_VALUE_GAIN_FLAG HIGHER_VALUE

u32 DuelAI_CompareEffectDetails(const DuelAIEffectDetails *next, const DuelAIEffectDetails *best)
{
    s32 score = next->score;
    s32 previous = best->score;
    u32 flags = 0;

    if ((best->ownLP > 0 && next->ownLP <= 0 && next->otherLP > 0) ||
        (best->ownDeck > 0 && next->ownDeck <= 0 && next->otherDeck > 0)) {
        return 0;
    }
    if ((best->otherLP <= 0 && best->ownLP > 0) ||
        (best->otherDeck <= 0 && best->ownDeck > 0)) {
        if (next->otherLP > 0 && next->otherDeck > 0) {
            return 0;
        }
    } else if ((next->otherLP <= 0 && next->ownLP > 0) ||
               (next->otherDeck <= 0 && next->ownDeck > 0)) {
        flags |= WIN;
    }
    if (next->priority) {
        if (!best->priority) {
            flags |= HIGHER_SCORE;
        }
    } else if (best->priority) {
        return 0;
    }
    if (score < previous) {
        return flags;
    }
    if (score > previous) {
        flags |= HIGHER_SCORE;
    }
    if (best->ownGroup && best->otherGroup && !next->ownGroup && next->otherGroup) {
        flags |= FIELD_ADVANTAGE;
    }
    if (!(flags & FIELD_ADVANTAGE) && next->otherCount < best->otherCount) {
        if (next->ownCount >= best->ownCount) {
            flags |= FIELD_ADVANTAGE;
        } else {
            flags |= BOTH_LOSE_MONSTERS;
        }
    }
    if (next->otherLP < best->otherLP) {
        flags |= LESS_OPPONENT_LP;
        if (next->otherCount <= best->otherCount && next->ownCount >= best->ownCount) {
            flags |= DAMAGE_WITHOUT_FIELD_LOSS;
        }
    }
    if (next->value > best->value) {
        flags |= AI_VALUE_GAIN_FLAG;
    }
    if (score > 0 && next->ownCount > best->ownCount && next->otherCount <= best->otherCount) {
        flags |= MORE_MONSTERS;
    }
    if (!flags) {
        flags |= NO_GAIN;
    }
    return flags;
}
