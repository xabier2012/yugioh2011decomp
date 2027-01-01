// Type declaration for Ominous Fortunetelling.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

#include "card.h"
#include "ov003/duel_effect_dispatch.h"
#include "ov003/duel_hand_visibility.h"
#include "variables.h"

// Consult an individual reveal mark on the selected card before guessing.
#define DUEL_AI_OMINOUS_USE_MARKS FALSE

s32 DuelAI_CallOminousType(const DuelEffectSource *source, s32 cid, u32 mask)
{
    s32 side = 1 - source->side;
    s32 index = gDuelEffectDispatch.handIndex;

#if DUEL_AI_OMINOUS_USE_MARKS
    // A whole-hand flag alone is not an individual mark.
    if ((u32)index < gDuelState.players[side & 1].handCount && !Duel_IsHandRevealed(side)
        && Duel_IsHandCardRevealed(side, index)) {
        s32 race = Card_GetRace(gDuelState.players[side & 1].hand[index].cid);
        s32 type = race == CARD_RACE_SPELL ? 1 : race == CARD_RACE_TRAP ? 2 : 0;
        if (mask & (1u << type)) {
            return type;
        }
    }
#endif
#if DUEL_AI_ORDEAL_HIDDEN_CALL >= 0
    return DuelAI_GuessOminousType(side, index);
#else
    return DuelAI_GuessHandCardType(side, index);
#endif
}
