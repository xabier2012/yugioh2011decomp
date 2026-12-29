// Search effects on a field card or the player's shared list in slot 11.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

#include "variables.h"

BOOL Duel_HasSlotEffect(s32 side, s32 slot, s32 key)
{
    return Duel_FindEffectByKey(gDuelState.players[side & 1].field[slot].effectHead, key) != NULL;
}

s32 Duel_GetSlotEffectIndex(s32 side, s32 slot, s32 key, s32 value)
{
    s32 index = gDuelState.players[side & 1].field[slot].effectHead;

    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];
        s32 next = node->next;

        if (node->kind < DUEL_EFFECT_KIND_LIMIT && node->source == key && node->value == value) {
            return index;
        }
        index = next;
    }
    return 0;
}

BOOL Duel_HasSlotEffectValue(s32 side, s32 slot, s32 key, s32 value)
{
    return Duel_FindEffectByValue(gDuelState.players[side & 1].field[slot].effectHead, key, value) != NULL;
}
