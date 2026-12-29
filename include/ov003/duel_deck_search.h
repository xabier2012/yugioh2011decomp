#ifndef OV003_DUEL_DECK_SEARCH_H
#define OV003_DUEL_DECK_SEARCH_H

#include "types.h"

s32 Duel_CountDeckMonsters(s32 side);
s32 Duel_CountDeckRace(s32 side, s32 race);
s32 Duel_CountDeckAttribute(s32 side, s32 attribute);
s32 Duel_CountDeckSpellIcon(s32 side, s32 icon);
s32 Duel_CountDeckName(s32 side, s32 cid);
s32 Duel_CountExtraName(s32 side, s32 cid);
s32 Duel_CountExtraFrame(s32 side, s32 frame);
s32 Duel_CountDeckMatches(s32 side, BOOL (*matches)(s32 cid));
s32 Duel_CountExtraMatches(s32 side, BOOL (*matches)(s32 cid));

#endif // OV003_DUEL_DECK_SEARCH_H
