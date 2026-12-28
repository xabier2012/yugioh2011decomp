// First of the two sorted lists used for the defense score.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

BOOL DuelAI_IsPrimaryDefenseCard(s32 cid)
{
    return DuelAI_CardListContains(cid, gDuelAIPrimaryDefenseCids, sizeof(gDuelAIPrimaryDefenseCids), FALSE);
}
