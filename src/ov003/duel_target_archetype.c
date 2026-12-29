// Shared by graveyard and deck rules with a signed archetype parameter.
#pragma thumb on

#include "ov003/duel_target_list.h"

#include "card_archetype.h"

BOOL Duel_MatchesTargetArchetype(s32 side, s32 zone, s32 index, s32 sourceCid,
                                 const DuelTargetRow *row, const void *context)
{
    return Card_IsInArchetype(row->cid, *(const s32 *)context);
}
