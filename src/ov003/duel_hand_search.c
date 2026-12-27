// Hand searches and counts used by the duel engine.
#pragma thumb on

#include "ov003/duel_hand_search.h"
#include "card.h"
#include "card_lists.h"
#include "variables.h"

// Return the first matching slot, including other CIDs in the same name ring.
s32 Duel_FindHandName(s32 side, s32 cid) {
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].handCount; i++) {
        if (Card_IsInSameNameRing(gDuelState.players[side & 1].hand[i].cid, cid)) {
            return i;
        }
    }
    return -1;
}

s32 Duel_CountHandMonsters(s32 side) {
    u32 i = 0;
    s32 count = 0;

    for (; i < gDuelState.players[side & 1].handCount; i++) {
        if (Card_GetInternalIdBit15(gDuelState.players[side & 1].hand[i].cid)) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountHandLevelAtLeast(s32 side, s32 minimum) {
    u32 i = 0;
    s32 count = 0;

    for (; i < gDuelState.players[side & 1].handCount; i++) {
        if (Card_GetLevel(gDuelState.players[side & 1].hand[i].cid) >= minimum) {
            count++;
        }
    }
    return count;
}

// Unlike the lower-bound search, this excludes level zero.
s32 Duel_CountHandLevelUpTo(s32 side, s32 maximum) {
    u32 i = 0;
    s32 count = 0;

    for (; i < gDuelState.players[side & 1].handCount; i++) {
        s32 level = Card_GetLevel(gDuelState.players[side & 1].hand[i].cid);

        if (level > 0 && level <= maximum) {
            count++;
        }
    }
    return count;
}
