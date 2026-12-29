// Route attribute choices to the AI or the local window. Replays supply their own answer.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "ov003/duel_target_list.h"
#include "variables.h"

enum {
    DUEL_CONTROL_AI = 1,
    DUEL_CONTROL_REPLAY = 4,
    DUEL_QUERY_ATTRIBUTES = 7
};

void func_ov003_0226ac7c(s32 side, s32 cid, s32 count, s32 mask);
void func_ov003_0219c99c(s32 event, s32 arg1, s32 arg2, s32 arg3);

void Duel_RequestAttributes(s32 side, s32 cid, s32 message, s32 count, s32 mask)
{
    gDuelState.querySide = side;
    gDuelState.queryType = DUEL_QUERY_ATTRIBUTES;
    if (gDuelControlModes[side] == DUEL_CONTROL_AI) {
        func_ov003_0226ac7c(side, cid, count, mask);
    } else if (gDuelControlModes[side] != DUEL_CONTROL_REPLAY) {
        func_ov003_0219c99c(54, DUEL_QUERY_ATTRIBUTES, message, (u16)count | ((u32)(u16)mask << 16));
    }
}
