#pragma thumb on

#include "ov005/duel_ai_battle.h"
#include "ov005/duel_ai_field_score.h"

// Count a direct attack with no predicted damage without modifying the prediction.
#define DUEL_AI_ACCEPT_ZERO_DIRECT 0

u32 DuelAI_GetBattleTargetMask(s32 side, s32 attacker, s32 target, u32 *rejected, BOOL cached)
{
    u32 exclude = 0;
    u32 targets = 0;

    // The cache uses one bit per pair. The return value uses one bit per target.
    if (cached && func_ov003_0226969c(FIELD_SCORES_READY)) {
        u32 bit = 1u << (target + attacker * 6);
        if (FIELD_WORK->sides[side].rejectedAttacks & bit) {
            exclude |= bit;
        }
        if (FIELD_WORK->sides[side].acceptedAttacks & bit) {
            targets |= 1u << target;
        }
    } else {
        DuelAIBattleResult storage = {0};
        DuelAIBattleResult *result = &storage;
        BOOL skip;

        DuelAI_PreviewBattle(side, attacker, target, result);
        if (!DuelAI_GetBattleStatus(result, side) && !(result->zones & (0xFFFu << (side * 16)))) {
            s32 i;

            for (i = 0; i <= 4; i++) {
                if (result->zones & (1u << (i + (1 - side) * 16))) {
                    targets |= 1u << i;
                }
            }
            if (!(targets & (1u << target)) && result->sides[1 - side].damage > result->sides[side].damage) {
                targets |= 1u << target;
            }
            if (!(targets & (1u << target)) && DuelAI_GetBattleStatus(result, 1 - side) && result->outcome) {
                targets |= 1u << target;
            }
#if DUEL_AI_ACCEPT_ZERO_DIRECT
            if (target == 5 && result->outcome == 0 && result->zones == 0
                && result->sides[0].damage == 0 && result->sides[1].damage == 0) {
                targets |= 1u << target;
            }
#endif
            skip = targets == 0;
        } else {
            BOOL valid = TRUE;

            if (!DuelAI_GetBattleStatus(result, 1 - side)
                && result->sides[1 - side].damage <= result->sides[side].damage) {
                valid = FALSE;
            }
            skip = !valid;
        }
        if (skip && !result->outcome) {
            exclude |= 1u << (target + attacker * 6);
        }
    }

    if (rejected) {
        *rejected |= exclude;
    }
    return targets;
}
