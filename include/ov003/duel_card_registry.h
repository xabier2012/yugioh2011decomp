#ifndef OV003_DUEL_CARD_REGISTRY_H
#define OV003_DUEL_CARD_REGISTRY_H

#include "types.h"

// A duel instance indexes this table. The low bit of the index selects the side.
typedef struct {
    /* 0x0 */ u32 cid : 14;
    /* 0x0 */ u32 artwork : 3;
    /* 0x0 */ u32 unk_17 : 2;
    /* 0x4 */ u16 effectHead;
    /* 0x6 */ u16 unk_06;
} DuelCardInstance; // size 0x8

extern DuelCardInstance data_ov003_0229c33c[];

#endif // OV003_DUEL_CARD_REGISTRY_H
