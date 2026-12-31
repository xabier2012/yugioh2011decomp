// Resume an attack search or run it to completion for the defender prompt.
#pragma thumb on

#include "ov005/duel_ai_battle.h"
#include "variables.h"

// Zero keeps the original target order. Only consider visible attack-position monsters.
#define DUEL_AI_PREFERRED_DEFENDER 0

#if DUEL_AI_PREFERRED_DEFENDER
BOOL func_ov003_021a57bc(s32 side, s32 attacker, s32 opponent, s32 target, BOOL enabled);

static u32 PreferDefender(s32 side, s32 attacker, u32 excluded)
{
    s32 target;

    for (target = 0; target < 5; target++) {
        const DuelFieldSlot *slot = &gDuelState.players[1 - side].field[target];
        // Each attacker has five monster bits and a direct attack bit.
        u32 bit = 1u << (6 * attacker + target);

        if (slot->position == 1 && slot->cid == DUEL_AI_PREFERRED_DEFENDER && !(excluded & bit)
            && func_ov003_021a57bc(side, attacker, 1 - side, target, TRUE)) {
            return excluded | ((0x3Fu << (6 * attacker)) & ~bit);
        }
    }
    return excluded;
}
#endif

s32 DuelAI_StepAttackSearch(s32 side, s32 attacker, u32 excluded, s32 mode, BOOL force, s32 option,
                            DuelAIAttackSearch *search);

// The original prompt calls this loop separately, just like the incremental planner.
__declspec(noinline) s32 DuelAI_AdvanceAttackSearch(s32 side, s32 attacker, u32 excluded, s32 mode,
                                                    BOOL force, s32 option, DuelAIAttackSearch *search)
{
    s32 result;

    do {
        result = DuelAI_StepAttackSearch(side, attacker, excluded, mode, force, option, search);
    } while (result < 0);
    return result;
}

s32 DuelAI_ChooseAttackTarget(s32 side, s32 attacker, DuelAIBattleResult *best, u32 excluded, s32 mode,
                              BOOL force, s32 option)
{
    DuelAIAttackSearch search = {0};
    s32 result;

#if DUEL_AI_PREFERRED_DEFENDER
    if (force && side >= 0 && side < 2 && attacker >= 0 && attacker < 5) {
        excluded = PreferDefender(side, attacker, excluded);
    }
#endif
    do {
        result = DuelAI_AdvanceAttackSearch(side, attacker, excluded, mode, force, option, &search);
    } while (search.cursor);
    *best = search.best;
    return result;
}
