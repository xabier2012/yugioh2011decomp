// Count the cards available for costs that exclude the activating instance.
#pragma thumb on

#include "ov003/duel_sanctity.h"

#include "functions.h"
#include "variables.h"

extern BOOL Duel_CheckHandCard(s32 side, s32 cid, s32 mode);

s32 Duel_CountOtherHandCards(const DuelEffectSource *source, s32 side)
{
    return gDuelState.players[side & 1].handCount - (Duel_FindHandInstance(side, source->instance) >= 0);
}

s32 Duel_CountBanishableHandCards(const DuelEffectSource *source)
{
    s32 side = source->side ^ source->targetSideXor;
    s32 count = 0;
    s32 i;

    for (i = 0; i < gDuelState.players[side & 1].handCount; i++) {
        s32 cid = gDuelState.players[side & 1].hand[i].cid;

        // The game compares this card ID directly with the source instance.
        if (cid != source->instance && Duel_CheckHandCard(side, cid, 0)) {
            count++;
        }
    }
    return count;
}
