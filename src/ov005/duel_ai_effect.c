// Run an effect check to completion for callers that need the result immediately.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

typedef struct {
    /* 0x000 */ s16 phase;
    /* 0x002 */ u8 unk_002[0x1C - 2];
    /* 0x01C */ DuelAIEffectResult result;
    /* 0x040 */ u8 unk_040[0x270 - 0x40];
    /* 0x270 */ DuelAIEffectDetails details;
} DuelAIEffectState;

extern s32 DuelAI_StepEffectCheck(s32 side, s32 mode, s32 cid, s32 argument, s32 arg4,
                                  DuelAIEffectState *state);

s32 DuelAI_RunEffectCheck(s32 side, s32 mode, s32 cid, s32 argument, s32 arg4,
                          DuelAIEffectResult *result, DuelAIEffectDetails *details)
{
    DuelAIEffectState state = {0};
    s32 status;

    do {
        status = DuelAI_StepEffectCheck(side, mode, cid, argument, arg4, &state);
    } while (status < 0);
    if (result) {
        *result = state.result;
    }
    if (details) {
        *details = state.details;
    }
    return status;
}
