#ifndef DUEL_SLOT_H
#define DUEL_SLOT_H

#include "deck.h"
#include "duelist.h"

void DuelSetup_SetPlayer(s32 slot);
void DuelSetup_SetPlayerWithDeck(s32 slot, NamedDeck *deck);
void DuelSetup_SetPartner(s32 slot);
void DuelSetup_SetOpponentFromRow(s32 slot, s32 participantId, s32 row);
void DuelSetup_SetOpponent(s32 slot, s32 participantId);
void DuelSetup_SetDuelist(s32 slot, const Duelist *duelist, NamedDeck *deck);
void DuelSetup_GetDuelist(s32 slot, Duelist *out, NamedDeck *deck);

#endif // DUEL_SLOT_H
