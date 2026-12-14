#ifndef CARD_H
#define CARD_H

// The card database: the card tables of bin2.pac (docs/formats/cards.md) and the texts and
// pictures that go with them. One original file, split for now into src/main/func_02029744.c,
// func_02029984.c and func_02029ce0.c (see the first).

#include "types.h"

// A card id (cid) runs from 0xD48 to 0x24E8. CARD_IntID.bin turns it into an internal id: bits
// 0-13 are the index of the card's record in CARD_Prop.bin and of its entry in CARD_Indx_#.bin
// (0: no card), bits 14 and 15 are flags (docs/formats/cards.md, "Internal ids").
#define CID_FIRST 0xD48
#define CID_END 0x24E9

// A record of CARD_Prop.bin (indexed by internal id; record 0 is empty).
typedef struct {
    /* 0x0 */ u32 cid : 14;
    /* 0x0 */ u32 atk : 9; // / 10
    /* 0x0 */ u32 def : 9; // / 10
    /* 0x4 */ u32 unk_04;
} CardProp; // size 0x8

// The loaded files. The caller owns this block and hands it over with func_02029744.
typedef struct {
    /* 0x00 */ s32 language; // replaces the '#' of the file names
    /* 0x04 */ char *names;  // CARD_Name_#.bin
    /* 0x08 */ u32 *index;   // CARD_Indx_#.bin
    /* 0x0C */ void *sort;   // CARD_Sort_#.bin
    /* 0x10 */ void *unk_10;
    /* 0x14 */ u32 *dlgIndex; // entries 500-579 of DLG_Indx_#.bin
    /* 0x18 */ char *dlgText; // the texts of those entries
    /* 0x1C */ u8 unk_1C[0x30 - 0x1C];
    /* 0x30 */ void *unk_30; // card/CARD_5bg24x32_idx.bin
    /* 0x34 */ u8 unk_34[4];
    /* 0x38 */ CardProp *props; // CARD_Prop.bin, whole; NULL: read records into the cache
    /* 0x3C */ u16 *intIds;     // CARD_IntID.bin
    /* 0x40 */ void *unk_40;
} CardFiles; // size 0x44

// When CARD_Prop.bin is not loaded whole, its records are read one at a time into a cache of
// CARD_CACHE_SIZE records, found through a binary search tree keyed by internal id.
#define CARD_CACHE_SIZE 301

// A node of the cache's search tree. Node i describes cache slot i.
typedef struct {
    /* 0x0 */ s16 key;  // internal id; -1: free
    /* 0x2 */ s16 slot; // in the cache, the node's own index
    /* 0x4 */ s16 left;
    /* 0x6 */ s16 right;
    /* 0x8 */ s16 parent; // -1: the root
} CardCacheNode; // size 0xA

typedef struct {
    /* 0x00 */ s16 cacheHead; // oldest record, replaced when the cache is full
    /* 0x02 */ s16 cacheTail; // next slot to fill
    /* 0x04 */ s16 root;
    /* 0x06 */ u8 unk_06[2];
    /* 0x08 */ s32 unk_08;
    /* 0x0C */ CardCacheNode *nodes;
    /* 0x10 */ CardFiles *files;
    /* 0x14 */ u8 unk_14[8];
    /* 0x1C */ CardProp *cache;
    /* 0x20 */ u8 unk_20[0x10];
} UnkStruct_02121a5c; // size 0x30

extern UnkStruct_02121a5c data_02121a5c;

// Strings of the card file that more than one of its parts uses (not claimed yet).
extern const char data_020ab700[]; // "bin2/CARD_IntID.bin"
extern const char data_020ab730[]; // "bin2/CARD_Indx_#.bin"
extern const char data_020ab748[]; // "bin2/CARD_Name_#.bin"

// func_02029744.c, func_02029984.c and func_02029ce0.c; the ones in between do not match yet.
void func_02029744(CardFiles *files);
void func_0202975c(CardFiles *files);
void func_02029768(void);
void func_020297c4(s32 language);
void func_02029850(void);
CardCacheNode *func_02029930(s16 *index, s32 id);
void func_02029984(s16 id);
s32 func_02029b90(s32 id);
CardProp *func_02029c0c(s16 id);
void func_02029ce0(s32 language);
void func_02029ddc(void);
u16 func_02029e1c(s32 cid);
s32 func_02029e4c(s32 cid);
BOOL func_02029e60(s32 cid);
BOOL func_02029e80(s32 cid);
s32 func_02029e9c(s32 id);

#endif // CARD_H
