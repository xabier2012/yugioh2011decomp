#ifndef OV003_DUEL_LAST_TURN_H
#define OV003_DUEL_LAST_TURN_H

#include "types.h"

// Prefix of a 36-byte effect entry.
typedef struct {
    /* 0x00 */ u16 cid;
    /* 0x02 */ u8 side;
    /* 0x03 */ u8 slot;
} DuelEffectSource;

s32 Duel_CheckLastTurnActivation(const DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_LAST_TURN_H
