// Break ties between battle results of the same class.
#pragma thumb on

#include "ov005/duel_ai_battle.h"
#include "variables.h"

// Zero uses the original flag and CID checks.
#define DUEL_AI_TIE_ATTACKER 0

s32 func_ov005_022c5aa4(s32 side, s32 zone);

BOOL DuelAI_HasAttackTiePriority(s32 side, s32 zone)
{
#if DUEL_AI_TIE_ATTACKER
    if (zone >= 0 && zone < 5 && gDuelState.players[side & 1].field[zone].cid == DUEL_AI_TIE_ATTACKER) {
        return TRUE;
    }
#endif
    if ((gDuelState.players[side & 1].field[zone].flags >> 23) & 1) {
        s32 cid = func_ov005_022c5aa4(side, zone);

        if (cid == 0x19F8 || cid == 0x1F49 || cid == 0x23FE) {
            return TRUE;
        }
    }
    return FALSE;
}

BOOL DuelAI_DamagesMarkedTarget(s32 side, s32 zone, const DuelAIBattleResult *result)
{
    BOOL match = FALSE;

    if (gDuelState.players[(1 - side) & 1].field[zone].unk_06) {
        if (result->sides[1 - side].damage) {
            match = TRUE;
        }
    }
    return match;
}
