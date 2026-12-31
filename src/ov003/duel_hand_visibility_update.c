// Reconcile the active player's hand first. Queue at most one change per call.
#pragma thumb on

#include "ov003/duel_hand_visibility.h"

#include "variables.h"

#define HAND_ZONE 11
#define HAND_SHUFFLE_BIT 2

BOOL Duel_UpdateHandVisibility(void)
{
    s32 side, i;

    for (i = 0; i < 2; i++) {
        side = gDuelState.activeSide ^ i;

        if (Duel_ShouldRevealHand(side)) {
            if (Duel_QueueHandVisibility(side, TRUE)) {
                return TRUE;
            }
        } else {
            if (Duel_QueueHandVisibility(side, FALSE)) {
                return TRUE;
            }
            if ((gDuelState.players[side & 1].field[HAND_ZONE].flags >> HAND_SHUFFLE_BIT) & 1) {
                Duel_QueueHandShuffle(side);
                return TRUE;
            }
        }
    }
    return FALSE;
}
