// The two-side option visits the requested graveyard first.
#pragma thumb on

#include "ov003/duel_target_list.h"

enum {
    GRAVE_OPPOSING_SIDE = 1,
    GRAVE_BOTH_SIDES = 2,
};

extern s32 func_ov003_0223c1c5_unk(s32 side, s32 cid, DuelTargetPredicate *predicate, const void *context,
                                    u32 mask, u32 flags);

s32 Duel_CollectGraveyardTargets(s32 side, s32 cid, DuelTargetPredicate *predicate, const void *context,
                                 u32 mask, u32 flags)
{
    s32 total = 0;

    if (flags & GRAVE_BOTH_SIDES) {
        flags &= ~GRAVE_BOTH_SIDES;
        total += func_ov003_0223c1c5_unk(side, cid, predicate, context, mask, flags);
        flags ^= GRAVE_OPPOSING_SIDE;
    }
    return total + func_ov003_0223c1c5_unk(side, cid, predicate, context, mask, flags);
}
