#ifndef DECK_H
#define DECK_H

#include "types.h"

#define DECK_MAIN_MIN 40
#define DECK_MAIN_MAX 60
#define DECK_SIDE_MAX 15
#define DECK_EXTRA_MAX 15

// A deck in memory (loaded from a .ydc file by Deck_Load, src/main/deck.c).
// Save_UnpackDeck in save.c puts cards marked in the side bitmap at +0x84.
// Of the remaining cards, Synchro and Fusion Monsters go to the extra deck at +0xA2.
typedef struct {
    /* 0x00 */ u32 mainCount;
    /* 0x04 */ u32 sideCount;
    /* 0x08 */ u32 extraCount;
    /* 0x0C */ u16 main[DECK_MAIN_MAX];
    /* 0x84 */ u16 side[DECK_SIDE_MAX];
    /* 0xA2 */ u16 extra[DECK_EXTRA_MAX];
} Deck; // size 0xC0

// A deck and its name as used by the save system.
#define DECK_NAME_LENGTH 20

typedef struct {
    /* 0x00 */ u8 nameLanguage;
    /* 0x01 */ char name[DECK_NAME_LENGTH + 1];
    /* 0x16 */ u16 markerCid;
    /* 0x18 */ u8 unk_18;
    /* 0x1C */ Deck deck;
} NamedDeck; // size 0xDC

const char *DeckList_GetStructureDeckStem(s32 index);
s32 DeckList_GetCount(void);
const char *DeckList_GetFilePath(s32 index);
s32 DeckList_GetParticipantId(s32 deckIndex);
s32 DeckList_MapIndexToParticipant(s32 deckIndex);
u32 DeckList_ResolvePortrait(u32 appearance);
s32 DeckList_GetParticipantRow(s32 participantId);
const char *DeckList_GetParticipantName(s32 deckIndex);
const char *DeckList_GetName(s32 index);
BOOL Deck_Load(Deck *deck, const char *path);
BOOL Deck_CheckCurrentLimits(const Deck *deck);
BOOL Deck_CheckLimits(const Deck *deck, u8 selection);
void DuelSetup_SetDeck(s32 slot, NamedDeck *src);
void DuelSetup_GetDeck(s32 slot, NamedDeck *dst);
void DuelSetup_SetName(s32 slot, s32 id);

#endif // DECK_H
