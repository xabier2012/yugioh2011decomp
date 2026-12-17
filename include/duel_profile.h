#ifndef DUEL_PROFILE_H
#define DUEL_PROFILE_H

#include "save.h"

// Twelve-byte output of the enemy status reader after selector adjustment.
typedef struct {
    /* 0x00 */ u16 row;
    /* 0x02 */ u16 value;
    /* 0x04 */ u8 selector;
    /* 0x05 */ u8 weights[PROFILE_WEIGHT_COUNT];
    /* 0x0A */ u16 markerCid;
} OpponentStatus;

void DuelProfile_GetWeights(u8 *out);
void DuelProfile_ReadOpponentStatusByRow(s32 participantId, s32 row, OpponentStatus *out);
void DuelProfile_ReadOpponentStatus(s32 participantId, OpponentStatus *out);

#endif // DUEL_PROFILE_H
