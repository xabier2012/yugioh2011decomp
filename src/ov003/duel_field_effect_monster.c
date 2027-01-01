// Field effects can change whether a monster counts as an Effect Monster.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

#include "card_lists.h"
#include "variables.h"

#define CID_EMBODIMENT_OF_APOPHIS 0x1472

s32 func_ov003_021a36f8(s32 side, s32 zone, BOOL option);

__declspec(noinline) BOOL Duel_CheckFieldEffectMonster(s32 side, s32 zone, BOOL includeGemini)
{
    s32 cid = gDuelState.players[side & 1].field[zone].cid;

    if (gDuelState.players[side & 1].field[zone].position) {
        if ((gDuelState.players[side & 1].field[zone].flags >> 10) & 1) {
            return cid != CID_EMBODIMENT_OF_APOPHIS;
        }
        if (Card_IsGeminiMonster(func_ov003_021a36f8(side, zone, TRUE))) {
            if (includeGemini) {
                return TRUE;
            }
            if ((gDuelState.players[side & 1].field[zone].flags >> 6) & 1) {
                return TRUE;
            }
            if (func_ov003_021a30ec(side, zone)) {
                return TRUE;
            }
            return FALSE;
        }
    }
    return Card_IsEffectMonster(cid);
}

BOOL Duel_IsFieldEffectMonster(s32 side, s32 zone)
{
    return Duel_CheckFieldEffectMonster(side, zone, FALSE);
}

BOOL Duel_IsFieldEffectMonsterOrGemini(s32 side, s32 zone)
{
    return Duel_CheckFieldEffectMonster(side, zone, TRUE);
}
