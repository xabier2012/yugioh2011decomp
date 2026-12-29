#pragma thumb on

#include "ov005/duel_ai_lists.h"

s32 DuelAI_GetAttributePreference(s32 cid, BOOL resolve)
{
    const DuelAICardPair *pair = DuelAI_FindCardPair(cid, gDuelAIAttributePreferences,
        sizeof(gDuelAIAttributePreferences), resolve);

    return pair ? pair->value : 0;
}
