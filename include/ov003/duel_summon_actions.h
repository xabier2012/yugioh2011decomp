#ifndef OV003_DUEL_SUMMON_ACTIONS_H
#define OV003_DUEL_SUMMON_ACTIONS_H

#include "types.h"

#define DUEL_SUMMON_ACTION_NORMAL 0x10

s32 Duel_CountRemainingNormalSummons(s32 side);
s32 Duel_GetExtraSummonSourceCid(s32 side, s32 cid);
u32 Duel_GetBaseSummonActions(s32 side, s32 instance, s32 mode, s32 argument);
u32 Duel_GetAvailableSummonActions(s32 side, s32 instance, s32 mode, s32 argument);

#endif // OV003_DUEL_SUMMON_ACTIONS_H
