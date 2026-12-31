// Prepare a hand summon and compare simulated variants against the previous result.
#pragma thumb on

#include "card.h"
#include "ov005/duel_ai_summon.h"
#include "variables.h"

// Minimum printed level for action 2, independent of the tribute estimate.
#define AI_HAND_ACTION_MIN_LEVEL 5
#if AI_HAND_ACTION_MIN_LEVEL < 1 || AI_HAND_ACTION_MIN_LEVEL > 12
#error AI_HAND_ACTION_MIN_LEVEL must be between 1 and 12
#endif

typedef struct {
    /* 0x00 */ u8 unk_00[0x34];
    /* 0x34 */ DuelAISummonSearch search;
} DuelAIHandWork;

extern DuelAIHandWork data_ov003_022c34ec;

s32 func_ov005_022d6d2c(s32 side, s32 instance, s32 mode, s32 selection);
s32 func_ov005_022d707c(s32 side, s32 instance, s32 count, u16 *tributes, s32 sourceCid);
BOOL func_ov005_0230c068(s32 side, s32 zone, s32 index, s32 instance, s32 arg4, s32 count, u16 *tributes,
                        s32 sourceCid, s32 argument, DuelAISummonCandidate *candidate, BOOL useSource, s32 option,
                        u32 flags);

#define CURRENT (&((DuelAISummonWork *)data_ov003_0229deac)->details)

BOOL DuelAI_TryHandSummonVariant(s32 side, s32 sourceCid, s32 instance, s32 argument, DuelAISummonCandidate *candidate,
                                 DuelAISummonPlan *plan, const DuelAIEffectDetails *previous, u32 flags)
{
    if (sourceCid > 0) {
        if (func_ov005_0230c068(side, -1, -1, instance, 0, plan->tributeCount, plan->tributes, sourceCid, argument,
                               candidate, TRUE, 0, flags | 1)
            && (!previous || DuelAI_CompareEffectDetails(CURRENT, previous) > 1)) {
            return TRUE;
        }
    } else {
        if (func_ov005_0230c068(side, -1, -1, instance, 0, plan->tributeCount, plan->tributes, 0, argument,
                               candidate, FALSE, plan->option, flags | 1)
            && (!previous || DuelAI_CompareEffectDetails(CURRENT, previous) > 1)) {
            return TRUE;
        }
    }
    if (previous) {
        data_ov003_022c33b4 = *previous;
    }
    return FALSE;
}

BOOL DuelAI_PrepareHandSummonAction(s32 side, s32 cid, s32 instance, s32 action, DuelAISummonPlan *plan, s32 mode)
{
    if (data_ov003_022c34ec.search.actions & (1 << action)) {
        plan->cid = action != 1 ? func_ov005_022d6d2c(side, instance, plan->mode, action == 2) : 0;
        plan->tributeCount = DuelAI_EstimateSummonTributes(side, instance, 0, plan->cid);
        // Action 0 without a source returns success here. The simulation skips it.
        if (action > 0 || plan->cid) {
            switch (action) {
            case 0:
                if (!plan->cid) {
                    return FALSE;
                }
                break;
            case 1:
                if (plan->tributeCount || plan->cid) {
                    return FALSE;
                }
                break;
            case 2:
                if (Card_GetLevel(cid) < AI_HAND_ACTION_MIN_LEVEL) {
                    return FALSE;
                }
                break;
            }
            if (plan->option) {
                if (plan->option != plan->tributeCount) {
                    return FALSE;
                }
                plan->tributeCount = 0;
            }
            if (plan->tributeCount) {
                plan->tributeCount = func_ov005_022d707c(side, instance, plan->tributeCount, plan->tributes, plan->cid);
                if (!plan->tributeCount) {
                    return FALSE;
                }
            }
        }
        return TRUE;
    }
    return FALSE;
}
