#ifndef OV003_DUEL_LAST_TURN_H
#define OV003_DUEL_LAST_TURN_H

#include "types.h"

typedef struct {
    /* 0x00 */ u16 cid;
    /* 0x02 */ u8 side;
    /* 0x03 */ u8 slot;
    /* 0x04 */ u8 event;
    /* 0x05 */ u8 unk_05[0x20 - 5];
    /* 0x20 */ struct {
        u32 instance : 9;
        u32 side : 1;
        u32 unk_10 : 1;
        u32 unk_11 : 21;
    } eventData;
} DuelEffectSource; // size 0x24

s32 Duel_CheckDropOffActivation(const DuelEffectSource *source, const void *context);
s32 Duel_CheckFiendComedianActivation(const DuelEffectSource *source, const void *context);
s32 Duel_CheckLastTurnActivation(const DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_LAST_TURN_H
