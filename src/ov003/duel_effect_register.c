// Append a node to a field or instance list. Both lists use the same pool.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

#include "variables.h"

// Strided views starting at the link fields rather than the records.
typedef struct {
    u16 next;
    u8 padding[sizeof(DuelEffectNode) - sizeof(u16)];
} DuelEffectLink;

typedef struct {
    u16 head;
    u8 padding[sizeof(DuelCardInstance) - sizeof(u16)];
} DuelInstanceLink;

extern DuelEffectLink data_ov003_0229d344[];
extern DuelInstanceLink data_ov003_0229c340[];

s32 Duel_RegisterSlotEffect(s32 side, s32 slot, s32 effect, s32 source, s32 value)
{
    s32 index = Duel_FindFreeEffectNode();
    DuelEffectNode *node = &data_ov003_0229d33c[index];
    u16 *link = &gDuelState.players[side & 1].field[slot].effectHead;

    if (index >= DUEL_EFFECT_NODE_COUNT) {
        return -1;
    }
    while (*link) {
        link = &data_ov003_0229d344[*link].next;
    }
    *link = index;
    node->kind = (u8)(effect & 0xF);
    node->flags = (u8)((effect & 0xF0) >> 4);
    node->source = source;
    node->value = value;
    node->order = gDuelState.effectOrder;
    node->next = 0;
    return index;
}

s32 Duel_RegisterInstanceEffect(s32 instance, s32 effect, s32 source, s32 value)
{
    s32 index = Duel_FindFreeEffectNode();
    DuelEffectNode *node = &data_ov003_0229d33c[index];
    u16 *link = &data_ov003_0229c340[instance].head;

    if (index >= DUEL_EFFECT_NODE_COUNT) {
        return -1;
    }
    while (*link) {
        link = &data_ov003_0229d344[*link].next;
    }
    *link = index;
    node->kind = (u8)(effect & 0xF);
    node->flags = (u8)((effect & 0xF0) >> 4);
    node->source = source;
    node->value = value;
    node->order = gDuelState.effectOrder;
    node->next = 0;
    return index;
}
