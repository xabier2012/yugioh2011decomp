// The field scan tests each node against the card currently in the slot.
#pragma thumb on

#include "ov003/duel_field_resolver.h"

#define RESOLVED_TARGET_MARKER 0x1598
#define REPTILIANNE_SERVANT    0x21B2

BOOL Duel_IsTargetReaction(const DuelEffectNode *node, const s32 *cid)
{
    switch (node->kind) {
    case 2:
        return node->source == RESOLVED_TARGET_MARKER;
    case 10:
    case 11:
        return TRUE;
    case 6:
    case 7:
        if (*cid == REPTILIANNE_SERVANT && (u8)(node->source >> 8) <= 4) {
            break;
        }
        return (node->flags & 1) > 0;
    }
    return FALSE;
}
