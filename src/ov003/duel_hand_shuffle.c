// Command 79 carries a snapshot of the duel seed for the hand shuffle.
#pragma thumb on

#include "ov003/duel_hand_visibility.h"

#include "functions.h"
#include "ov003/duel_field_value.h"
#include "variables.h"

#define DUEL_COMMAND_SHUFFLE_HAND 79

void Duel_QueueHandShuffle(s32 side)
{
    u32 seed = gDuelState.randomSeed;

    Duel_QueueCommand(DUEL_COMMAND_SHUFFLE_HAND | (side ? DUEL_COMMAND_SIDE : 0), seed, seed >> 16, 0);
}
