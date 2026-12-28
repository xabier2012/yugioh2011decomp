#ifndef OV003_DUEL_FIELD_VALUE_H
#define OV003_DUEL_FIELD_VALUE_H

#include "types.h"

#define DUEL_COMMAND_FIELD_VALUE 0x39
#define DUEL_COMMAND_SIDE        0x8000
#define DUEL_FIELD_VALUE_ADD     0x100

void Duel_QueueFieldValue(s32 side, s32 zone, u32 value);
void Duel_QueueFieldValueAdd(s32 side, s32 zone, u32 value);
void Duel_ApplyFieldValue(void);

#endif // OV003_DUEL_FIELD_VALUE_H
