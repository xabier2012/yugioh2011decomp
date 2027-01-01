#pragma thumb on

#include "ov003/duel_zone_move.h"

#include "ov003/duel_choice_effect.h"

BOOL Duel_CanActivateZoneMove(DuelEffectSource *source)
{
    if (!Duel_LacksSlotEffect0FB6(source)) {
        return FALSE;
    }
    if (source->slot < 4 && func_ov003_021ad760(source->side, source->slot + 1)) {
        return TRUE;
    }
    if (source->slot > 0 && func_ov003_021ad760(source->side, source->slot - 1)) {
        return TRUE;
    }
#if ALIEN_MOVE_RANGE == 2
    if (source->cid == CID_ALIEN_INFILTRATOR) {
        return Duel_CanMoveToZone(source, source->side, source->slot + 2)
            || Duel_CanMoveToZone(source, source->side, source->slot - 2);
    }
#endif
    return FALSE;
}
