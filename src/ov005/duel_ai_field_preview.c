// The AI previews one targeted monster during field evaluation.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

#define FIELD_PREVIEW_ID 20007

BOOL DuelAI_BeginSimulation(s32 id);
BOOL func_ov005_02359bc4(s32 cid, BOOL resolve);
BOOL func_ov005_02359b80(s32 cid, BOOL resolve);
void func_ov005_023080e0(s32 side, s32 arg1, s32 arg2, s32 cid, s32 instance, s32 mode,
                         s32 arg6, s32 arg7, s32 sourceCid, s32 arg9, void *arg10, s32 arg11,
                         s32 arg12, s32 arg13, s32 arg14);

BOOL DuelAI_HasSingleTarget(const DuelAICandidate *card)
{
    return card != NULL && card->targetCount == 1;
}

// Reuse the simulation when the caller has already started one for another target.
BOOL DuelAI_PreviewFieldTarget(s32 side, s32 targetCid, s32 instance, s32 sourceCid, BOOL started)
{
    s32 mode = -1;

    if (!started) {
        started = DuelAI_BeginSimulation(FIELD_PREVIEW_ID);
    }
    if (func_ov005_02359bc4(sourceCid, TRUE)) {
        mode = 1;
    } else if (func_ov005_02359b80(sourceCid, TRUE)) {
        mode = 0;
    }
    func_ov005_023080e0(side, -1, -1, targetCid, instance, mode, 0, 0, sourceCid, 0, NULL, 1, 4, 0, 0);
    return started;
}
