#ifndef DECK_H
#define DECK_H

#include "types.h"

// A deck in memory (loaded from a .ydc file by func_02018230, src/main/func_02018230.c).
// The section sizes follow from the array lengths. Which of the 0x84/0xA2 arrays is the side
// deck and which the extra deck is inferred, not verified: the main deck is checked together
// with the 0x84 array, and a .ydc file stores the 0xA2 array before the 0x84 one.
typedef struct {
    /* 0x00 */ u32 mainCount;
    /* 0x04 */ u32 sideCount;
    /* 0x08 */ u32 extraCount;
    /* 0x0C */ u16 main[60];
    /* 0x84 */ u16 side[15];
    /* 0xA2 */ u16 extra[15];
} Deck; // size 0xC0

#endif // DECK_H
