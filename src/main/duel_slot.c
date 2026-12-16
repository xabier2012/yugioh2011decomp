// Populate duel setup slots from the saved profile.
#pragma thumb on

#include "duel_slot.h"

#include "duel_profile.h"
#include "functions.h"
#include "save_stats.h"
#include "string.h"
#include "variables.h"

#define USE_SECOND_DECK ((gDuelSetup.mode == 3 || gDuelSetup.mode == 4) || \
                         (gDuelSetup.mode == 9 && gDuelSetup.unk_088 == 17))

// mwcc emits a separate call for an inline function here. Pass a side-effect-free index.
#define COPY_PLAYER_FIELDS(slot) do { \
    gDuelSetup.nameLanguages[slot] = SAVE_PROFILE->textLanguage; \
    strcpy(gDuelSetup.names[slot], SAVE_PROFILE->playerName); \
    gDuelSetup.appearances[slot] = SAVE_PROFILE->appearance; \
    gDuelSetup.unk_39C[slot] = SAVE_PROFILE->unk_58; \
    gDuelSetup.unk_3A4[slot] = SAVE_PROFILE->unk_5A; \
    memcpy(gDuelSetup.selectors[slot], SAVE_PROFILE->selectors, PROFILE_SELECTOR_COUNT); \
    gDuelSetup.option0[slot] = SAVE_PROFILE->options[0]; \
    gDuelSetup.option7[slot] = SAVE_PROFILE->options[7]; \
    gDuelSetup.option8[slot] = SAVE_PROFILE->options[8]; \
    gDuelSetup.option9[slot] = SAVE_PROFILE->options[9]; \
    gDuelSetup.unk_42C[slot] = SAVE_PROFILE->unk_3318; \
    gDuelSetup.values[slot] = PROFILE_VALUES->value1; \
    DuelProfile_GetWeights(gDuelSetup.weights[slot]); \
} while (0)

void DuelSetup_SetPlayer(s32 slot) {
    s32 row;
    const char *name;

    func_0205ad48(SAVE_PROFILE->identitySource, gDuelSetup.identities[slot]);
    COPY_PLAYER_FIELDS(slot);

    // The game tests the mode again after copying the deck.
    DuelSetup_SetDeck(slot, USE_SECOND_DECK ? Save_GetMode1Deck() : Save_GetMode0Deck());
    if (USE_SECOND_DECK) {
        Save_SetProfileMode(1);
    } else {
        Save_SetProfileMode(0);
    }

    // Deck list rows 0 and 1 use the selected save deck. Skip row 2 for later IDs.
    row = gDuelSetup.participantIds[slot];
    if (row >= 2) {
        row++;
    }
    name = DeckList_GetName(row);
    if (strlen(name) > DUEL_NAME_LENGTH) {
        strncpy(gDuelSetup.deckNames[slot], name, DUEL_NAME_LENGTH);
        gDuelSetup.deckNames[slot][DUEL_NAME_LENGTH - 2] = '.';
        gDuelSetup.deckNames[slot][DUEL_NAME_LENGTH - 1] = '.';
        gDuelSetup.deckNames[slot][DUEL_NAME_LENGTH] = 0;
    } else {
        strcpy(gDuelSetup.deckNames[slot], name);
    }
}

// An explicit deck leaves the identity and the active save mode alone.
void DuelSetup_SetPlayerWithDeck(s32 slot, NamedDeck *deck) {
    COPY_PLAYER_FIELDS(slot);
    DuelSetup_SetDeck(slot, deck);
}
