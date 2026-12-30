#pragma thumb on

#include "ov003/duel_draw.h"

#include "ov003/duel_effect_choice.h"

void DuelSelection_StartDiscard(s32 side, s32 count, BOOL flag1, BOOL otherSide)
{
    u16 flags = 0;

    if (count) {
        if (flag1) {
            flags |= 1;
        }
        if (otherSide) {
            flags |= 2;
        }
        DuelSelection_Start(side, 1, count, flags);
    }
}
