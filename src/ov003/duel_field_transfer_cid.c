// Build the field transfer request for a cost without a live source slot.
#pragma thumb on

#include "ov003/duel_field_transfer.h"

#include "card.h"

void Duel_QueueFieldTransferByCid(s32 side, u32 mask, s32 destination, u32 flags, s32 cid)
{
    DuelEffectSource source = { 0 };

    source.cid = cid;
    source.side = side;
    source.slot = Card_GetInternalIdBit15(cid) ? 0 : 5;
    source.event = 0x24;
    Duel_QueueFieldTransfer(&source, mask, destination, flags);
}
