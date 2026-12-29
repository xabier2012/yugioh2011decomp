// Selection job 12 receives the number of choices and the allowed attributes.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "variables.h"

BOOL DuelSelection_UpdateAttributes(s32 side, s32 cid, s32 arg)
{
    s32 count = (u8)arg;
    s32 mask = (u8)((u16)arg >> 8);
    s32 attribute;
    u32 answer;

    switch (gDuelFieldSelection.jobStep) {
    case 0:
        Duel_RequestAttributes(side, cid, 242, count, mask);
        gDuelFieldSelection.jobStep++;
        return FALSE;
    case 1:
        answer = gDuelState.queryAnswer;
        attribute = 1;
        while (!(answer & (1u << attribute))) {
            attribute++;
        }
        gDuelSelectionResult.attributeMask = answer;
        gDuelSelectionResult.attribute = attribute;
        return TRUE;
    default:
        return TRUE;
    }
}
