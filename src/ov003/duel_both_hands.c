// A shared condition for effects that require cards in both hands.
#pragma thumb on

#include "ov003/duel_sanctity.h"

#include "variables.h"

BOOL Duel_CheckBothHands(const DuelEffectSource *source, const void *context)
{
    if (!gDuelState.players[(1 - source->side) & 1].handCount) {
        return FALSE;
    }
    return Duel_CountOtherHandCards(source, source->side) ? TRUE : FALSE;
}
