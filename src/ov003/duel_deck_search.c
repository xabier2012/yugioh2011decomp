// Count cards still in the Main or Extra Deck during a duel.
#pragma thumb on

#include "ov003/duel_deck_search.h"

#include "card.h"
#include "card_lists.h"
#include "variables.h"

s32 Duel_CountDeckMonsters(s32 side)
{
    u32 i = 0;
    s32 count = 0;

    for (; i < gDuelState.players[side & 1].deckCount; i++) {
        if (Card_GetInternalIdBit15(gDuelState.players[side & 1].deck[i].cid)) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountDeckRace(s32 side, s32 race)
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].deckCount; i++) {
        if (Card_GetRace(gDuelState.players[side & 1].deck[i].cid) == race) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountDeckAttribute(s32 side, s32 attribute)
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].deckCount; i++) {
        if (Card_GetAttribute(gDuelState.players[side & 1].deck[i].cid) == attribute) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountDeckSpellIcon(s32 side, s32 icon)
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].deckCount; i++) {
        s32 cid = gDuelState.players[side & 1].deck[i].cid;
        if (Card_IsSpell(cid) && Card_GetIcon(cid) == icon) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountDeckName(s32 side, s32 cid)
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].deckCount; i++) {
        if (Card_IsInSameNameRing(gDuelState.players[side & 1].deck[i].cid, cid)) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountExtraName(s32 side, s32 cid)
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].extraCount; i++) {
        if (Card_IsInSameNameRing(gDuelState.players[side & 1].extra[i].cid, cid)) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountExtraFrame(s32 side, s32 frame)
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].extraCount; i++) {
        if (Card_GetFrame(gDuelState.players[side & 1].extra[i].cid) == frame) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountDeckMatches(s32 side, BOOL (*matches)(s32 cid))
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].deckCount; i++) {
        if (matches(gDuelState.players[side & 1].deck[i].cid)) {
            count++;
        }
    }
    return count;
}

s32 Duel_CountExtraMatches(s32 side, BOOL (*matches)(s32 cid))
{
    s32 count = 0;
    u32 i;

    for (i = 0; i < gDuelState.players[side & 1].extraCount; i++) {
        if (matches(gDuelState.players[side & 1].extra[i].cid)) {
            count++;
        }
    }
    return count;
}
