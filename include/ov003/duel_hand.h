#ifndef OV003_DUEL_HAND_H
#define OV003_DUEL_HAND_H

#include "types.h"

#define DUEL_HAND_VISIBLE    7
#define DUEL_HAND_MASK_WORDS 4

// First hand size with arrows. This does not resize the seven display records.
#define DUEL_HAND_MARKER_MIN 8

// Shared with field and pile displays. The location carries the side, zone,
// index and face-up bit, while the last sixteen bytes belong to the sprite.
typedef struct {
    /* 0x00 */ s8 active;
    /* 0x01 */ s8 unk_01;
    /* 0x02 */ s8 unk_02;
    /* 0x03 */ s8 flip;
    /* 0x04 */ s8 unk_04;
    /* 0x05 */ s8 movement;
    /* 0x06 */ s16 x;
    /* 0x08 */ s16 y;
    /* 0x0A */ u16 location;
    /* 0x0C */ s32 cid;
    /* 0x10 */ s32 delay;
    /* 0x14 */ s32 unk_14;
    /* 0x18 */ struct {
        u32 words[4];
    } sprite;
} DuelCardDisplay; // size 0x28

typedef struct {
    /* 0x000 */ DuelCardDisplay cards[DUEL_HAND_VISIBLE];
    /* 0x118 */ s32 side;
    /* 0x11C */ s32 count;
    /* 0x120 */ s32 first;
    /* 0x124 */ s32 unk_124;
    /* 0x128 */ s32 unk_128;
    /* 0x12C */ s32 delay;
    /* 0x130 */ s32 unk_130;
    /* 0x134 */ u32 revealed[DUEL_HAND_MASK_WORDS];
} DuelHand; // size 0x144

s32 DuelHand_GetSlotCount(const DuelHand *hand);
void DuelHand_Refresh(DuelHand *hand, s32 first, BOOL clear);
BOOL DuelHand_IsVisible(DuelHand *hand, s32 index);
BOOL DuelHand_ScrollTo(DuelHand *hand, s32 index);
DuelCardDisplay *DuelHand_GetCard(DuelHand *hand, s32 index);
void DuelHand_Append(DuelHand *hand, const DuelCardDisplay *card);
void DuelHand_Remove(DuelHand *hand, s32 index);

#endif // OV003_DUEL_HAND_H
