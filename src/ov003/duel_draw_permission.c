// Check draw restrictions and the recipient's remaining deck.
#pragma thumb on

#include "ov003/duel_draw.h"

#include "ov003/duel_field_transfer.h"
#include "variables.h"

#define PROTECTOR_OF_THE_SANCTUARY 0x178B
#define POWER_BATON 0x0DBF
#define PENALTY_GAME 0x1885

extern s32 Duel_CountActiveFieldCopies(s32 side, s32 cid, s32 excludedSlot);
extern BOOL Duel_HasZoneEffect(s32 side, s32 zone, s32 cid);
extern BOOL Duel_HasZoneEffectValue(s32 side, s32 zone, s32 cid, s32 value);

BOOL Duel_CanDraw(s32 player, s32 count)
{
    s32 side = player ^ (count < 0);

    // Protector of the Sanctuary only blocks the opponent outside the Draw Phase.
    if (gDuelState.phase && Duel_CountActiveFieldCopies(1 - side, PROTECTOR_OF_THE_SANCTUARY, -1)) {
        return FALSE;
    }
    if (Duel_HasZoneEffect(side, FIELD_TO_HAND, POWER_BATON)) {
        return FALSE;
    }
    if (!gDuelState.phase && Duel_HasZoneEffectValue(side, FIELD_TO_HAND, PENALTY_GAME, 0)) {
        return FALSE;
    }

    if (count < 0) {
        return gDuelState.players[side & 1].deckCount >= -count;
    }
    return gDuelState.players[side & 1].deckCount >= count;
}
