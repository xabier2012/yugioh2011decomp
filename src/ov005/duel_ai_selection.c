// Single-row target selection. A pending search can resume on the next update.
#pragma thumb on

#include "ov003/duel_target_list.h"

#include "variables.h"

typedef struct {
    /* 0x00 */ s16 stage;
    /* 0x02 */ s16 count;
    /* 0x04 */ s16 unk_04;
    /* 0x06 */ u8 unk_06[2];
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ u8 unk_0C[0x30 - 0x0C];
    /* 0x30 */ u8 work[0x5C - 0x30];
    /* 0x5C */ u8 fallback[0x300]; // Cleared on the first fallback step.
} DuelAITargetSearch;

typedef struct {
    /* 0x00 */ u8 unk_00[4];
    /* 0x04 */ s16 stage;
    /* 0x06 */ u8 unk_06[0x10 - 6];
    /* 0x10 */ DuelAITargetSearch search;
} DuelAITargetSelection;

enum {
    TARGET_PENDING = -2,
    TARGET_NONE = -1,
};

extern s32 func_ov005_02363aac(s32 side, s32 cid, s32 argument, s32 flags, DuelAITargetSearch *search);
extern s32 func_ov005_023628e0(s32 side, s32 count, s32 mode, void *work, u32 param, s32 flags, void *extra);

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
        index = func_ov005_023628e0(side, search->count, search->unk_04, search->work, search->unk_08, flags, search->fallback);
        if (index >= TARGET_NONE) {
            search->stage = 0;
        }
    }
    return index;
}

s32 DuelAI_SelectOneTarget(s32 side, s32 cid, s32 argument, s32 flags, DuelAITargetSelection *selection)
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
