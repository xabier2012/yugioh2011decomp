// Priority checks shared by target selection and other card evaluations.
#pragma thumb on

#include "ov005/duel_ai_lists.h"
#include "ov005/duel_ai_target.h"

#include "card.h"

BOOL DuelAI_IsPriorityCard(s32 cid, s32 param)
{
    if (DuelAI_GetCopyLimit(cid) < CARD_LIMIT_DEFAULT) {
        return TRUE;
    }
    if (DuelAI_HasConditionalPriority(cid, param)) {
        return TRUE;
    }
    if (DuelAI_IsDefenseCard(cid)) {
        return TRUE;
    }
    if (DuelAI_IsExtraPriorityCard(cid)) {
        return TRUE;
    }
    return FALSE;
}
