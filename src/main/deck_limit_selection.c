#pragma thumb on

#include "deck.h"
#include "card.h"

// Bit 0 selects a saved list. The upper seven bits hold its index.
BOOL Deck_CheckCurrentLimits(const Deck *deck) {
    BOOL saved = LimitList_IsSaved();
    u8 index = LimitList_GetIndex();

    return Deck_CheckLimits(deck, saved + index * 2);
}
