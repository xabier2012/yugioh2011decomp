#ifndef OV005_DUEL_AI_CANDIDATE_H
#define OV005_DUEL_AI_CANDIDATE_H

#include "types.h"

typedef struct DuelAICandidate DuelAICandidate;
typedef struct DuelAIRule DuelAIRule;

DuelAICandidate *DuelAI_PushCandidates(const DuelAICandidate *card, s32 count);
BOOL DuelAI_PopCandidates(DuelAICandidate *card, s32 count);
s32 DuelAI_TryCandidate(DuelAICandidate *card, const DuelAICandidate *other, s32 side, s32 zone, s32 index, s32 flags, s32 mode, const DuelAIRule *rule);
s32 DuelAI_TryHandCard(s32 side, const DuelAIRule *rule, DuelAICandidate *card, const DuelAICandidate *other, s32 cid, s32 mode);

#endif // OV005_DUEL_AI_CANDIDATE_H
