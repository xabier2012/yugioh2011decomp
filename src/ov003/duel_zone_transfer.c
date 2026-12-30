#pragma thumb on

#include "ov003/duel_field_transfer.h"

#include "functions.h"
#include "variables.h"

extern const DuelHandEntry *Duel_GetZoneCard(s32 side, s32 zone, s32 index);
extern void func_ov003_022391cc(s32 event, s32 value);

void Duel_QueueHandToDeck(s32 side, s32 index, BOOL onTop)
{
    const DuelHandEntry *card = Duel_GetZoneCard(side, FIELD_TO_HAND, index);

    Duel_QueueZoneTransfer(side, FIELD_TO_HAND, card->instanceLow + (card->instanceHigh << 1),
                           card->instanceLow, FIELD_TO_DECK, !onTop, 0);
    func_ov003_022391cc(0x26, 0);
}

// Both ends of command 62 use a one-bit side, five-bit zone and ten-bit value.
void Duel_QueueZoneTransfer(s32 side, s32 zone, s32 instance, s32 owner, s32 destination,
                            s32 position, s32 flags)
{
    func_ov003_021c3bc8(62, (side & 1) | ((zone & 31) << 1) | ((instance & 1023) << 6),
                       (owner & 1) | ((destination & 31) << 1) | ((position & 1023) << 6), flags);
}
