// Command 40 uses a special index for the revealed Deck instance.
#pragma thumb on

#include "ov003/duel_effect_dispatch.h"

#include "functions.h"

void Duel_QueueDeckInstance(s32 side, s32 instance)
{
    func_ov003_021c3bc8(40 | (side ? 0x8000 : 0), 13, instance, 0xFFFE);
}
