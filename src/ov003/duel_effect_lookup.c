// Walk the indexed list in order. Only kinds 0 through 5 participate in these lookups.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

DuelEffectNode *Duel_FindEffectByKey(s32 index, s32 key)
{
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];

        index = node->next;
        if (node->kind < DUEL_EFFECT_KIND_LIMIT && node->source == key) {
            return node;
        }
    }
    return NULL;
}

DuelEffectNode *Duel_FindEffectByKind(s32 index, s32 key, s32 kind)
{
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];

        index = node->next;
        if (node->kind < DUEL_EFFECT_KIND_LIMIT && node->source == key && node->kind == kind) {
            return node;
        }
    }
    return NULL;
}

DuelEffectNode *Duel_FindEffectByValue(s32 index, s32 key, s32 value)
{
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];

        index = node->next;
        if (node->kind < DUEL_EFFECT_KIND_LIMIT && node->source == key && node->value == value) {
            return node;
        }
    }
    return NULL;
}
