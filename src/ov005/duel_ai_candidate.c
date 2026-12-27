// Try a field or hand candidate from an opponent's card rule.
#pragma thumb on

#include "ov005/duel_ai_candidate.h"
#include "ov003/duel_hand_search.h"

#define DUEL_ZONE_HAND 11

extern BOOL DuelAI_PrepareCandidate(DuelAICandidate *card, const DuelAICandidate *other, s32 side, s32 zone, s32 index, s32 flags);
extern s32 DuelAI_EvaluateCandidate(DuelAICandidate *card, const DuelAICandidate *other, const DuelAIRule *rule, s32 mode);
extern BOOL DuelAI_CheckHandSize(s32 side);
extern BOOL Duel_CheckHandCard(s32 side, s32 cid, BOOL check);

// A missing candidate returns -1. Evaluation reduces a nonpositive result to zero.
s32 DuelAI_TryCandidate(DuelAICandidate *card, const DuelAICandidate *other, s32 side, s32 zone, s32 index, s32 flags, s32 mode, const DuelAIRule *rule) {
    s32 result;

    if (DuelAI_PrepareCandidate(card, other, side, zone, index, flags)) {
        result = DuelAI_EvaluateCandidate(card, other, rule, mode);
        if (result >= 1) {
            return 1;
        }
        return 0;
    }
    return -1;
}

s32 DuelAI_TryHandCard(s32 side, const DuelAIRule *rule, DuelAICandidate *card, const DuelAICandidate *other, s32 cid, s32 mode) {
    s32 result = -1;

    if (cid > 0) {
        s32 index = Duel_FindHandName(side, cid);
        if (index >= 0 && DuelAI_CheckHandSize(side) && Duel_CheckHandCard(side, cid, TRUE)) {
            result = DuelAI_TryCandidate(card, other, side, DUEL_ZONE_HAND, index, 0, mode, rule);
        }
    }
    return result;
}
