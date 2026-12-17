// Install the two starter decks and grant enough copies to play either one.
#pragma thumb on

#include "card.h"
#include "mi.h"
#include "save.h"
#include "save_deck.h"
#include "string.h"

#define STARTER_CARD_CAPACITY 120
#define STARTER_DECK_NAME 41
#define STARTER_LANGUAGE_ENGLISH 1
#define STARTER_LANGUAGE_KOREAN 6

// Both paths occupy 24 bytes in the original data section.
static char sFirstStarterPath[24] = "deck/RPG001_0_Syoki.ydc";
static char sSecondStarterPath[24] = "deck/RPG002_0_Rd.ydc";

void Save_InitStarterDecks(void) {
    u16 first[STARTER_CARD_CAPACITY];
    u16 second[STARTER_CARD_CAPACITY];
    u16 shared[STARTER_CARD_CAPACITY];
    CardFiles files;
    s32 language = PROFILE_OPTIONS->language;
    s32 firstCount, secondCount, sharedCount;
    s32 i, j;
    Deck *deck;

    if (language == STARTER_LANGUAGE_KOREAN) {
        language = STARTER_LANGUAGE_ENGLISH;
    }
    // Separate initializers keep the first count in a register for the slot byte.
    firstCount = 0;
    secondCount = 0;
    sharedCount = 0;
    Card_InitFiles(&files);
    Card_LoadAll(language);
    MIi_CpuClearFast(0, first, sizeof(first));
    MIi_CpuClearFast(0, second, sizeof(second));
    MIi_CpuClearFast(0, shared, sizeof(shared));

    Deck_Load(&SAVE_PROFILE->decks[0].deck, sFirstStarterPath);
    strcpy(SAVE_PROFILE->decks[0].name, GameText_Get(STARTER_DECK_NAME));
    SAVE_PROFILE->decks[0].nameLanguage = language;
    SAVE_PROFILE->decks[0].unk_18 = 0;
    deck = &SAVE_PROFILE->decks[0].deck;
    for (i = 0; i < deck->mainCount; i++) {
        first[firstCount++] = deck->main[i];
    }
    for (i = 0; i < deck->sideCount; i++) {
        first[firstCount++] = deck->side[i];
    }
    for (i = 0; i < deck->extraCount; i++) {
        first[firstCount++] = deck->extra[i];
    }

    Deck_Load(&SAVE_PROFILE->decks[1].deck, sSecondStarterPath);
    strcpy(SAVE_PROFILE->decks[1].name, GameText_Get(STARTER_DECK_NAME));
    SAVE_PROFILE->decks[1].nameLanguage = language;
    SAVE_PROFILE->decks[1].unk_18 = 1;
    deck = &SAVE_PROFILE->decks[1].deck;
    for (i = 0; i < deck->mainCount; i++) {
        second[secondCount++] = deck->main[i];
    }
    for (i = 0; i < deck->sideCount; i++) {
        second[secondCount++] = deck->side[i];
    }
    for (i = 0; i < deck->extraCount; i++) {
        second[secondCount++] = deck->extra[i];
    }

    // Pair off equal cards one copy at a time, even across deck sections.
    for (i = 0; i < firstCount; i++) {
        for (j = 0; j < secondCount; j++) {
            if (first[i] == second[j]) {
                shared[sharedCount++] = first[i];
                first[i] = 0;
                second[j] = 0;
                break;
            }
        }
    }
    for (i = 0; i < firstCount; i++) {
        if (first[i] != 0) {
            Card_AddCopies(first[i], 1);
        }
    }
    for (i = 0; i < secondCount; i++) {
        if (second[i] != 0) {
            Card_AddCopies(second[i], 1);
        }
    }
    for (i = 0; i < sharedCount; i++) {
        if (shared[i] != 0) {
            Card_AddCopies(shared[i], 1);
        }
    }
    Card_FreeAll();
}
