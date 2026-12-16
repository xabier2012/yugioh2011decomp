#ifndef DUEL_RECORDS_H
#define DUEL_RECORDS_H

#include "types.h"

s32 DuelRecords_GetParticipantId(s32 deckIndex);
s32 DuelRecords_GetDeckIndex(s32 participantId);
u32 DuelRecords_GetPackedPair(s32 index);
s32 DuelRecords_FindPackedPair(u32 pair);
s32 DuelRecords_FindPairByDeck(u32 pair);
// Index of an ordered pair in a 49-entry table, or -1.
s32 DuelRecords_FindPair(s32 first, s32 second);
s32 DuelRecords_FindPairAlt(s32 first, s32 second);

#endif // DUEL_RECORDS_H
