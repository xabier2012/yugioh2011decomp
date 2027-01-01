#pragma thumb on

#include "ov003/duel_zone_move.h"

#define CID_ALIEN_INFILTRATOR 0x1AF1
#define ALIEN_MOVE_RANGE 1

#if ALIEN_MOVE_RANGE < 1 || ALIEN_MOVE_RANGE > 2
#error ALIEN_MOVE_RANGE must be 1 or 2
#endif

BOOL Duel_CanMoveToZone(DuelEffectSource *source, s32 side, s32 zone)
{
    if (side != source->side) {
        return FALSE;
    }
    if (zone > 4) {
        return FALSE;
    }
#if ALIEN_MOVE_RANGE == 2
    if (source->cid == CID_ALIEN_INFILTRATOR && zone >= 0 &&
        (zone == source->slot - 2 || zone == source->slot + 2)) {
        return func_ov003_021ad760(side, zone);
    }
#endif
    if (zone == source->slot - 1 || zone == source->slot + 1) {
        if (!func_ov003_021ad760(side, zone)) {
            return FALSE;
        }
        return TRUE;
    }
    return FALSE;
}
