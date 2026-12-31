// Build the target list on the first update and resume the same search if pending.
#pragma thumb on

#include "ov003/duel_target_list.h"
#include "ov005/duel_ai_rules.h"
#include "ov005/duel_ai_target.h"

#include "variables.h"

// Require this many candidate rows before considering Reinforcement of the Army.
// Zero keeps the original single-target check.
#define AI_REINFORCEMENT_MIN_ROWS 0

// For Archfiend's Oath, prefer this ID if it is still in our deck.
// Zero keeps the original random declaration.
#define AI_OATH_PREFERRED_CID 0

// Set a fixed guess for D.D. Designator. Zero keeps the original search result.
#define AI_DESIGNATOR_GUESS 0

// Zero applies the guess globally. Otherwise match the opponent's resolved
// deck list row in a two-player mode 0 duel with the player in slot 0.
#define AI_DESIGNATOR_DECK_ROW 0
#if AI_DESIGNATOR_DECK_ROW < 0 || AI_DESIGNATOR_DECK_ROW == 1 || AI_DESIGNATOR_DECK_ROW >= 301
#error AI_DESIGNATOR_DECK_ROW must be zero or a deck list row from 2 to 300
#endif

#if AI_DESIGNATOR_GUESS < 0 || AI_DESIGNATOR_GUESS > 0x3FFF
#error AI_DESIGNATOR_GUESS must fit in a 14-bit card ID
#endif

#if AI_OATH_PREFERRED_CID < 0 || AI_OATH_PREFERRED_CID > 0x3FFF
#error AI_OATH_PREFERRED_CID must fit in a 14-bit card ID
#endif

// The play rule and the declaration can select different decks.
#define MATCHES_OPPONENT_DECK(side, row) \
    ((side) == 1 && gDuelSetup.mode == 0 && !gDuelSetup.fourPlayers && gDuelSetup.playerSlot == 0 \
     && gDuelSetup.participantIds[0] == 0 && gDuelSetup.participantIds[1] == (row))

// Exact-count modes can relax the requested count on their second pass.
#define AI_ALLOW_SHORT_RETRY 1

#if AI_REINFORCEMENT_MIN_ROWS < 0 || AI_REINFORCEMENT_MIN_ROWS > 128
#error AI_REINFORCEMENT_MIN_ROWS must be between 0 and 128
#endif

enum { REINFORCEMENT_OF_THE_ARMY = 5328, ARCHFIENDS_OATH = 0x169D, DD_DESIGNATOR = 0x16D3 };

extern u8 data_ov003_02299458[0x4B0];

extern void Duel_ClearMemory(void *dest, u32 size);
extern s32 func_ov005_022dc070(s32 slot);
extern void func_ov005_022dc134(s32 slot);
extern void func_ov005_0235b374(s32 side, s32 cid, s32 argument, s32 mode);
extern s32 DuelAI_ChooseEffectCid(s32 side, s32 mode, s32 cid, s32 retry);

s32 DuelAI_SearchEffectTargets(s32 side, s32 mode, s32 cid, s32 argument, s32 retry, DuelAIEffectState *state)
{
    s32 status = -1;

    if (state->subphase == 0) {
        Duel_ClearMemory(data_ov003_02299458, sizeof(data_ov003_02299458));
        Duel_ClearMemory(gDuelTargetMarks, sizeof(gDuelTargetMarks));
        if (mode == 6 || mode == 74 || (mode > 6 && mode <= 38) || (mode > 39 && mode <= 71) || mode == 72) {
            gDuelState.queryAnswer = 0;
        }
        state->targetSlot = func_ov005_022dc070(-1);
        func_ov005_0235b374(side, cid, argument, mode);
        state->limit = Duel_GetTargetSelectionLimit();
        if (mode == 6 || mode == 74 || (mode > 39 && mode <= 71)) {
            if (state->limit == 0) {
                status = 0;
            } else if (AI_REINFORCEMENT_MIN_ROWS && mode == 6 && cid == REINFORCEMENT_OF_THE_ARMY
                       && gDuelTargetList.count < AI_REINFORCEMENT_MIN_ROWS) {
                status = 0;
            }
        } else if (mode > 6 && mode <= 38) {
            if (state->limit == 0) {
                status = 0;
            } else {
                state->required = mode - 6;
                if (AI_ALLOW_SHORT_RETRY && retry && state->limit < state->required) {
                    state->required = state->limit;
                }
                if (state->limit < state->required) {
                    status = 0;
                }
            }
        }
        if (status < 0) {
            state->subphase++;
        }
    } else {
        func_ov005_022dc134(state->targetSlot);
    }
    if (state->subphase) {
        if (mode == 6 || mode == 74) {
            status = DuelAI_SelectOneTarget(side, cid, argument, retry, state);
            if (status >= -1) {
                status = status >= 0;
            }
        } else if (mode > 6 && mode <= 38) {
            status = DuelAI_SelectMultipleTargets(side, cid, argument, state->limit, retry, FALSE, state);
            if (status >= -1) {
                status = status == state->required;
            }
        } else if (mode > 39 && mode <= 71) {
            status = DuelAI_SelectMultipleTargets(side, cid, argument, state->limit, retry, TRUE, state);
            if (status >= -1) {
                status = status >= 1;
            }
        } else if (mode == 72) {
            status = DuelAI_SelectMultipleTargets(side, cid, argument, state->limit, retry, TRUE, state);
            if (status >= -1) {
                status = status >= 0;
            }
        } else if (mode >= 76) {
            // Keep the original draw even when we override its answer.
            status = DuelAI_ChooseEffectCid(side, mode, cid, retry) > 0;
            if (AI_DESIGNATOR_GUESS && status && mode == 77 && cid == DD_DESIGNATOR
                && (!AI_DESIGNATOR_DECK_ROW || MATCHES_OPPONENT_DECK(side, AI_DESIGNATOR_DECK_ROW))) {
                gDuelState.queryAnswer = AI_DESIGNATOR_GUESS;
            }
            if (AI_OATH_PREFERRED_CID && status && mode == 77 && cid == ARCHFIENDS_OATH) {
                const DuelPlayerState *player = &gDuelState.players[side & 1];
                u32 i;

                for (i = 0; i < player->deckCount; i++) {
                    if (player->deck[i].cid == AI_OATH_PREFERRED_CID) {
                        gDuelState.queryAnswer = AI_OATH_PREFERRED_CID;
                        break;
                    }
                }
            }
        }
    }
    func_ov005_022dc070(state->targetSlot);
    if (status >= 0) {
        func_ov005_022dc134(-1);
        state->subphase = 0;
    }
    return status;
}

#if AI_PLAY_DD_DESIGNATOR > 1
// Only the extra Designator rule calls this. The effect's legality is unchanged.
s32 DuelAI_CheckDesignatorDeck(DuelAICandidate *card, const DuelAICandidate *other, u16 param)
{
    return MATCHES_OPPONENT_DECK(card->side, AI_PLAY_DD_DESIGNATOR);
}
#endif
