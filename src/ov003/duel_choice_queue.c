// Queue command 53 for the field targets encoded in an effect's choices.
#pragma thumb on

#include "ov003/duel_choice_effect.h"

#include "functions.h"
#include "ov003/duel_field_value.h"

s32 Duel_FindFieldInstance(s32 instance);
BOOL Duel_CheckFieldEffectSource(DuelEffectSource *source);
BOOL Duel_GetChoiceFieldTarget(DuelEffectSource *source, s32 index, s32 *target);

BOOL Duel_QueueCheckedChoices(DuelEffectSource *source, s32 effect, s32 value)
{
    return Duel_QueueChoiceEffects(source, effect, value, FALSE);
}

__declspec(noinline) BOOL Duel_QueueChoiceEffects(DuelEffectSource *source, s32 effect, s32 value, BOOL ignoreProtection)
{
    s32 i;
    s32 count = 0;
    s32 kind = (u8)(effect & 0xF);

    if (kind >= 6 && !Duel_CheckFieldEffectSource(source)) {
        return FALSE;
    }
    for (i = 0; i < source->choiceCount; i++) {
        s32 target;
        s32 side;
        s32 slot;

        if (!Duel_GetChoiceFieldTarget(source, i, &target)) {
            continue;
        }
        side = (u8)target;
        slot = (u8)((u16)target >> 8);
        if (!Duel_CheckEffectTarget(source, side, slot)) {
            continue;
        }
        if (kind < 6) {
            if (!ignoreProtection && Duel_IsTargetProtectedFromSource(source, side, slot)) {
                continue;
            }
            Duel_QueueSlotEffect(side, slot, source->cid, effect, value);
        } else {
            // Linked effects identify the source by its current field coordinates.
            Duel_QueueSlotEffect(side, slot, Duel_FindFieldInstance(source->instance), effect, value);
        }
        count++;
    }
    return source->choiceCount == count;
}

void Duel_QueueAllFieldTargets(DuelEffectSource *source, s32 effect, s32 value)
{
    s32 side;
    s32 slot;

    for (side = 0; side < 2; side++) {
        for (slot = 0; slot <= 10; slot++) {
            if (Duel_CheckEffectTarget(source, side, slot)) {
                Duel_TryQueueSlotEffect(source, side, slot, source->cid, effect, value);
            }
        }
    }
}
