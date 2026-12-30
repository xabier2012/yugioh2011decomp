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

BOOL Duel_CheckFieldEffectWithOption(DuelEffectSource *source, s32 side, s32 slot, s32 mode, s32 option);
BOOL Duel_CheckFieldEffect(DuelEffectSource *source, s32 side, s32 slot, s32 mode);
BOOL Duel_CheckFieldEffectFromCard(s32 side, s32 slot, BOOL opposing, s32 cid, s32 sourceSlot, s32 mode);

void Duel_QueueHandToDeck(s32 side, s32 index, BOOL onTop);
void Duel_QueueZoneTransfer(s32 side, s32 zone, s32 instance, s32 owner, s32 destination,
                            s32 position, s32 flags);
void Duel_QueueFieldTransferByCid(s32 side, u32 mask, s32 destination, u32 flags, s32 cid);
void Duel_QueueFieldTransfer(DuelEffectSource *source, u32 mask, s32 destination, u32 flags);
void Duel_QueueFieldMaskToGraveyard(DuelEffectSource *source, u32 mask);
void Duel_QueueTargetToGraveyard(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueTargetDestruction(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueTargetToDeck(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueFieldSlotToGraveyard(DuelEffectSource *source, s32 side, s32 slot);
void Duel_QueueHandReturnAction(s32 side, s32 slot, s32 sourceSideXor, s32 cid);
void Duel_QueueFieldMaskToDeck(DuelEffectSource *source, u32 mask);
void Duel_QueueDeckReturnAction(s32 side, s32 slot, s32 sourceSideXor, s32 cid);

#endif // OV003_DUEL_FIELD_TRANSFER_H
