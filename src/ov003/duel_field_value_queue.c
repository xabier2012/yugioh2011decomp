// Pack a field effect value into the two payload halfwords of command 57.
#pragma thumb on

#include "ov003/duel_field_value.h"

#include "functions.h"

void Duel_QueueFieldValue(s32 side, s32 zone, u32 value)
{
    Duel_QueueCommand(DUEL_COMMAND_FIELD_VALUE | (side ? DUEL_COMMAND_SIDE : 0),
                        zone & 0xFF, value, value >> 16);
}

void Duel_QueueFieldValueAdd(s32 side, s32 zone, u32 value)
{
    Duel_QueueCommand(DUEL_COMMAND_FIELD_VALUE | (side ? DUEL_COMMAND_SIDE : 0),
                        (zone & 0xFF) | DUEL_FIELD_VALUE_ADD, value, value >> 16);
}
