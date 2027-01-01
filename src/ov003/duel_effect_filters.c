// Filter a single list or scan the entire effect pool.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

void Duel_RemoveEffectsBySource(s32 index, s32 source, BOOL all)
{
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];
        s32 next = node->next;
        if (node->kind < DUEL_EFFECT_KIND_LIMIT && node->source == source) {
            Duel_RemoveEffectNode(index, FALSE);
            if (!all) {
                return;
            }
        }
        index = next;
    }
}

void Duel_RemoveEffectsByKind(s32 index, s32 source, s32 kind, BOOL all)
{
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];
        s32 next = node->next;
        if (node->kind == kind && node->source == source) {
            Duel_RemoveEffectNode(index, FALSE);
            if (!all) {
                return;
            }
        }
        index = next;
    }
}

void Duel_RemoveEffectsByValue(s32 index, s32 source, s32 value, BOOL all)
{
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];
        s32 next = node->next;
        if (node->value == value && node->source == source) {
            Duel_RemoveEffectNode(index, FALSE);
            if (!all) {
                return;
            }
        }
        index = next;
    }
}

void Duel_RemoveMatchingEffects(s32 source, s32 value)
{
    s32 i;

    for (i = 1; i < DUEL_EFFECT_NODE_COUNT; i++) {
        DuelEffectNode *node = &data_ov003_0229d33c[i];
        if (node->kind < DUEL_EFFECT_KIND_LIMIT && node->source == source && node->value == value) {
            Duel_RemoveEffectNode(i, FALSE);
        }
    }
}

void Duel_ClearMatchingEffectValues(s32 source, s32 value)
{
    s32 i;

    for (i = 1; i < DUEL_EFFECT_NODE_COUNT; i++) {
        DuelEffectNode *node = &data_ov003_0229d33c[i];
        if (node->kind < DUEL_EFFECT_KIND_LIMIT && node->source == source && node->value == value) {
            node->value = 0;
        }
    }
}
