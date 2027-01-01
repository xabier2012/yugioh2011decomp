#ifndef OV003_DUEL_EFFECT_DISPATCH_H
#define OV003_DUEL_EFFECT_DISPATCH_H

#include "ov003/duel_last_turn.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x70];
    /* 0x70 */ s32 stage;
    /* 0x74 */ union {
        s32 keptSlot;
        s32 handBeforeDraw;
        s32 handIndex;
    };
    /* 0x78 */ u32 unk_78;
    /* 0x7C */ s32 costStep;
} DuelEffectDispatch;

extern DuelEffectDispatch gDuelEffectDispatch;

void Duel_BeginEffectBatch(void);
void Duel_EndEffectBatch(void);
void Duel_QueueDeckInstance(s32 side, s32 instance);
void Duel_QueueDeckReveal(s32 side);
s32 Duel_ResolveArchfiendsOath(DuelEffectSource *source, const void *context);
s32 Duel_ResolveDDDesignator(DuelEffectSource *source, const void *context);
s32 Duel_ResolveDreadmaster(DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_EFFECT_DISPATCH_H
