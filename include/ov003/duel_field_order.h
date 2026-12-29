#ifndef OV003_DUEL_FIELD_ORDER_H
#define OV003_DUEL_FIELD_ORDER_H

#include "types.h"

s32 Duel_GetFieldCid(s32 side, s32 zone);
BOOL Duel_IsFieldEffectEnabled(s32 side, s32 zone);
BOOL Duel_IsFieldCardActive(s32 side, s32 zone, s32 cid);
s32 Duel_FindFieldOrder(s32 side, s32 cid, BOOL latest);
s32 Duel_GetFirstFieldOrderOnSide(s32 side, s32 cid);
s32 Duel_GetFirstFieldOrder(s32 cid);
s32 Duel_GetLastFieldOrderOnSide(s32 side, s32 cid);
s32 Duel_GetLastFieldOrder(s32 cid);
s32 Duel_CountMonstersByPositionAndState(s32 side, s32 position, s32 state);
s32 Duel_CountMonstersByPosition(s32 side, s32 position);
s32 Duel_CountMonstersByState(s32 side, s32 state);
s32 Duel_GetGraveyardRace(s32 cid);

#endif // OV003_DUEL_FIELD_ORDER_H
