// Command 40 numbers targets from one and carries the side in bit 15.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "functions.h"

void Duel_QueueInstanceTarget(s32 side, s32 zone, s32 instance, s32 index)
{
    func_ov003_021c3bc8(40 | (side ? 0x8000 : 0), zone, instance, index + 1);
}
