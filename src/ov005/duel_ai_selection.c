// Single-row target selection. A pending search can resume on the next update.
#pragma thumb on

#include "ov003/duel_target_list.h"
#include "ov005/duel_ai_target.h"

#include "variables.h"

enum {
    TARGET_PENDING = -2,
    TARGET_NONE = -1,
};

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
