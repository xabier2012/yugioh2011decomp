#ifndef DUEL_SLOT_H
#define DUEL_SLOT_H

#include "deck.h"

void DuelSetup_SetPlayer(s32 slot);
void DuelSetup_SetPlayerWithDeck(s32 slot, NamedDeck *deck);

#endif // DUEL_SLOT_H
