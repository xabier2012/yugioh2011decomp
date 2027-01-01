#ifndef OV003_DUEL_ZONE_MOVE_H
#define OV003_DUEL_ZONE_MOVE_H

#include "variables.h"

#define CID_ALIEN_INFILTRATOR 0x1AF1
#define ALIEN_MOVE_RANGE 1

#if ALIEN_MOVE_RANGE < 1 || ALIEN_MOVE_RANGE > 2
#error ALIEN_MOVE_RANGE must be 1 or 2
#endif

BOOL func_ov003_021ad760(s32 side, s32 zone);
void Duel_RequestFieldTarget(s32 side, s32 cid, s32 flags, DuelTargetFilter filter);
BOOL Duel_HasFieldSelection(void);

BOOL Duel_CanActivateZoneMove(DuelEffectSource *source);
void Duel_QueueFieldZone(s32 side, s32 zone);
BOOL Duel_CanMoveToZone(DuelEffectSource *source, s32 side, s32 zone);
BOOL Duel_SelectMoveZone(DuelEffectSource *source);
s32 Duel_ResolveZoneMove(DuelEffectSource *source);

#endif // OV003_DUEL_ZONE_MOVE_H
