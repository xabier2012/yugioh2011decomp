// Archfiend's Oath compares the declared name with the top card of the Deck.
#pragma thumb on

#include "ov003/duel_effect_dispatch.h"

#include "card_lists.h"
#include "variables.h"

#define OATH_MATCH_ALTERNATE_ART 0
#define OATH_KEEP_MISS_ON_TOP 0

extern BOOL Duel_CanSendDeckToGraveyard(s32 side);
extern void Duel_SendDeckToGraveyard(DuelEffectSource *source, s32 side, u32 count);
extern void Duel_AddCardToHand(s32 side, const DuelHandEntry *card);

s32 Duel_ResolveArchfiendsOath(DuelEffectSource *source, const void *context)
{
    if (!Duel_CanSendDeckToGraveyard(source->side)) {
        return 0;
    }
    if (gDuelState.players[source->side & 1].deckCount) {
        const DuelHandEntry *top;

        Duel_QueueDeckReveal(source->side);
        top = &gDuelState.players[source->side & 1].deck[0];
        Duel_QueueDeckInstance(source->side, top->instanceLow + (top->instanceHigh << 1));
        top = &gDuelState.players[source->side & 1].deck[0];
        if (OATH_MATCH_ALTERNATE_ART ? Card_IsSameName(top->cid, source->choices[0])
                                     : Card_IsInSameNameRing(top->cid, source->choices[0])) {
            Duel_AddCardToHand(source->side, &gDuelState.players[source->side & 1].deck[0]);
        } else if (!OATH_KEEP_MISS_ON_TOP) {
            Duel_SendDeckToGraveyard(source, source->side, 1);
        }
    }
    return 0;
}
