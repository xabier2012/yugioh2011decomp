// Populate duel setup slots from profiles, downloads and deck list entries.
#pragma thumb on

#include "duel_slot.h"

#include "duel_profile.h"
#include "functions.h"
#include "mi.h"
#include "portrait.h"
#include "save_download.h"
#include "save_stats.h"
#include "string.h"
#include "variables.h"

#define PROFILE_DOWNLOAD_FLAG 0x8000
#define PROFILE_DOWNLOAD_ID_MASK 0x7FFF
#define DECK_FIXED_FIRST 286
#define DECK_SKIP_FIRST 280
#define DECK_SKIP_LAST 281

void DuelProfile_ReadOpponentStatusByRow(s32 participantId, s32 row, OpponentStatus *out);

#define USE_SECOND_DECK ((gDuelSetup.mode == 3 || gDuelSetup.mode == 4) || \
                         (gDuelSetup.mode == 9 && gDuelSetup.unk_088 == 17))

// mwcc emits a separate call for an inline function here. Pass a side-effect-free index.
#define COPY_PLAYER_FIELDS(slot) do { \
    gDuelSetup.nameLanguages[slot] = SAVE_PROFILE->textLanguage; \
    strcpy(gDuelSetup.names[slot], SAVE_PROFILE->playerName); \
    gDuelSetup.appearances[slot] = SAVE_PROFILE->appearance; \
    gDuelSetup.facePartColors[slot] = SAVE_PROFILE->facePartColor; \
    gDuelSetup.thirdPartColors[slot] = SAVE_PROFILE->thirdPartColor; \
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

// A selected download uses its own deck. A deck list selection resolves an NPC instead.
void DuelSetup_SetPartner(s32 slot) {
    s32 partner = 2 + (slot & 1);
    u32 selected = SAVE_PROFILE->selected;

    if (selected & PROFILE_DOWNLOAD_FLAG) {
        DuelistWithDeck record;
        Duelist *duelist = &record.duelist;

        Save_ReadDownload((u16)(selected & PROFILE_DOWNLOAD_ID_MASK), &record, FALSE);
        if ((duelist->appearance & PORTRAIT_NPC_FLAG) >> 31) {
            DuelSetup_SetName(partner, (u16)duelist->appearance);
        } else {
            gDuelSetup.nameLanguages[partner] = duelist->nameLanguage;
            strcpy(gDuelSetup.names[partner], duelist->name);
        }
        gDuelSetup.appearances[partner] = duelist->appearance;
        gDuelSetup.facePartColors[partner] = duelist->facePartColor;
        gDuelSetup.thirdPartColors[partner] = duelist->thirdPartColor;
        memcpy(gDuelSetup.selectors[partner], duelist->selectors, PROFILE_SELECTOR_COUNT);
        // Only these five bytes use the caller's slot.
        gDuelSetup.option0[slot] = duelist->options[0];
        gDuelSetup.option7[slot] = duelist->options[1];
        gDuelSetup.option8[slot] = duelist->options[2];
        gDuelSetup.option9[slot] = duelist->options[3];
        gDuelSetup.unk_42C[slot] = duelist->unk_62;
        gDuelSetup.values[partner] = duelist->value;
        DuelProfile_GetWeights(gDuelSetup.weights[partner]);
        DuelSetup_SetDeck(partner, &record.deck);
    } else {
        s32 request = gDuelSetup.requestOverlay18;
        s32 previous = gDuelSetup.unk_0BC;
        s32 id;

        gDuelSetup.requestOverlay18 = 1;
        gDuelSetup.unk_0BC = 0;
        id = DeckList_MapIndexToParticipant(selected & 0x7FFFFFFF) | PORTRAIT_NPC_FLAG;
        DuelSetup_SetOpponentFromRow(partner, id, DeckList_GetParticipantRow(id & 0x7FFFFFFF));
        gDuelSetup.requestOverlay18 = request;
        gDuelSetup.unk_0BC = previous;
    }
    gDuelSetup.unk_0BC = 1;
    gDuelSetup.slotOptions[partner] = 1;
}

void DuelSetup_SetOpponentFromRow(s32 slot, s32 participantId, s32 row) {
    OpponentStatus status;
    s32 npc;
    s32 i;
    const char *name;

    if (row >= DECK_FIXED_FIRST) {
        DuelProfile_ReadOpponentStatusByRow(participantId, row, &status);
    } else {
        DuelProfile_ReadOpponentStatus(participantId, &status);
    }
    DuelSetup_SetName(slot, participantId);
    gDuelSetup.nameLanguages[slot] = SAVE_PROFILE->language;
    if (row >= DECK_FIXED_FIRST) {
        if (data_020b910c.alternateOverlay18) {
            // The game assumes one of the four story flags is set.
            if (func_0201b36c(0x2733)) {
                npc = 0x4C3;
            } else if (func_0201b36c(0x2734)) {
                npc = 0x8AC;
            } else if (func_0201b36c(0x2735)) {
                npc = 0x13A7;
            } else if (func_0201b36c(0x2736)) {
                npc = 0x2E;
            }
            gDuelSetup.appearances[slot] = PORTRAIT_NPC_FLAG | npc;
        } else {
            gDuelSetup.appearances[slot] = SAVE_PROFILE->appearance;
            gDuelSetup.facePartColors[slot] = SAVE_PROFILE->facePartColor;
            gDuelSetup.thirdPartColors[slot] = SAVE_PROFILE->thirdPartColor;
        }
    } else {
        gDuelSetup.appearances[slot] = PORTRAIT_NPC_FLAG | participantId;
        gDuelSetup.facePartColors[slot] = 0;
        gDuelSetup.thirdPartColors[slot] = 0;
    }
    // The common path clears this halfword even after copying it from the profile.
    gDuelSetup.facePartColors[slot] = 0;
    gDuelSetup.unk_42C[slot] = 0;
    if (status.selector != 0xFF) {
        for (i = 0; i < PROFILE_SELECTOR_COUNT; i++) {
            gGameState.duelSetup.selectors[slot][i] = status.selector;
        }
    } else {
        memcpy(gDuelSetup.selectors[slot], SAVE_PROFILE->selectors, PROFILE_SELECTOR_COUNT);
    }
    gDuelSetup.values[slot] = status.value;
    for (i = 0; i < PROFILE_WEIGHT_COUNT; i++) {
        gGameState.duelSetup.weights[slot][i] = status.weights[i];
    }
    // Rows 280 and 281 keep the existing cards but still replace the deck label.
    if (row < DECK_SKIP_FIRST || row > DECK_SKIP_LAST) {
        Deck_Load(&gDuelSetup.decks[slot], DeckList_GetFilePath(row));
    }
    name = DeckList_GetName(row >= 2 ? row + 1 : row);
    if (strlen(name) > DUEL_NAME_LENGTH) {
        strncpy(gDuelSetup.deckNames[slot], name, DUEL_NAME_LENGTH);
        gDuelSetup.deckNames[slot][DUEL_NAME_LENGTH - 2] = '.';
        gDuelSetup.deckNames[slot][DUEL_NAME_LENGTH - 1] = '.';
        gDuelSetup.deckNames[slot][DUEL_NAME_LENGTH] = 0;
    } else {
        strcpy(gDuelSetup.deckNames[slot], name);
    }
    gDuelSetup.deckNameLanguages[slot] = SAVE_PROFILE->language;
    gDuelSetup.markerCids[slot] = status.markerCid;
    gDuelSetup.participantIds[slot] = row;
}

void DuelSetup_SetOpponent(s32 slot, s32 participantId) {
    DuelSetup_SetOpponentFromRow(slot, participantId, DeckList_GetParticipantRow(participantId & 0x7FFFFFFF));
}

// A missing deck keeps the slot's selectors, options and existing deck.
void DuelSetup_SetDuelist(s32 slot, const Duelist *duelist, NamedDeck *deck) {
    MI_CpuCopy8(duelist->identity, gDuelSetup.identities[slot], sizeof(duelist->identity));
    if ((duelist->appearance & PORTRAIT_NPC_FLAG) >> 31) {
        DuelSetup_SetName(slot, (u16)duelist->appearance);
    } else {
        gDuelSetup.nameLanguages[slot] = duelist->nameLanguage;
        strcpy(gDuelSetup.names[slot], duelist->name);
    }
    gDuelSetup.appearances[slot] = duelist->appearance;
    gDuelSetup.facePartColors[slot] = duelist->facePartColor;
    gDuelSetup.thirdPartColors[slot] = duelist->thirdPartColor;
    gDuelSetup.values[slot] = duelist->value;
    memcpy(gDuelSetup.weights[slot], duelist->weights, PROFILE_WEIGHT_COUNT);
    if (deck != NULL) {
        memcpy(gDuelSetup.selectors[slot], duelist->selectors, PROFILE_SELECTOR_COUNT);
        gDuelSetup.option0[slot] = duelist->options[0];
        gDuelSetup.option7[slot] = duelist->options[1];
        gDuelSetup.option8[slot] = duelist->options[2];
        gDuelSetup.option9[slot] = duelist->options[3];
        gDuelSetup.unk_42C[slot] = duelist->unk_62;
        DuelSetup_SetDeck(slot, deck);
    }
}

// The slot name must fit in the shorter Duelist name buffer. Both outputs are required.
void DuelSetup_GetDuelist(s32 slot, Duelist *out, NamedDeck *deck) {
    MI_CpuFill8(out, 0, sizeof(*out));
    DuelSetup_GetDeck(slot, deck);
    MI_CpuCopy8(gDuelSetup.identities[slot], out->identity, sizeof(out->identity));
    out->nameLanguage = gDuelSetup.nameLanguages[slot];
    strcpy(out->name, gDuelSetup.names[slot]);
    out->deckLanguage = deck->nameLanguage;
    out->appearance = gDuelSetup.appearances[slot];
    out->facePartColor = gDuelSetup.facePartColors[slot];
    out->thirdPartColor = gDuelSetup.thirdPartColors[slot];
    memcpy(out->selectors, gDuelSetup.selectors[slot], PROFILE_SELECTOR_COUNT);
    out->options[0] = gDuelSetup.option0[slot];
    out->options[1] = gDuelSetup.option7[slot];
    out->options[2] = gDuelSetup.option8[slot];
    out->options[3] = gDuelSetup.option9[slot];
    out->value = gDuelSetup.values[slot];
    memcpy(out->weights, gDuelSetup.weights[slot], PROFILE_WEIGHT_COUNT);
    out->unk_5C = 1;
    out->unk_5D = 0;
    out->generation = Save_NextGeneration();
    out->unk_62 = gDuelSetup.unk_42C[slot];
}
