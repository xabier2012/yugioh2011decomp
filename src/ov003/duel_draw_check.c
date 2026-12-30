// Check the recipient and available cards before activating a draw effect.
#pragma thumb on

#include "ov003/duel_draw.h"

BOOL Duel_CheckDrawActivation(const DuelEffectSource *source, const void *context)
{
    s32 count = Duel_GetDrawCount(source);

    if (count != 0) {
        return Duel_CanDraw(source->side ^ source->targetSideXor, count);
    }
    return FALSE;
}
