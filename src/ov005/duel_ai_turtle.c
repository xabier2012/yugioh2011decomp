#pragma thumb on

#include "ov005/duel_ai_rules.h"

// The evaluator reads the side from the first halfword of the caller's state.
// Each flag bypasses one card check in the Catapult Turtle damage estimate.

extern BOOL func_ov005_0230f1d5_unk(const s16 *side, BOOL skipTurtle, BOOL skipGate);

BOOL DuelAI_CheckTurtleFusion(const s16 *side)
{
    return func_ov005_0230f1d5_unk(side, FALSE, FALSE);
}

BOOL DuelAI_CheckFusionWithoutTurtle(const s16 *side)
{
    return func_ov005_0230f1d5_unk(side, TRUE, FALSE);
}

BOOL DuelAI_CheckFusionWithoutGate(const s16 *side)
{
    return func_ov005_0230f1d5_unk(side, FALSE, TRUE);
}
