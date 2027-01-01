// A removed node may be referenced by a field slot, an instance or another node.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

#include "functions.h"
#include "variables.h"

s32 func_ov003_021b3944(DuelEffectNode *node);

// The original scan has no upper bound. Its callers reject indices from 256 on.
typedef struct {
    u16 kind : 4;
    u16 flags : 12;
    u8 padding[sizeof(DuelEffectNode) - sizeof(u16)];
} DuelEffectKind;

extern DuelEffectKind data_ov003_0229d33e[];

s32 Duel_FindFreeEffectNode(void)
{
    s32 index = 1;

    while (data_ov003_0229d33e[index].kind) {
        index++;
    }
    return index;
}

void Duel_RemoveEffectNode(s32 index, BOOL force)
{
    DuelEffectNode *node = &data_ov003_0229d33c[index];
    s32 next = node->next;
    s32 value = func_ov003_021b3944(node);
    s32 side, slot, i;

    // Some effects leave a replacement in the same list position.
    if (!force && value) {
        node->source = 0x0FA8; // Mystical Elf is the replacement key.
        node->kind = 3;
        node->flags = 0;
        node->value = value;
        return;
    }

    Duel_ClearMemory(node, sizeof(*node));
    for (side = 0; side < 2; side++) {
        for (slot = 0; slot <= 11; slot++) {
            if (gDuelState.players[side & 1].field[slot].effectHead == index) {
                gDuelState.players[side & 1].field[slot].effectHead = next;
            }
        }
    }
    for (i = 1; i < (s32)ARRAY_COUNT(gDuelState.instances); i++) {
        if (gDuelState.instances[i].effectHead == index) {
            gDuelState.instances[i].effectHead = next;
        }
    }
    for (i = 1; i < DUEL_EFFECT_NODE_COUNT; i++) {
        if (gDuelState.effects[i].next == index) {
            gDuelState.effects[i].next = next;
        }
    }
}

void Duel_ForceRemoveEffectNode(s32 index)
{
    Duel_RemoveEffectNode(index, TRUE);
}

void Duel_ClearLinksFromSlot(s32 side, s32 slot)
{
    s32 player, zone;

    for (player = 0; player < 2; player++) {
        for (zone = 0; zone <= 11; zone++) {
            s32 index = gDuelState.players[player & 1].field[zone].effectHead;
            while (index) {
                DuelEffectNode *node = &data_ov003_0229d33c[index];
                s32 next = node->next;
                if (node->kind >= DUEL_EFFECT_KIND_LIMIT && node->source == (u16)((u8)side | ((u8)slot << 8))) {
                    Duel_RemoveEffectNode(index, TRUE);
                }
                index = next;
            }
        }
    }
}
