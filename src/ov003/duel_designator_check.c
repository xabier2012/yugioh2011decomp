// D.D. Designator checks the banish restriction before the shared hand condition.
#pragma thumb on

#include "ov003/duel_sanctity.h"

#include "variables.h"

#define DD_DESIGNATOR_MIN_OTHER_HAND 1
#if DD_DESIGNATOR_MIN_OTHER_HAND < 1 || DD_DESIGNATOR_MIN_OTHER_HAND > 120
#error DD_DESIGNATOR_MIN_OTHER_HAND must be between 1 and 120
#endif

BOOL Duel_CheckDesignatorActivation(const DuelEffectSource *source, const void *context)
{
    if (!Duel_CanBanish(source->side)) {
        return FALSE;
    }
    if (DD_DESIGNATOR_MIN_OTHER_HAND > 1
        && gDuelState.players[(1 - source->side) & 1].handCount < DD_DESIGNATOR_MIN_OTHER_HAND) {
        return FALSE;
    }
    return Duel_CheckBothHands(source, context);
}
