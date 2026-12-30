#include "ov003/duel_hand.h"

#include "variables.h"

// Mode 10 exposes one more selectable position after the last card.
s32 DuelHand_GetSlotCount(const DuelHand *hand)
{
    return hand->count + (gGameState.duelSetup.mode == 10);
}
