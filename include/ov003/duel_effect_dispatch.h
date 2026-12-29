#ifndef OV003_DUEL_EFFECT_DISPATCH_H
#define OV003_DUEL_EFFECT_DISPATCH_H

#include "ov003/duel_last_turn.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x70];
    /* 0x70 */ s32 stage;
    /* 0x74 */ s32 keptSlot;
} DuelEffectDispatch;

extern DuelEffectDispatch gDuelEffectDispatch;

void Duel_BeginEffectBatch(void);
void Duel_EndEffectBatch(void);
s32 Duel_ResolveDreadmaster(DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_EFFECT_DISPATCH_H
