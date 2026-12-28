// The list behind the selection window also serves the AI's target count.
#pragma thumb on

#include "ov003/duel_target_list.h"

typedef struct {
    /* 0x0 */ u16 side;
    /* 0x2 */ u16 kind;
    /* 0x4 */ u16 unk_04;
    /* 0x6 */ s16 count;
    /* 0x8 */ void *output;
} DuelTargetListHeader;

enum {
    DUEL_CONTROL_AI = 1
};

extern DuelTargetListHeader gDuelTargetList;
extern s32 gDuelControlModes[];
extern s32 Duel_FindTargetRule(u16 cid, s32 argument);
extern BOOL func_ov003_0226b6c0(s32 side);
extern void func_ov003_0226b914(s32 side, s32 cid, s32 argument, s32 previous, BOOL active);

void Duel_DispatchTargetList(s32 side, s32 cid, s32 argument, s32 index)
{
    s32 previous = gDuelTargetList.count;
    BOOL active = FALSE;

    if (!gDuelTargetList.output && gDuelControlModes[side] == DUEL_CONTROL_AI) {
        active = func_ov003_0226b6c0(side);
    }
    gDuelTargetRules[index].callback(&gDuelTargetRules[index], side, argument);
    if (!gDuelTargetList.output && gDuelControlModes[side] == DUEL_CONTROL_AI) {
        func_ov003_0226b914(side, cid, argument, previous, active);
    }
}

s32 Duel_BuildTargetList(s32 side, s32 cid, s32 argument)
{
    s32 index = Duel_FindTargetRule(cid, argument);

    gDuelTargetList.count = 0;
    if (index >= 0) {
        Duel_DispatchTargetList(side, cid, argument, index);
    }
    return gDuelTargetList.count;
}

// Append to the current list, then restore its length. The new rows stay in memory.
s32 Duel_CountListTargets(s32 side, s32 cid, s32 argument)
{
    s32 index = Duel_FindTargetRule(cid, argument);
    s32 previous = gDuelTargetList.count;
    s32 added;

    if (index >= 0) {
        Duel_DispatchTargetList(side, cid, argument, index);
    }
    added = gDuelTargetList.count - previous;
    gDuelTargetList.count = previous;
    return added;
}
