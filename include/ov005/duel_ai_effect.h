#ifndef OV005_DUEL_AI_EFFECT_H
#define OV005_DUEL_AI_EFFECT_H

#include "types.h"

// Optional snapshots copied out after the final step.
typedef struct {
    u32 unk_00[0x24 / 4];
} DuelAIEffectResult;

typedef struct {
    /* 0x00 */ s16 ownDeck : 8;
               s16 otherDeck : 8;
    /* 0x02 */ u16 ownCount : 3;
               u16 otherCount : 3;
               u16 ownGroup : 3;
               u16 otherGroup : 3;
               u16 unk_02 : 3;
               u16 priority : 1;
    /* 0x04 */ u8 unk_04[8];
    /* 0x0C */ s32 value;
    /* 0x10 */ s16 ownLP;
    /* 0x12 */ s16 otherLP;
    /* 0x14 */ s16 score;
    /* 0x16 */ s16 secondaryScore;
    /* 0x18 */ u8 unk_18[0xFC - 0x18];
} DuelAIEffectDetails;

u32 DuelAI_CompareEffectDetails(const DuelAIEffectDetails *next, const DuelAIEffectDetails *best);

s32 DuelAI_RunEffectCheck(s32 side, s32 mode, s32 cid, s32 argument, s32 allowRetry,
                          DuelAIEffectResult *result, DuelAIEffectDetails *details);

#endif // OV005_DUEL_AI_EFFECT_H
