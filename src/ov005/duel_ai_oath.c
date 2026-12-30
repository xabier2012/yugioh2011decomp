// Archfiend's Oath uses the remaining deck size before asking for a card name.
#pragma thumb on

#include "ov005/duel_ai_rules.h"

#include "variables.h"

#define AI_OATH_DECK_THRESHOLD 20

#if AI_OATH_DECK_THRESHOLD < 1 || AI_OATH_DECK_THRESHOLD > 120
#error AI_OATH_DECK_THRESHOLD must be between 1 and 120
#endif

s32 DuelAI_CheckArchfiendsOath(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    return gDuelState.players[card->side & 1].deckCount < AI_OATH_DECK_THRESHOLD;
}
