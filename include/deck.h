#ifndef DECK_H
#define DECK_H

#include "types.h"

// A deck in memory (loaded from a .ydc file by Deck_Load, src/main/deck.c).
// Save_UnpackDeck in save.c puts cards marked in the side bitmap at +0x84.
// Of the remaining cards, Synchro and Fusion Monsters go to the extra deck at +0xA2.
typedef struct {
    /* 0x00 */ u32 mainCount;
    /* 0x04 */ u32 sideCount;
    /* 0x08 */ u32 extraCount;
    /* 0x0C */ u16 main[60];
    /* 0x84 */ u16 side[15];
    /* 0xA2 */ u16 extra[15];
} Deck; // size 0xC0

// A deck and its name as used by the save system.
typedef struct {
    /* 0x00 */ u8 unk_00;
    /* 0x01 */ char name[0x15];
    /* 0x16 */ u16 unk_16;
    /* 0x18 */ u8 unk_18;
    /* 0x1C */ Deck deck;
} NamedDeck; // size 0xDC

s32 DeckList_GetCount(void);
s32 DeckList_GetParticipantId(s32 deckIndex);

#endif // DECK_H
