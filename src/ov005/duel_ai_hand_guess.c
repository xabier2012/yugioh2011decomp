// Type declarations for Ominous Fortunetelling and Ordeal of a Traveler.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

#include "card.h"
#include "card_lists.h"
#include "ov003/duel_hand_visibility.h"
#include "ov003/duel_random.h"
#include "variables.h"

// TRUE estimates every hidden slot without inspecting any of its card IDs.
#define DUEL_AI_BLIND_HAND_GUESSES FALSE

// Override the hidden prediction with 0 (Monster), 1 (Spell) or 2 (Trap). -1 uses the sampler.
#define DUEL_AI_HIDDEN_HAND_CALL (-1)
#if DUEL_AI_HIDDEN_HAND_CALL < -1 || DUEL_AI_HIDDEN_HAND_CALL > 2
#error DUEL_AI_HIDDEN_HAND_CALL must be -1, 0, 1 or 2
#endif

#define PLAYER gDuelState.players[side & 1]

// The supplied side owns the hand. The index matters only when a continuous effect reveals it.
// Return 0 for Monster, 1 for Spell and 2 for Trap.
#if DUEL_AI_ORDEAL_HIDDEN_CALL >= 0
static inline s32 GuessHandCardType(s32 side, s32 index, s32 hiddenCall)
#else
s32 DuelAI_GuessHandCardType(s32 side, s32 index)
#endif
{
#if DUEL_AI_ORDEAL_HIDDEN_CALL < 0
    s32 hiddenCall = DUEL_AI_HIDDEN_HAND_CALL;
#endif
    s32 monsters = 0;
    s32 spells = 0;
    u32 i;
    s32 pick;

    if (Duel_ShouldRevealHand(side)) {
        s32 race = Card_GetRace(PLAYER.hand[index].cid);
        if (race == CARD_RACE_SPELL) {
            return 1;
        }
        return race == CARD_RACE_TRAP ? 2 : 0;
    }

    if (hiddenCall >= 0) {
        return hiddenCall;
    }

    // The original AI reads the first half, rounding up. Each remaining slot gets
    // one coin flip for Monster and, only on a miss, another for Spell versus Trap.
    for (i = 0; i < PLAYER.handCount; i++) {
        if (!DUEL_AI_BLIND_HAND_GUESSES && i < (PLAYER.handCount + 1) / 2) {
            s32 cid = PLAYER.hand[i].cid;
            if (Card_GetInternalIdBit15(cid)) {
                monsters++;
            } else if (Card_IsSpell(cid)) {
                spells++;
            }
        } else if (Duel_RandomBelow(2)) {
            monsters++;
        } else if (Duel_RandomBelow(2)) {
            spells++;
        }
    }

    // Sample the resulting counts. Any remaining weight belongs to Traps.
    pick = Duel_RandomBelow(PLAYER.handCount);
    return (pick >= monsters) + (pick >= monsters + spells);
}

#if DUEL_AI_ORDEAL_HIDDEN_CALL >= 0
// Ordeal calls the original entry directly. Ominous keeps the general prediction rule.
s32 DuelAI_GuessHandCardType(s32 side, s32 index)
{
    return GuessHandCardType(side, index, DUEL_AI_ORDEAL_HIDDEN_CALL);
}

s32 DuelAI_GuessOminousType(s32 side, s32 index)
{
    return GuessHandCardType(side, index, DUEL_AI_HIDDEN_HAND_CALL);
}
#endif
