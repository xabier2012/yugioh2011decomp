#ifndef OV003_DUEL_ZONE_MOVE_H
#define OV003_DUEL_ZONE_MOVE_H

#include "variables.h"

BOOL func_ov003_021ad760(s32 side, s32 zone);
void Duel_RequestFieldTarget(s32 side, s32 cid, s32 flags, DuelTargetFilter filter);
BOOL Duel_HasFieldSelection(void);

void Duel_QueueFieldZone(s32 side, s32 zone);
BOOL Duel_CanMoveToZone(DuelEffectSource *source, s32 side, s32 zone);
BOOL Duel_SelectMoveZone(DuelEffectSource *source);
s32 Duel_ResolveZoneMove(DuelEffectSource *source);

#endif // OV003_DUEL_ZONE_MOVE_H
