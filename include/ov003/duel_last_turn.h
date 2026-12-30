#ifndef OV003_DUEL_LAST_TURN_H
#define OV003_DUEL_LAST_TURN_H

#include "types.h"

typedef struct {
    /* 0x00 */ u16 cid;
    /* 0x02 */ u8 side;
    /* 0x03 */ u8 slot;
    /* 0x04 */ u8 event;
    /* 0x05 */ u8 effectKind;
    /* 0x06 */ u8 targetSideXor;
    /* 0x07 */ u8 unk_07[5];
    /* 0x0C */ u16 instance;
    /* 0x0E */ u8 unk_0E[2];
    /* 0x10 */ u8 targetCount;
    /* 0x11 */ u8 hasFieldChoice;
    /* 0x12 */ u16 choiceCount;
    /* 0x14 */ u16 choices[6];
    /* 0x20 */ union {
        u32 eventWord;
        struct {
            u32 instance : 9;
            u32 side : 1;
            u32 unk_10 : 1;
            u32 unk_11 : 7;
            u32 otherSide : 1;
            u32 unk_19 : 13;
        } eventData;
    };
} DuelEffectSource; // size 0x24

s32 Duel_CheckDropOffActivation(const DuelEffectSource *source, const void *context);
s32 Duel_CheckFiendComedianActivation(const DuelEffectSource *source, const void *context);
s32 Duel_CheckLastTurnTarget(const DuelEffectSource *source, s32 side, s32 slot);
s32 Duel_CheckLastTurnActivation(const DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_LAST_TURN_H
