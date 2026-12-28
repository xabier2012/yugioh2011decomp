// Either list qualifies a card for the defense score and priority selection.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

BOOL DuelAI_IsDefenseCard(s32 cid)
{
    return DuelAI_IsPrimaryDefenseCard(cid)
        || DuelAI_CardListContains(cid, gDuelAISecondaryDefenseCids, sizeof(gDuelAISecondaryDefenseCids), FALSE);
}
