// Upper bound on the number of rows a target selection can return.
#pragma thumb on

#include "ov003/duel_target_list.h"

s32 Duel_GetTargetSelectionLimit(void)
{
    s32 kind = gDuelTargetList.kind;
    s32 limit = 1;

    if (kind <= 5) {
        return 0;
    }
    if (kind == 38 || kind == 71 || kind == 72) {
        return gDuelTargetList.count > 128 ? 128 : gDuelTargetList.count;
    }
    if (kind > 6 && kind < 38) {
        limit = kind - 6;
    } else if (kind > 39 && kind < 71) {
        limit = kind - 39;
    }
    return limit < gDuelTargetList.count ? limit : gDuelTargetList.count;
}
