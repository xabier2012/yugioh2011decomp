// Command 53 packs the field slot and effect kind into one halfword.
#pragma thumb on

#include "ov003/duel_field_value.h"

#include "functions.h"

void Duel_QueueSlotEffect(s32 side, s32 slot, u16 key, u16 effect, u16 value)
{
    func_ov003_021c3bc8(DUEL_COMMAND_SLOT_EFFECT | (side ? DUEL_COMMAND_SIDE : 0),
                       (u16)((u8)slot | ((u8)effect << 8)), key, value);
}

BOOL Duel_TryQueueSlotEffect(DuelEffectSource *source, s32 side, s32 slot, u16 key, u16 effect, u16 value)
{
    if (Duel_IsTargetProtectedFromSource(source, side, slot)) {
        return FALSE;
    }
    Duel_QueueSlotEffect(side, slot, key, effect, value);
    return TRUE;
}
