// Single and multiple target selection. A pending search can resume on the next update.
#pragma thumb on

#include "ov003/duel_target_list.h"
#include "ov005/duel_ai_target.h"

#include "variables.h"

// Zero keeps the original limit. Exact-count effects always use their own requirement.
#define AI_FLEXIBLE_TARGET_CAP 0

// Skip further copies of a selected card only for Dreadmaster's optional picks.
#define AI_DREADMASTER_DISTINCT_TARGETS 0

#if AI_FLEXIBLE_TARGET_CAP < 0 || AI_FLEXIBLE_TARGET_CAP > 128
#error AI_FLEXIBLE_TARGET_CAP must be between 0 and 128
#endif

enum { INFERNAL_FLAME_EMPEROR = 6368, DREADMASTER = 6661 };

enum {
    TARGET_PENDING = -2,
    TARGET_NONE = -1,
};

extern s32 func_ov003_021ae4ac(s32 side);
extern void func_ov005_0235b43c(DuelAITargetWork *work, s32 side, s32 cid, s32 argument);
extern BOOL func_ov005_02368b40(s32 side, s32 cid, s32 index, s32 flags, s32 argument,
                                DuelAITargetWork *work, EffectRequest *request);
extern s32 func_ov005_02363aac(s32 side, s32 cid, s32 argument, s32 flags, DuelAITargetSearch *search);

s32 DuelAI_ChooseTarget(s32 side, s32 cid, s32 argument, s32 flags, DuelAITargetSearch *search)
{
    s32 index = TARGET_PENDING;

    if (search->stage == 0) {
        index = func_ov005_02363aac(side, cid, argument, flags, search);
        if (index >= TARGET_NONE) {
            return index;
        }
        search->stage++;
    }
    if (search->stage > 0) {
        index = DuelAI_StepTargetFallback(side, search->count, search->mode, &search->work, search->unk_08, flags, &search->fallback);
        if (index >= TARGET_NONE) {
            search->stage = 0;
        }
    }
    return index;
}

s32 DuelAI_SelectOneTarget(s32 side, s32 cid, s32 argument, s32 flags, DuelAIEffectState *selection)
{
    s32 index;

    if (selection->stage == 0) {
        if (gDuelTargetList.count == 0) {
            return TARGET_NONE;
        }
        selection->stage++;
    }
    if (selection->stage > 0) {
        index = DuelAI_ChooseTarget(side, cid, argument, flags, &selection->search);
        if (index < TARGET_NONE) {
            return TARGET_PENDING;
        }
        selection->stage = 0;
        if (index >= 0) {
            Duel_SetTargetIndex(index);
            Duel_SetTargetRank(index, 1);
            gDuelState.queryAnswer = 1;
        }
        return index;
    }
    return TARGET_PENDING;
}

s32 DuelAI_SelectMultipleTargets(s32 side, s32 cid, s32 argument, s32 limit, s32 retry, BOOL flexible,
                                 DuelAIEffectState *state)
{
    s32 count = gDuelTargetList.count;
    s32 index;
    s32 i;

    if (flexible && cid == INFERNAL_FLAME_EMPEROR) {
        count = func_ov003_021ae4ac(1 - side);
    }
    if (state->stage == 0) {
        state->stage++;
    }
    limit = limit < count ? limit : count;
    if (flexible && limit <= 1) {
        limit = 1;
    }
    if (AI_FLEXIBLE_TARGET_CAP && flexible && limit > AI_FLEXIBLE_TARGET_CAP) {
        limit = AI_FLEXIBLE_TARGET_CAP;
    }
    if (state->stage > 0) {
        index = DuelAI_ChooseTarget(side, cid, argument, retry, &state->search);
        if (index < TARGET_NONE) {
            return TARGET_PENDING;
        }
        if (index >= 0) {
            Duel_SetTargetIndex(index);
            Duel_SetTargetRank(index, state->stage);
            gDuelState.queryAnswer = state->stage;
            state->stage++;
            if (state->stage <= limit) {
                // Refresh exclusions only on the first pass. Both passes skip ranked rows.
                if (!retry) {
                    DuelAITargetWork work = { 0 };

                    func_ov005_0235b43c(&work, side, cid, argument);
                    for (i = 0; i < count; i++) {
                        BOOL blocked = func_ov005_02368b40(side, cid, i, 0, argument, &work,
                                                          data_ov003_022c432c.current);

                        Duel_SetTargetBlocked(i, blocked);
                    }
                }
                for (i = 0; i < count; i++) {
                    if (Duel_GetTargetRank(i)) {
                        Duel_SetTargetBlocked(i, TRUE);
                        if (AI_DREADMASTER_DISTINCT_TARGETS && flexible && cid == DREADMASTER) {
                            s32 picked = DuelAI_GetTargetCid(i);
                            s32 j;

                            // The refresh can clear exclusions from an earlier pick.
                            for (j = 0; j < count; j++) {
                                if (DuelAI_GetTargetCid(j) == picked) {
                                    Duel_SetTargetBlocked(j, TRUE);
                                }
                            }
                        }
                    }
                }
                return TARGET_PENDING;
            }
            state->stage = 0;
            return limit;
        } else {
            s32 selected = state->stage - 1;

            state->stage = 0;
            return selected;
        }
    }
    return TARGET_PENDING;
}
