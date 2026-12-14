// Decks: loading a .ydc file, checking owned copies, and the per-slot deck and name tables
// (fields of gDuelSetup, include/variables.h).
#pragma thumb on

#include "card.h"
#include "functions.h"
#include "mi.h"
#include "save.h"
#include "save_lists.h"
#include "string.h"
#include "variables.h"

// Profile settings accessed through a literal at +0x2400.
typedef struct {
    /* 0x00 */ u8 unk_00[0x38];
    /* 0x38 */ u32 unk_38_0 : 8;
    /* 0x38 */ u32 language : 3; // the game language: picks the letter of '#' in file names
} DeckProfileOptions;

#define PROFILE_OPTIONS ((DeckProfileOptions *)(gSaveProfile + 0x2400))

const char *func_02019ad0(s32 id);

BOOL Deck_Load(Deck *deck, const char *path) {
    u32 i = 0;
    u8 *file = File_Load(path, 4, 0);
    u16 *p;

    MIi_CpuClear16(0, deck, sizeof(Deck));
    p = (u16 *)(file + 10);
    deck->mainCount = *(u16 *)(file + 8);
    for (; i < deck->mainCount; i++) {
        deck->main[i] = *p++;
    }
    deck->extraCount = *p++;
    for (i = 0; i < deck->extraCount; i++) {
        deck->extra[i] = *p++;
    }
    deck->sideCount = *p++;
    for (i = 0; i < deck->sideCount; i++) {
        deck->side[i] = *p++;
    }
    File_Free(file);
    return TRUE;
}

// Clears every card beyond the limit that Card_GetOwnedCount returns for it (the main deck shares
// the count with the side deck). Returns the percentage of cards kept, at least 1 if any is.
s32 Deck_ApplyLimits(Deck *deck) {
    u32 i, j;
    u32 side = deck->sideCount;
    u32 rest = deck->mainCount + deck->extraCount;
    s32 total = side + rest;

    func_0202f6a4();
    for (i = 0; i < deck->mainCount; i++) {
        s32 card;
        s32 limit;
        s32 n;

        card = deck->main[i];
        if (card != 0) {
            limit = Card_GetOwnedCount(card);
            n = 1;
            if (limit < 1) {
                deck->main[i] = 0;
                total--;
            }
            for (j = i + 1; j < deck->mainCount; j++) {
                if (card == deck->main[j]) {
                    n++;
                    if (n > limit) {
                        deck->main[j] = 0;
                        total--;
                    }
                }
            }
            for (j = 0; j < deck->sideCount; j++) {
                if (card == deck->side[j]) {
                    n++;
                    if (n > limit) {
                        deck->side[j] = 0;
                        total--;
                    }
                }
            }
        }
    }
    for (i = 0; i < deck->sideCount; i++) {
        s32 card;
        s32 limit;
        s32 n;

        card = deck->side[i];
        if (card != 0) {
            limit = Card_GetOwnedCount(card);
            n = 1;
            if (limit < 1) {
                deck->side[i] = 0;
                total--;
            }
            for (j = i + 1; j < deck->sideCount; j++) {
                if (card == deck->side[j]) {
                    n++;
                    if (n > limit) {
                        deck->side[j] = 0;
                        total--;
                    }
                }
            }
        }
    }
    for (i = 0; i < deck->extraCount; i++) {
        s32 card;
        s32 limit;
        s32 n;

        card = deck->extra[i];
        if (card != 0) {
            limit = Card_GetOwnedCount(card);
            n = 1;
            if (limit < 1) {
                deck->extra[i] = 0;
                total--;
            }
            for (j = i + 1; j < deck->extraCount; j++) {
                if (card == deck->extra[j]) {
                    n++;
                    if (n > limit) {
                        deck->extra[j] = 0;
                        total--;
                    }
                }
            }
        }
    }
    if (total != 0 && total * 100 / (s32)(side + rest) == 0) {
        return 1;
    }
    return total * 100 / (s32)(side + rest);
}

s32 Deck_GetLegalPercent(Deck *deck) {
    Deck copy = *deck;
    return Deck_ApplyLimits(&copy);
}

void DuelSetup_SetDeck(s32 slot, NamedDeck *src) {
    if (src != NULL) {
        gDuelSetup.unk_1E4[slot] = src->unk_00;
        gDuelSetup.unk_2D0[slot] = src->unk_18;
        strncpy(gDuelSetup.deckNames[slot], src->name, 0x14);
        gDuelSetup.deckNames[slot][0x14] = '\0';
        MI_CpuCopy8(&src->deck, &gDuelSetup.decks[slot], sizeof(Deck));
        gDuelSetup.unk_2D4[slot] = src->unk_16;
    }
}

void DuelSetup_GetDeck(s32 slot, NamedDeck *dst) {
    dst->unk_00 = gDuelSetup.unk_1E4[slot];
    dst->unk_18 = gDuelSetup.unk_2D0[slot];
    strncpy(dst->name, gDuelSetup.deckNames[slot], 0x14);
    dst->name[0x14] = '\0';
    MI_CpuCopy8(&gDuelSetup.decks[slot], &dst->deck, sizeof(Deck));
    dst->unk_16 = gDuelSetup.unk_2D4[slot];
}

// Names that do not fit in 0x38 characters end in "..".
void DuelSetup_SetName(s32 slot, s32 id) {
    const char *name;

    if (gDuelSetup.unk_7AA == 0 && func_0201a428(id & 0x7FFFFFFF) >= 286) {
        if (func_0201b36c(0x2733)) {
            name = GameText_Get(0x5BC);
        } else if (func_0201b36c(0x2734)) {
            name = GameText_Get(0x5BB);
        } else if (func_0201b36c(0x2735)) {
            name = GameText_Get(0x599);
        } else if (func_0201b36c(0x2736)) {
            name = GameText_Get(0x5A1);
        }
    } else {
        name = func_02019ad0(id & 0x7FFFFFFF);
    }
    strncpy(gDuelSetup.names[slot], name, 0x38);
    if (strlen(name) > 0x38) {
        gDuelSetup.names[slot][0x36] = '.';
        gDuelSetup.names[slot][0x37] = '.';
        gDuelSetup.names[slot][0x38] = '\0';
    }
    gDuelSetup.nameLanguages[slot] = PROFILE_OPTIONS->language;
}
