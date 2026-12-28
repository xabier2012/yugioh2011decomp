#ifndef DUELIST_H
#define DUELIST_H

#include "deck.h"
#include "save.h"

typedef struct {
    /* 0x00 */ u32 identity[3];
    /* 0x0C */ u32 generation;
    /* 0x10 */ u8 nameLanguage;
    /* 0x11 */ char name[21];
    /* 0x26 */ u8 deckLanguage;
    /* 0x27 */ u8 unk_27;
    /* 0x28 */ u16 value;
    /* 0x2A */ u8 weights[PROFILE_WEIGHT_COUNT];
    /* 0x2F */ u8 rewards[2];
    /* 0x31 */ u8 unk_31;
    /* 0x32 */ u8 unk_32;
    /* 0x33 */ u8 downloadCode;
    /* 0x34 */ u32 appearance;
    /* 0x38 */ u16 facePartColor;
    /* 0x3A */ u16 thirdPartColor;
    /* 0x3C */ u8 selectors[PROFILE_SELECTOR_COUNT];
    /* 0x58 */ u8 options[4];
    /* 0x5C */ u8 unk_5C;
    /* 0x5D */ u8 unk_5D;
    /* 0x5E */ u8 resultCounts[3]; // indexed by duel result minus one
    /* 0x61 */ u8 unk_61;
    /* 0x62 */ u8 unk_62;
    /* 0x63 */ u8 unk_63;
} Duelist; // size 0x64

typedef struct {
    /* 0x00 */ Duelist duelist;
    /* 0x64 */ NamedDeck deck;
} DuelistWithDeck; // size 0x140

const char *Duelist_GetName(s32 participantId);
const char *Duelist_GetTeamName(s32 pair);
void Duelist_BuildLpBarGradient(u16 *palette, u16 color);
u16 Duelist_GetFacePartColor(u16 gender, u16 index);
u16 Duelist_GetThirdPartColor(u16 gender, u16 index);
void Duelist_BuildPlayer(Duelist *out);
void Duelist_BuildPlayerWithDeck(DuelistWithDeck *out);
void Duelist_BuildOpponentWithDeck(s32 participantId, DuelistWithDeck *out);

#endif // DUELIST_H
