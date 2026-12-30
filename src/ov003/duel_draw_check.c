// Check the recipient and available cards before activating a draw effect.
#pragma thumb on

#include "ov003/duel_draw.h"

// Zero keeps the normal minimum from the draw table.
#define GRACEFUL_CHARITY_MIN_DECK 0

#if GRACEFUL_CHARITY_MIN_DECK < 0 || GRACEFUL_CHARITY_MIN_DECK > 60
#error "Choose a deck minimum between 0 and 60"
#endif

BOOL Duel_CheckDrawActivation(const DuelEffectSource *source, const void *context)
{
    s32 count = Duel_GetDrawCount(source);

    if (count != 0) {
        if (GRACEFUL_CHARITY_MIN_DECK && source->cid == 0x12CC && count < GRACEFUL_CHARITY_MIN_DECK) {
            count = GRACEFUL_CHARITY_MIN_DECK;
        }
        return Duel_CanDraw(source->side ^ source->targetSideXor, count);
    }
    return FALSE;
}
