// Command 89 starts a Deck reveal only when a top card exists.
#pragma thumb on

#include "ov003/duel_effect_dispatch.h"

#include "functions.h"
#include "variables.h"

void Duel_QueueDeckReveal(s32 side)
{
    if (gDuelState.players[side & 1].deckCount) {
        Duel_QueueCommand(89 | (side ? 0x8000 : 0), 13, 0, 0);
    }
}
