// Prepare the pending field transfer. A later update moves the cards.
#pragma thumb on

#include "ov003/duel_field_transfer.h"

#include "variables.h"

void Duel_QueueFieldTransfer(DuelEffectSource *source, u32 mask, s32 destination, u32 flags)
{
    if (mask == 0) {
        gDuelState.unk_1698 = 0;
        gDuelState.unk_1694 = 0;
        return;
    }
    gDuelFieldSelection.transferSource = *source;
    gDuelState.transferMask |= mask;
    gDuelFieldSelection.destination = destination;
    gDuelFieldSelection.transferFlags = flags;
    gDuelFieldSelection.transferPending = TRUE;
    if (gDuelResponse.unk_28 != 0) {
        gDuelFieldSelection.transferFlags |= 0x08000000;
    }
}
