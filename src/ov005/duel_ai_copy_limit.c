// Tokens bypass the active deck limit list in AI evaluations.
#pragma thumb on

#include "ov005/duel_ai_target.h"

#include "card.h"
#include "card_lists.h"

s32 DuelAI_GetCopyLimit(s32 cid)
{
    if (Card_IsToken(cid)) {
        return CARD_LIMIT_DEFAULT;
    }
    return Card_GetLimit(cid);
}
