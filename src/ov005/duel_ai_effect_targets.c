// Build the target list on the first update and resume the same search if pending.
#pragma thumb on

#include "ov003/duel_target_list.h"
#include "ov005/duel_ai_target.h"

#include "variables.h"

// Require this many candidate rows before considering Reinforcement of the Army.
// Zero keeps the original single-target check.
#define AI_REINFORCEMENT_MIN_ROWS 0

// Exact-count modes can relax the requested count on their second pass.
#define AI_ALLOW_SHORT_RETRY 1

#if AI_REINFORCEMENT_MIN_ROWS < 0 || AI_REINFORCEMENT_MIN_ROWS > 128
#error AI_REINFORCEMENT_MIN_ROWS must be between 0 and 128
#endif

enum { REINFORCEMENT_OF_THE_ARMY = 5328 };

extern u8 data_ov003_02299458[0x4B0];
extern u8 data_ov003_02299908[0x258];

extern void Duel_ClearMemory(void *dest, u32 size);
extern s32 func_ov005_022dc070(s32 slot);
extern void func_ov005_022dc134(s32 slot);
extern void func_ov005_0235b374(s32 side, s32 cid, s32 argument, s32 mode);
extern s32 func_ov005_02367ad8(s32 side, s32 cid, s32 argument, s32 limit, s32 retry, BOOL flexible,
                               DuelAIEffectState *state);
extern s32 func_ov005_02367c00(s32 side, s32 mode, s32 cid, s32 retry);

s32 DuelAI_SearchEffectTargets(s32 side, s32 mode, s32 cid, s32 argument, s32 retry, DuelAIEffectState *state)
{
    s32 status = -1;

    if (state->subphase == 0) {
        Duel_ClearMemory(data_ov003_02299458, sizeof(data_ov003_02299458));
        Duel_ClearMemory(data_ov003_02299908, sizeof(data_ov003_02299908));
        if (mode == 6 || mode == 74 || (mode > 6 && mode <= 38) || (mode > 39 && mode <= 71) || mode == 72) {
            gDuelState.queryAnswer = 0;
        }
        state->targetSlot = func_ov005_022dc070(-1);
        func_ov005_0235b374(side, cid, argument, mode);
        state->limit = Duel_GetTargetSelectionLimit();
        if (mode == 6 || mode == 74 || (mode > 39 && mode <= 71)) {
            if (state->limit == 0) {
                status = 0;
            } else if (AI_REINFORCEMENT_MIN_ROWS && mode == 6 && cid == REINFORCEMENT_OF_THE_ARMY
                       && gDuelTargetList.count < AI_REINFORCEMENT_MIN_ROWS) {
                status = 0;
            }
        } else if (mode > 6 && mode <= 38) {
            if (state->limit == 0) {
                status = 0;
            } else {
                state->required = mode - 6;
                if (AI_ALLOW_SHORT_RETRY && retry && state->limit < state->required) {
                    state->required = state->limit;
                }
                if (state->limit < state->required) {
                    status = 0;
                }
            }
        }
        if (status < 0) {
            state->subphase++;
        }
    } else {
        func_ov005_022dc134(state->targetSlot);
    }
    if (state->subphase) {
        if (mode == 6 || mode == 74) {
            status = DuelAI_SelectOneTarget(side, cid, argument, retry, state);
            if (status >= -1) {
                status = status >= 0;
            }
        } else if (mode > 6 && mode <= 38) {
            status = func_ov005_02367ad8(side, cid, argument, state->limit, retry, FALSE, state);
            if (status >= -1) {
                status = status == state->required;
            }
        } else if (mode > 39 && mode <= 71) {
            status = func_ov005_02367ad8(side, cid, argument, state->limit, retry, TRUE, state);
            if (status >= -1) {
                status = status >= 1;
            }
        } else if (mode == 72) {
            status = func_ov005_02367ad8(side, cid, argument, state->limit, retry, TRUE, state);
            if (status >= -1) {
                status = status >= 0;
            }
        } else if (mode >= 76) {
            status = func_ov005_02367c00(side, mode, cid, retry) > 0;
        }
    }
    func_ov005_022dc070(state->targetSlot);
    if (status >= 0) {
        func_ov005_022dc134(-1);
        state->subphase = 0;
    }
    return status;
}
