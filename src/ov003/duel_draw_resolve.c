// Resolve a draw for the target, redirecting negative counts to the other player.
#pragma thumb on

#include "ov003/duel_draw.h"

s32 Duel_ResolveDraw(const DuelEffectSource *source, const void *context)
{
    s32 side = source->side ^ source->targetSideXor;
    s32 count = Duel_GetDrawCount(source);

    if (Duel_GetLinkedEffectCid(source) == 0x12DA) {
        side = 1 - side;
    }
    if (count < 0) {
        side = 1 - side;
        count = -count;
    }
    if (count > 0) {
        Duel_QueueEffectDraw(side, count);
    }
    return 0;
}
