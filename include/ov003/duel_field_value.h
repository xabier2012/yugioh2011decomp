#ifndef OV003_DUEL_FIELD_VALUE_H
#define OV003_DUEL_FIELD_VALUE_H

#include "ov003/duel_last_turn.h"

#define DUEL_COMMAND_SLOT_EFFECT 0x35
#define DUEL_COMMAND_FIELD_VALUE 0x39
#define DUEL_COMMAND_SIDE        0x8000
#define DUEL_FIELD_VALUE_ADD     0x100

typedef struct {
    u16 command;
    u16 argument;
    u16 low;
    u16 high;
} DuelValueCommand;

typedef struct {
    u8 unk_00[0xC];
    s32 active;
} DuelCommandControl;

extern DuelValueCommand data_ov003_02299b60;
extern DuelCommandControl data_ov003_0229a360;

void func_ov003_021a04dc(void);
void func_ov003_0219c99c(s32 event, s32 arg1, s32 arg2, s32 arg3);

void Duel_ApplySlotEffect(void);
void Duel_QueuePlayerEffect(s32 side, s32 cid, s32 effect, s32 instance);
void Duel_QueueSlotEffect(s32 side, s32 slot, u16 key, u16 effect, u16 value);
BOOL Duel_TryQueueSlotEffect(DuelEffectSource *source, s32 side, s32 slot, u16 key, u16 effect, u16 value);
void Duel_QueueFieldValue(s32 side, s32 zone, u32 value);
void Duel_QueueFieldValueAdd(s32 side, s32 zone, u32 value);
void Duel_ApplyFieldValue(void);

#endif // OV003_DUEL_FIELD_VALUE_H
