#ifndef OV003_DUEL_FIELD_VALUE_H
#define OV003_DUEL_FIELD_VALUE_H

#include "ov003/duel_last_turn.h"

#define DUEL_COMMAND_SLOT_EFFECT 0x35
#define DUEL_COMMAND_FIELD_VALUE 0x39
#define DUEL_COMMAND_SIDE        0x8000
#define DUEL_FIELD_VALUE_ADD     0x100

void Duel_QueuePlayerEffect(s32 side, s32 cid, s32 effect, s32 instance);
void Duel_QueueSlotEffect(s32 side, s32 slot, u16 key, u16 effect, u16 value);
BOOL Duel_TryQueueSlotEffect(DuelEffectSource *source, s32 side, s32 slot, u16 key, u16 effect, u16 value);
void Duel_QueueFieldValue(s32 side, s32 zone, u32 value);
void Duel_QueueFieldValueAdd(s32 side, s32 zone, u32 value);
void Duel_ApplyFieldValue(void);

#endif // OV003_DUEL_FIELD_VALUE_H
