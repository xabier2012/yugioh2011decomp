// Choose a search path on the first update and resume it until it finishes.
#pragma thumb on

#include "ov003/duel_target_list.h"
#include "ov005/duel_ai_target.h"

#include "card.h"
#include "variables.h"

extern void Duel_ClearMemory(void *dest, u32 size);
extern BOOL DuelAI_IsTargetAvailable(DuelAITargetWork *work, s32 index);
extern s32 func_ov005_02362048(s32 side, s32 count, s32 mode, DuelAITargetWork *work, u32 param, s32 flags, DuelAIFallback *state);
extern s32 func_ov005_023627c8(s32 side, s32 count, s32 mode, DuelAITargetWork *work, u32 param, s32 flags, DuelAIFallback *state);

s32 DuelAI_StepTargetFallback(s32 side, s32 count, s32 mode, DuelAITargetWork *work, u32 param, s32 flags, DuelAIFallback *state)
{
    s32 index;

    if (state->stage == 0) {
        s32 available = 0;
        BOOL hasMonster = FALSE;
        s32 i;

        Duel_ClearMemory(state, sizeof(*state));
        for (i = 0; i < count; i++) {
            if (DuelAI_IsTargetAvailable(work, i)) {
                available++;
                if (Card_GetInternalIdBit15(DuelAI_GetTargetCid(i))) {
                    hasMonster = TRUE;
                    break;
                }
            }
        }
        if (available == 0 && gDuelTargetList.kind > 39 && gDuelTargetList.kind <= 71 && gDuelState.queryAnswer != 0) {
            return -1;
        }
        if (hasMonster) {
            state->stage = 2;
        } else {
            state->stage = 1;
        }
    }
    if (state->stage == 1) {
        index = func_ov005_02362048(side, count, mode, work, param, flags, state);
    } else {
        index = func_ov005_023627c8(side, count, mode, work, param, flags, state);
    }
    if (index >= -1) {
        state->stage = 0;
    }
    return index;
}

s32 DuelAI_RunTargetFallback(s32 side, s32 count, s32 mode, DuelAITargetWork *work, u32 param, s32 flags)
{
    DuelAIFallback state = { 0 };
    s32 index;

    do {
        index = DuelAI_StepTargetFallback(side, count, mode, work, param, flags, &state);
    } while (index < -1);
    return index;
}
