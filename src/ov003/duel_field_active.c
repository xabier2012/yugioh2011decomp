// Check a single field slot against its card ID and effect flags.
#pragma thumb on

#include "ov003/duel_field_order.h"

#include "variables.h"

BOOL Duel_IsFieldCardActive(s32 side, s32 zone, s32 cid)
{
    return cid == Duel_GetFieldCid(side, zone)
        && Duel_IsFieldEffectEnabled(side, zone)
        && !((gDuelState.players[side & 1].field[zone].flags >> 26) & 1)
        && !((gDuelState.disabledZones >> (zone + side * 16)) & 1);
}
