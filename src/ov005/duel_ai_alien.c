#pragma thumb on

#include "ov005/duel_ai_effect.h"

#include "ov003/duel_zone_move.h"

BOOL DuelAI_IsColumnOpen(const DuelEffectSource *source, s32 offset)
{
    s32 side = source->side;
    s32 zone = source->slot + offset;

    if (offset) {
        if (zone < 0 || zone > 4) {
            return FALSE;
        }
        if (!func_ov003_021ad760(side, zone)) {
            return FALSE;
        }
    }

    zone = 4 - zone;
    if (gDuelState.players[(1 - side) & 1].field[zone].cid) {
        return FALSE;
    }
    if (gDuelState.players[(1 - side) & 1].field[zone + 5].cid) {
        return FALSE;
    }
    return TRUE;
}

s32 DuelAI_FindOpenColumn(const DuelEffectSource *source)
{
    s32 distance = 0;

    if (DuelAI_IsColumnOpen(source, distance)) {
        return -1;
    }
    for (distance = 1; distance <= 4; distance++) {
        if (DuelAI_IsColumnOpen(source, distance)) {
            return source->slot + distance;
        }
        if (DuelAI_IsColumnOpen(source, -distance)) {
            return source->slot - distance;
        }
    }
    return -1;
}

s32 DuelAI_ChooseAlienMove(const DuelEffectSource *source, s32 cid, s32 side)
{
    s32 target = DuelAI_FindOpenColumn(source);

    if (target >= 0) {
        s32 step = target > source->slot ? 1 : -1;
#if ALIEN_MOVE_RANGE == 2
        if (target != source->slot + step && func_ov003_021ad760(source->side, source->slot + 2 * step)) {
            step *= 2;
        } else if (!func_ov003_021ad760(source->side, source->slot + step)) {
            return -1;
        }
#endif
        return (u16)((u8)side | ((u8)(source->slot + step) << 8));
    }
    return -1;
}
