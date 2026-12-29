// Both entry points use the same check with the last argument cleared.
#pragma thumb on

#include "ov003/duel_field_transfer.h"

BOOL func_ov003_021b021c(DuelEffectSource *source, s32 side, s32 slot, s32 mode, s32 option, s32 arg5);

BOOL Duel_CheckFieldEffectWithOption(DuelEffectSource *source, s32 side, s32 slot, s32 mode, s32 option)
{
    return func_ov003_021b021c(source, side, slot, mode, option, 0);
}

BOOL Duel_CheckFieldEffect(DuelEffectSource *source, s32 side, s32 slot, s32 mode)
{
    return func_ov003_021b021c(source, side, slot, mode, 0, 0);
}
