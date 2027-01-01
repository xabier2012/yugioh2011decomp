// Choose a monster type from the AI's registered cards.
#pragma thumb on

#include "ov005/duel_ai_lists.h"

#include "card.h"
#include "functions.h"
#include "ov003/duel_card_registry.h"
#include "variables.h"

#define RACE_COUNT (CARD_RACE_DIVINE_BEAST + 1)
#define CID_SOLIDARITY 0x2098

// On equal votes, prefer the highest eligible type instead of the lowest.
#define DUEL_AI_DNA_HIGH_TIE FALSE

// The dispatcher uses this path for the graveyard override key 0x0EB4.
s32 DuelAI_ChooseGraveyardRace(s32 side, s32 cid, u32 mask, BOOL allowNone)
{
    s32 i;
    s32 scores[RACE_COUNT] = { 0 };
    u32 preference;
    s32 race;
    s32 best;

    for (i = 1; i < 512; i++) {
        if ((i & 1) == side) {
            preference = DuelAI_GetGraveyardRacePreference(data_ov003_0229c33c[i].cid, TRUE);

            if (preference) {
                for (race = 0; race < RACE_COUNT; race++) {
                    if (preference & (1u << race)) {
                        scores[race]++;
                    }
                }
            }
        }
    }

    for (race = 0, best = -1; race < RACE_COUNT; race++) {
        if (!race && !allowNone) {
            continue;
        }
        if (race && !(mask & (1u << race))) {
            continue;
        }
        if (best < 0 || scores[race] > scores[best]) {
            best = race;
        }
    }
    return best;
}

s32 DuelAI_ChooseDnaRace(s32 side, s32 cid, u32 mask, BOOL allowNone)
{
    s32 i;
    s32 scores[RACE_COUNT] = { 0 };
    s32 race;
    s32 best;

    // Solidarity takes priority when the graveyard has one monster type and the mask allows it.
    if (Duel_CountActiveFieldCopies(side, CID_SOLIDARITY, -1)) {
        u32 types = 0;

        for (i = 0; i < gDuelState.players[side & 1].graveyardCount; i++) {
            s32 card = ((const DuelHandEntry *)&gDuelState.players[side & 1].graveyard[i])->cid;

            if (Card_GetInternalIdBit15(card)) {
                types |= 1u << Card_GetRace(card);
            }
        }
        if (Duel_CountBits(types) == 1 && (mask & types)) {
            for (race = 0; race < RACE_COUNT; race++) {
                if (types & (1u << race)) {
                    return race;
                }
            }
        }
    }

    for (i = 1; i < 512; i++) {
        if ((i & 1) == side) {
            u32 preference = DuelAI_GetFieldRacePreference(data_ov003_0229c33c[i].cid, TRUE);

            if (preference) {
                for (race = 0; race < RACE_COUNT; race++) {
                    if (preference & (1u << race)) {
                        scores[race]++;
                    }
                }
            }
        }
    }

    for (race = 0, best = -1; race < RACE_COUNT; race++) {
        if (!race && !allowNone) {
            continue;
        }
        if (race && !(mask & (1u << race))) {
            continue;
        }
        if (best < 0 ||
            (DUEL_AI_DNA_HIGH_TIE ? scores[race] >= scores[best] : scores[race] > scores[best])) {
            best = race;
        }
    }
    return best;
}
