// The AI can test these CIDs directly or resolve a Speed Spell first.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

BOOL DuelAI_InConditionalList(s32 cid, BOOL resolve)
{
    return DuelAI_CardListContains(cid, gDuelAIConditionalCids, sizeof(gDuelAIConditionalCids), resolve);
}
