#pragma thumb on

#include "ov003/duel_effect_choice.h"

void func_ov003_0225bd40(s32 side, s32 kind, u16 cid, u16 arg);

void Duel_RequestRace(s32 side, u16 cid, u16 arg)
{
    func_ov003_0225bd40(side, 6, cid, arg);
}
