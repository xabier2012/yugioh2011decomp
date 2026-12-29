// Field action 4 builds a source, while the mask helper uses the caller's source.
#pragma thumb on

#include "ov003/duel_field_transfer.h"

#include "card.h"

void Duel_QueueFieldMaskToDeck(DuelEffectSource *source, u32 mask)
{
    Duel_QueueFieldTransfer(source, mask, FIELD_TO_DECK, 0);
}

void Duel_QueueDeckReturnAction(s32 side, s32 slot, s32 sourceSideXor, s32 cid)
{
    u32 mask = 1u << (side * 16 + slot);
    DuelEffectSource source = { 0 };

    source.cid = cid;
    source.side = side ^ sourceSideXor;
    source.slot = Card_GetInternalIdBit15(cid) ? 0 : 5;
    source.event = 0x24;
    Duel_QueueFieldTransfer(&source, mask, FIELD_TO_DECK, 0);
}
