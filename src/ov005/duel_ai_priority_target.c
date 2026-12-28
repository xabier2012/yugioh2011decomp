// Return the first available priority card in list order.
#pragma thumb on

#include "ov003/duel_target_list.h"
#include "ov005/duel_ai_target.h"

#include "card.h"

s32 DuelAI_FindPriorityTarget(DuelAITargetWork *work, BOOL skipMonsters)
{
    s32 count = Duel_GetTargetCount();
    s32 i;

    for (i = 0; i < count; i++) {
        s32 cid;

        if (!DuelAI_IsTargetAvailable(work, i)) {
            continue;
        }
        cid = DuelAI_GetTargetCid(i);
        if (skipMonsters && Card_GetInternalIdBit15(cid)) {
            continue;
        }
        if (DuelAI_IsPriorityCard(cid, 0)) {
            return i;
        }
        if (DuelAI_GetCopyLimit(cid) < CARD_LIMIT_DEFAULT) {
            return i;
        }
    }
    return -1;
}

s32 DuelAI_FindAnyPriorityTarget(DuelAITargetWork *work)
{
    return DuelAI_FindPriorityTarget(work, FALSE);
}

s32 DuelAI_FindNonMonsterPriorityTarget(DuelAITargetWork *work)
{
    return DuelAI_FindPriorityTarget(work, TRUE);
}
