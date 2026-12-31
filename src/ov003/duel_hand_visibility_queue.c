// A request to close the hand must respect effects that keep it revealed.
#pragma thumb on

#include "ov003/duel_hand_visibility.h"

#include "functions.h"
#include "ov003/duel_field_value.h"

#define DUEL_COMMAND_HAND_VISIBILITY 83

BOOL Duel_QueueHandVisibility(s32 side, BOOL visible)
{
    if (!visible) {
        visible = Duel_ShouldRevealHand(side);
    }
    if (visible != Duel_IsHandRevealed(side)) {
        Duel_QueueCommand(DUEL_COMMAND_HAND_VISIBILITY | (side ? DUEL_COMMAND_SIDE : 0), visible, 0, 0);
        return TRUE;
    }
    return FALSE;
}
