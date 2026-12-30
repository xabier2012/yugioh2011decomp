#pragma thumb on

#include "ov003/duel_draw.h"

#include "ov003/duel_effect_choice.h"

void DuelSelection_StartDiscardMode2(s32 side, s32 count, BOOL flag1, BOOL flag8, BOOL otherSide)
{
    s32 flags = 0;

    if (flag1) {
        flags |= 1;
    }
    if (otherSide) {
        flags |= 2;
    }
    if (flag8) {
        flags |= 8;
    }
    DuelSelection_Start(side, 2, count, flags | 0x20);
}
