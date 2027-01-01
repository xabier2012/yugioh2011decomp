#pragma thumb on

#include "ov003/duel_zone_move.h"

#include "functions.h"
#include "ov003/duel_field_value.h"

void Duel_QueueFieldZone(s32 side, s32 zone)
{
    Duel_QueueCommand(40 | (side ? DUEL_COMMAND_SIDE : 0), zone, 0, 0);
}
