// Card of Sanctity checks both the hand and the field before paying its cost.
#pragma thumb on

#include "ov003/duel_sanctity.h"

#include "ov003/duel_draw.h"
#include "variables.h"

// Set to zero to allow an empty field. Any other cards must still be removable.
#define SANCTITY_REQUIRE_FIELD 1

extern BOOL Duel_CanBanish(s32 side);
extern BOOL Duel_CheckFieldBanish(s32 side, s32 slot, s32 mode);

BOOL Duel_CheckSanctityActivation(const DuelEffectSource *source, const void *context)
{
    s32 hand, fields, i;

    if (!Duel_CanDraw(source->side, 2)) {
        return FALSE;
    }
    if (!Duel_SkipsActivationCost(source)) {
        if (!Duel_CanBanish(source->side)) {
            return FALSE;
        }
        hand = Duel_CountOtherHandCards(source, source->side);
        if (!hand) {
            return FALSE;
        }
        if (hand != Duel_CountBanishableHandCards(source)) {
            return FALSE;
        }
        fields = 0;
        for (i = 0; i <= 10; i++) {
            if (gDuelState.players[source->side & 1].field[i].cid
                && source->instance != gDuelState.players[source->side & 1].field[i].instanceLow
                    + (gDuelState.players[source->side & 1].field[i].instanceHigh << 1)) {
                if (!Duel_CheckFieldBanish(source->side, i, 0)) {
                    return FALSE;
                }
                fields++;
            }
        }
        return !SANCTITY_REQUIRE_FIELD || fields > 0;
    }
    return TRUE;
}
