// One bit per field slot, with the second player's slots starting at bit 16.
#pragma thumb on

#include "ov003/duel_field_transfer.h"

#include "card_lists.h"
#include "variables.h"

void Duel_QueueTargetToGraveyard(DuelEffectSource *source, s32 side, s32 slot)
{
    Duel_QueueFieldTransfer(source, 1u << (side * 16 + slot), FIELD_TO_GRAVEYARD, 2);
}

void Duel_QueueTargetDestruction(DuelEffectSource *source, s32 side, s32 slot)
{
    Duel_QueueFieldTransfer(source, 1u << (side * 16 + slot), FIELD_TO_GRAVEYARD, DESTRUCTION_FLAGS);
}

// Extra Deck monsters go back to a different pile.
void Duel_QueueTargetToDeck(DuelEffectSource *source, s32 side, s32 slot)
{
    u32 mask = 1u << (side * 16 + slot);
    DuelPlayerState *player = &gDuelState.players[side & 1];
    s32 cid = player->field[slot].cid;
    s32 destination = Card_IsExtraDeckMonster(cid) ? FIELD_TO_EXTRA_DECK : FIELD_TO_DECK;

    Duel_QueueFieldTransfer(source, mask, destination, 2);
}

void Duel_QueueFieldSlotToGraveyard(DuelEffectSource *source, s32 side, s32 slot)
{
    gDuelState.unk_1698 = 0;
    gDuelState.unk_1694 = 0;
    if (slot <= 10) {
        Duel_QueueFieldTransfer(source, 1u << (side * 16 + slot), FIELD_TO_GRAVEYARD, 10);
    }
}
