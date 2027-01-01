#pragma thumb on

#include "ov003/duel_choice_effect.h"

#include "ov003/duel_field_resolver.h"

BOOL Duel_LacksSlotEffect0FB6(const DuelEffectSource *source)
{
    return !Duel_HasSlotEffect(source->side, source->slot, 0x0FB6);
}
