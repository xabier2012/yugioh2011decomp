#ifndef OV005_DUEL_AI_EFFECT_H
#define OV005_DUEL_AI_EFFECT_H

#include "types.h"

// Optional snapshots copied out after the final step.
typedef struct {
    u32 unk_00[0x24 / 4];
} DuelAIEffectResult;

typedef struct {
    u32 unk_00[0xFC / 4];
} DuelAIEffectDetails;

s32 DuelAI_RunEffectCheck(s32 side, s32 mode, s32 cid, s32 argument, s32 allowRetry,
                          DuelAIEffectResult *result, DuelAIEffectDetails *details);

#endif // OV005_DUEL_AI_EFFECT_H
