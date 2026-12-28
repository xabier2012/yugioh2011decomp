// Recheck the selected field cards before queuing their destruction.
#pragma thumb on

#include "ov003/duel_destruction.h"

#include "functions.h"
#include "variables.h"

enum {
    FIELD_TO_GRAVEYARD = 14,
    DESTRUCTION_FLAGS = 0x10000002,
};

void Duel_QueueTargetDestruction(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueFieldTransfer(DuelEffectSource *source, u32 mask, s32 destination, u32 flags);

void Duel_DestroyFirstTarget(DuelEffectSource *source)
{
    s32 target;
    s32 side;
    s32 slot;

    gDuelState.unk_1698 = 0;
    gDuelState.unk_1694 = 0;
    if (Duel_GetChoiceFieldTarget(source, 0, &target)) {
        side = (u8)target;
        slot = (u8)((u16)target >> 8);
        if (Duel_CheckEffectTarget(source, side, slot)) {
            Duel_QueueTargetDestruction(source, side, slot);
        }
    }
}

void Duel_DestroySelectedTargets(DuelEffectSource *source)
{
    u32 mask = 0;
    s32 i;

    for (i = 0; i < source->targetCount; i++) {
        s32 target;
        s32 side;
        s32 slot;

        if (!Duel_GetChoiceFieldTarget(source, i, &target)) {
            continue;
        }
        side = (u8)target;
        slot = (u8)((u16)target >> 8);
        if (Duel_CheckEffectTarget(source, side, slot)) {
            mask |= 1u << (side * 16 + slot);
        }
    }
    gDuelState.unk_1698 = 0;
    gDuelState.unk_1694 = 0;
    Duel_QueueFieldTransfer(source, mask, FIELD_TO_GRAVEYARD, DESTRUCTION_FLAGS);
}
