#pragma thumb on

#include "ov003/duel_choice_effect.h"

#include "ov003/duel_field_value.h"

BOOL Duel_QueueSlotMarker0FB6(DuelEffectSource *source)
{
    if (Duel_CheckFieldEffectSource(source)) {
        Duel_QueueSlotEffect(source->side, source->slot, 0x0FB6, 2, 0);
    }
    return TRUE;
}
