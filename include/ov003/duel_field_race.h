#ifndef OV003_DUEL_FIELD_RACE_H
#define OV003_DUEL_FIELD_RACE_H

#include "types.h"

s32 Duel_GetFieldRace(s32 side, s32 zone);
s32 Duel_GetFieldBaseRace(s32 side, s32 zone);
u32 Duel_GetFieldRaceMask(s32 side, s32 zone);
BOOL Duel_HasFieldRace(s32 side, s32 zone, s32 race);

#endif // OV003_DUEL_FIELD_RACE_H
