#ifndef OV003_DUEL_FIELD_TRANSFER_H
#define OV003_DUEL_FIELD_TRANSFER_H

#include "ov003/duel_last_turn.h"

enum {
    FIELD_TO_HAND = 11,
    FIELD_TO_EXTRA_DECK = 12,
    FIELD_TO_DECK = 13,
    FIELD_TO_GRAVEYARD = 14,
    FIELD_TO_BANISHED = 15,
    DESTRUCTION_FLAGS = 0x10000002,
};

void Duel_QueueFieldTransfer(DuelEffectSource *source, u32 mask, s32 destination, u32 flags);
void Duel_QueueFieldMaskToGraveyard(DuelEffectSource *source, u32 mask);
void Duel_QueueTargetToGraveyard(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueTargetDestruction(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueTargetToDeck(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueFieldSlotToGraveyard(DuelEffectSource *source, s32 side, s32 slot);

#endif // OV003_DUEL_FIELD_TRANSFER_H
