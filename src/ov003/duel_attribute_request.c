#pragma thumb on

#include "ov003/duel_effect_choice.h"

void DuelSelection_StartAttribute(s32 side, s32 cid, s32 low, s32 high)
{
    DuelSelection_Start(side, 12, cid, (u8)low | ((u8)high << 8));
}
