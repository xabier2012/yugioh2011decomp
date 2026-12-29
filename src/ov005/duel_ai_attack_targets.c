#pragma thumb on

#include "ov005/duel_ai_field_score.h"

BOOL DuelAI_HasAttackTarget(s32 side, s32 attacker, BOOL includeDirect)
{
    s32 last = includeDirect ? 5 : 4;
    s32 target;

    for (target = 0; target <= last; target++) {
        if (FIELD_WORK->sides[side].acceptedAttacks & (1u << (target + attacker * 6))) {
            return TRUE;
        }
    }
    return FALSE;
}

BOOL DuelAI_IsAttackTarget(s32 side, s32 target, u32 zones)
{
    s32 other = 1 - side;
    s32 attacker;

    for (attacker = 0; attacker <= 4; attacker++) {
        if ((zones & (1u << (attacker + other * 16)))
            && (FIELD_WORK->sides[other].acceptedAttacks & (1u << (target + attacker * 6)))) {
            return TRUE;
        }
    }
    return FALSE;
}
