// Adjacent effect table callbacks for one target and a target list.
#pragma thumb on

#include "ov003/duel_destruction.h"

s32 Duel_ResolveSingleDestruction(DuelEffectSource *source, const void *context)
{
    Duel_DestroyFirstTarget(source);
    return 0;
}

s32 Duel_ResolveMultipleDestruction(DuelEffectSource *source, const void *context)
{
    Duel_DestroySelectedTargets(source);
    return 0;
}
