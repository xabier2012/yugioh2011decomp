// Follow the saved successor even when the current effect is removed.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

#include "variables.h"

void Duel_RemoveEffectList(s32 index)
{
    while (index) {
        s32 next = gDuelState.effects[index].next;
        Duel_RemoveEffectNode(index, FALSE);
        index = next;
    }
}

void Duel_RemoveSlotLinks(s32 index, s32 source, BOOL all)
{
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];
        s32 next = node->next;
        if (node->kind >= DUEL_EFFECT_KIND_LIMIT && node->source == source) {
            Duel_RemoveEffectNode(index, TRUE);
            if (!all) {
                return;
            }
        }
        index = next;
    }
}

void Duel_ClearLinksFromKey(s32 source)
{
    s32 side, slot;

    for (side = 0; side < 2; side++) {
        for (slot = 0; slot <= 11; slot++) {
            Duel_RemoveSlotLinks(gDuelState.players[side & 1].field[slot].effectHead, source, TRUE);
        }
    }
}
