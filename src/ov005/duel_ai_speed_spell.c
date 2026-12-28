// Resolve the underlying card when a Speed Spell has an ordinary counterpart.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

#include "card_lists.h"

s32 DuelAI_ResolveSpeedSpell(s16 cid)
{
    s32 source = Card_GetSpeedSpellSourceCid(cid);

    if (source != 0) {
        cid = (s16)source;
    }
    return cid;
}
