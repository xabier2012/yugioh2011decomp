#ifndef OV003_DUEL_HAND_SEARCH_H
#define OV003_DUEL_HAND_SEARCH_H

#include "types.h"

s32 Duel_FindHandName(s32 side, s32 cid);
s32 Duel_CountHandMonsters(s32 side);
s32 Duel_CountHandLevelAtLeast(s32 side, s32 minimum);
s32 Duel_CountHandLevelUpTo(s32 side, s32 maximum);

#endif // OV003_DUEL_HAND_SEARCH_H
