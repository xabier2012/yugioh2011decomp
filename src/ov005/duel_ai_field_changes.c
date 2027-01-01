// Keep the cached battle record in sync with field changes made during simulation.
#pragma thumb on

#include "ov005/duel_ai_field_score.h"

__declspec(noinline) void DuelAI_InvalidateFieldRecord(s32 side, s32 zone)
{
    func_ov003_02269ad4(FIELD_SCORES_READY);
    if (zone <= 4 && gDuelState.players[side & 1].field[zone].cid) {
        ATTACKER_ROWS[side][zone].needsRefresh = TRUE;
    }
}

__declspec(noinline) void DuelAI_SetFieldCid(s32 side, s32 zone, s32 cid)
{
    if (cid != gDuelState.players[side & 1].field[zone].cid) {
        gDuelState.players[side & 1].field[zone].cid = cid;
        DuelAI_InvalidateFieldRecord(side, zone);
    }
}

void DuelAI_ClearFieldCid(s32 side, s32 zone)
{
    if (gDuelState.players[side & 1].field[zone].cid) {
        DuelAI_SetFieldCid(side, zone, 0);
    }
}

void DuelAI_SetFieldEffectValue(s32 side, s32 zone, s32 value)
{
    if (value != gDuelState.players[side & 1].field[zone].effectValue) {
        gDuelState.players[side & 1].field[zone].effectValue = value;
        DuelAI_InvalidateFieldRecord(side, zone);
    }
}
