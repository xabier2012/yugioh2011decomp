// Read the attack and defense estimates used to compare target rows.
#pragma thumb on

#include "ov005/duel_ai_target.h"

extern s32 func_ov003_0219c5f8(s32 index);
extern void func_ov005_022c66d8(s32 side, s32 zone, s32 cid, s32 mode, s32 *attack, s32 *defense);

__declspec(noinline) void DuelAI_GetTargetStats(s32 side, s32 index, s32 mode, s32 *attack, s32 *defense)
{
    s32 zone = func_ov003_0219c5f8(index);
    s32 cid = DuelAI_GetTargetCid(index);

    func_ov005_022c66d8(side, zone, cid, mode, attack, defense);
}

s32 DuelAI_GetTargetAttack(s32 side, s32 index, s32 mode)
{
    s32 attack;

    DuelAI_GetTargetStats(side, index, mode, &attack, NULL);
    return attack;
}

s32 DuelAI_GetTargetDefense(s32 side, s32 index, s32 mode)
{
    s32 defense;

    DuelAI_GetTargetStats(side, index, mode, NULL, &defense);
    return defense;
}
