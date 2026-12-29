// Queue a field mask using the same transfer flags as a single selected card.
#pragma thumb on

#include "ov003/duel_field_transfer.h"

void Duel_QueueFieldMaskToGraveyard(DuelEffectSource *source, u32 mask)
{
    Duel_QueueFieldTransfer(source, mask, FIELD_TO_GRAVEYARD, 2);
}
