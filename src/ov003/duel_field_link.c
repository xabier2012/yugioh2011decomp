// Match a field link by the side and zone of its source.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

#include "variables.h"

BOOL Duel_HasFieldLink(s32 sourceSide, s32 sourceZone, s32 side, s32 zone)
{
    s32 index = gDuelState.players[side & 1].field[zone].effectHead;

    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];
        BOOL linked;

        index = node->next;
        // Kinds 6 and 7 need the low flag bit. Kinds 10 through 15 always link.
        linked = node->kind >= 10;
        switch (node->kind) {
        case 6:
        case 7:
            if ((node->flags & 1) > 0) {
                linked = TRUE;
            }
            break;
        }
        if (linked) {
            s32 slot = (u8)(node->source >> 8);
            s32 owner = (u8)node->source;

            if (owner == sourceSide && slot == sourceZone) {
                return TRUE;
            }
        }
    }
    return FALSE;
}

s32 Duel_CountFieldLinks(s32 sourceSide, s32 sourceZone)
{
    s32 count = 0;
    s32 side;
    s32 zone;

    for (side = 0; side < 2; side++) {
        DuelPlayerState *player = &gDuelState.players[side & 1];

        for (zone = 0; zone <= 10; zone++) {
            if (player->field[zone].cid) {
                count += Duel_HasFieldLink(sourceSide, sourceZone, side, zone);
            }
        }
    }
    return count;
}

// The kind lookup includes links that Duel_HasFieldLink skips.
s32 Duel_GetFieldLinkKind(s32 side, s32 zone, s32 sourceSide, s32 sourceZone)
{
    s32 index;

    if (zone <= 10 && !gDuelState.players[side & 1].field[zone].cid) {
        return 0;
    }
    index = gDuelState.players[side & 1].field[zone].effectHead;
    while (index) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];

        index = node->next;
        if (node->kind >= DUEL_EFFECT_KIND_LIMIT) {
            s32 slot = (u8)(node->source >> 8);
            s32 owner = (u8)node->source;

            if (owner == sourceSide && slot == sourceZone) {
                return node->kind;
            }
        }
    }
    return 0;
}
