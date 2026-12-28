// The per-side search uses distinct eligibility checks in the two zone ranges.
#pragma thumb on

#include "ov003/duel_field_order.h"

#include "card.h"
#include "variables.h"

__declspec(noinline) s32 Duel_FindFieldOrder(s32 side, s32 cid, BOOL latest)
{
    s32 order = 0;
    s32 zone;

    if (Card_GetInternalIdBit15(cid)) {
        for (zone = 0; zone < 5; zone++) {
            s32 current = Duel_GetFieldCid(side, zone);

            if (current != cid) {
                continue;
            }
            if (Duel_IsFieldEffectEnabled(side, zone)
                && !((gDuelState.players[side & 1].field[zone].flags >> 26) & 1)
                && !((gDuelState.disabledZones >> (zone + side * 16)) & 1)) {
                if (order == 0
                    || (!latest && order > gDuelState.players[side & 1].field[zone].order)
                    || (latest && order < gDuelState.players[side & 1].field[zone].order)) {
                    order = gDuelState.players[side & 1].field[zone].order;
                }
            }
        }
    } else {
        for (zone = 5; zone <= 10; zone++) {
            s32 current = Duel_GetFieldCid(side, zone);

            if (current != cid) {
                continue;
            }
            if (Duel_IsFieldEffectEnabled(side, zone)
                && !((gDuelState.players[side & 1].field[zone].flags >> 26) & 1)) {
                if (order == 0
                    || (!latest && order > gDuelState.players[side & 1].field[zone].order)
                    || (latest && order < gDuelState.players[side & 1].field[zone].order)) {
                    order = gDuelState.players[side & 1].field[zone].order;
                }
            }
        }
    }
    return order;
}

s32 Duel_GetFirstFieldOrderOnSide(s32 side, s32 cid)
{
    return Duel_FindFieldOrder(side, cid, FALSE);
}

s32 Duel_GetFirstFieldOrder(s32 cid)
{
    s32 a = Duel_FindFieldOrder(0, cid, FALSE);
    s32 b = Duel_FindFieldOrder(1, cid, FALSE);

    if (a == 0) {
        return b;
    }
    if (b == 0) {
        return a;
    }
    return a < b ? a : b;
}

s32 Duel_GetLastFieldOrderOnSide(s32 side, s32 cid)
{
    return Duel_FindFieldOrder(side, cid, TRUE);
}

s32 Duel_GetLastFieldOrder(s32 cid)
{
    s32 a = Duel_FindFieldOrder(0, cid, TRUE);
    s32 b = Duel_FindFieldOrder(1, cid, TRUE);

    if (a == 0) {
        return b;
    }
    if (b == 0) {
        return a;
    }
    return a > b ? a : b;
}
