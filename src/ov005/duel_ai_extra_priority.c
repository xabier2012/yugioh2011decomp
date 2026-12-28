// Additional targets checked after the defense lists. Keep CIDs sorted.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

BOOL DuelAI_IsExtraPriorityCard(s32 cid)
{
    return DuelAI_CardListContains(cid, gDuelAIExtraPriorityCids, sizeof(gDuelAIExtraPriorityCids), FALSE);
}
