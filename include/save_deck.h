#ifndef SAVE_DECK_H
#define SAVE_DECK_H

#include "types.h"
#include "deck.h"

typedef struct {
    /* 0x00 */ u32 type : 1;
    /* 0x00 */ u32 flag : 1;
    /* 0x00 */ u32 marker : 7;
    /* 0x00 */ u32 count : 7;
    /* 0x00 */ u32 first : 14;
    /* 0x00 */ u32 special : 2;
    /* 0x04 */ u8 bytes[148];
} PackedDeck; // size 0x98

void Save_InitStarterDecks(void);
void Save_SetDeckFlag(s32 mode, s32 index, BOOL value);
s32 Save_PackDeck(PackedDeck *buffer, const NamedDeck *src);
BOOL Save_UnpackDeck(NamedDeck *dest, PackedDeck *buffer);

#endif // SAVE_DECK_H
