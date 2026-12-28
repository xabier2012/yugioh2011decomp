// The AI passes table sizes in bytes to both kinds of lookup.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

#include "card_lists.h"

BOOL DuelAI_CardListContains(s32 cid, const s16 *list, s32 bytes, BOOL resolve)
{
    bytes /= sizeof(*list);

    if (resolve) {
        cid = DuelAI_ResolveSpeedSpell((s16)cid);
    }
    return CardList_Contains(cid, list, bytes);
}

const DuelAICardPair *DuelAI_FindCardPair(s32 cid, const DuelAICardPair *table, s32 bytes, BOOL resolve)
{
    if (resolve) {
        cid = DuelAI_ResolveSpeedSpell((s16)cid);
    }
    return CardTable_Find(cid, table, bytes / (s32)sizeof(*table), sizeof(*table));
}
