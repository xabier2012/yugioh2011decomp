// Build duelist records for the saved player and deck list opponents.
#pragma thumb on

#include "duelist.h"

#include "duel_profile.h"
#include "functions.h"
#include "mi.h"
#include "portrait.h"
#include "string.h"

// The library writes a twelve-byte identity from the profile block at +0x84.
void func_0205ad48(const void *source, u32 *identity);

// The name and the first deck each carry their own language byte.
void Duelist_BuildPlayer(Duelist *out) {
    MI_CpuFill8(out, 0, sizeof(*out));
    func_0205ad48(SAVE_PROFILE->identitySource, out->identity);
    out->nameLanguage = SAVE_PROFILE->textLanguage;
    strcpy(out->name, SAVE_PROFILE->playerName);
    out->deckLanguage = SAVE_PROFILE->decks[0].nameLanguage;
    out->appearance = SAVE_PROFILE->appearance;
    out->unk_38 = SAVE_PROFILE->unk_58;
    out->unk_3A = SAVE_PROFILE->unk_5A;
    memcpy(out->selectors, SAVE_PROFILE->selectors, sizeof(out->selectors));
    out->options[0] = SAVE_PROFILE->options[0];
    out->options[1] = SAVE_PROFILE->options[7];
    out->options[2] = SAVE_PROFILE->options[8];
    out->options[3] = SAVE_PROFILE->options[9];
    out->value = PROFILE_VALUES->value1;
    DuelProfile_GetWeights(out->weights);
    out->rewards[0] = SAVE_PROFILE->rewards[0];
    out->rewards[1] = SAVE_PROFILE->rewards[1];
    out->unk_31 = SAVE_PROFILE->unk_DF;
    out->unk_32 = SAVE_PROFILE->unk_E0;
    out->unk_62 = SAVE_PROFILE->unk_3318;
    out->unk_5E = out->unk_5F = out->unk_60 = 0;
    out->unk_5C = 1;
    out->unk_5D = 0;
    out->generation = Save_NextGeneration();
}

void Duelist_BuildPlayerWithDeck(DuelistWithDeck *out) {
    Duelist_BuildPlayer(&out->duelist);
    MI_CpuCopy8(&SAVE_PROFILE->decks[0], &out->deck, sizeof(out->deck));
}

void Duelist_BuildOpponentWithDeck(s32 participantId, DuelistWithDeck *out) {
    OpponentStatus status;
    NamedDeck *deck = &out->deck;
    const char *name;
    s32 i;

    MI_CpuFill8(out, 0, sizeof(*out));
    out->duelist.identity[2] = participantId;
    DuelProfile_ReadOpponentStatus(participantId, &status);
    out->duelist.appearance = PORTRAIT_NPC_FLAG | participantId;
    for (i = 0; i < PROFILE_SELECTOR_COUNT; i++) {
        out->duelist.selectors[i] = status.selector;
    }
    out->duelist.value = status.value;
    for (i = 0; i < PROFILE_WEIGHT_COUNT; i++) {
        out->duelist.weights[i] = status.weights[i];
    }
    // The filename takes the original ID. Only the name lookup uses the mapped row.
    Deck_Load(&deck->deck, DeckList_GetFilePath(participantId));
    name = DeckList_GetName(DeckList_GetParticipantRow(participantId));
    if (strlen(name) > DECK_NAME_LENGTH) {
        strncpy(deck->name, name, DECK_NAME_LENGTH);
        deck->name[DECK_NAME_LENGTH - 2] = '.';
        deck->name[DECK_NAME_LENGTH - 1] = '.';
        deck->name[DECK_NAME_LENGTH] = 0;
    } else {
        strcpy(deck->name, name);
    }
    deck->nameLanguage = PROFILE_OPTIONS->language;
    deck->markerCid = status.markerCid;
    out->duelist.unk_5E = out->duelist.unk_5F = out->duelist.unk_60 = 0;
    out->duelist.unk_5C = 1;
    out->duelist.unk_5D = 0;
}
