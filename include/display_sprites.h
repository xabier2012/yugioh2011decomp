#ifndef DISPLAY_SPRITES_H
#define DISPLAY_SPRITES_H

#include "types.h"

enum {
    DISPLAY_MAIN = 1,
    DISPLAY_SUB = 2
};

typedef union {
    struct {
        /* 0x00 */ u16 attributes[3];
        /* 0x06 */ s16 coefficient;
    };
    struct {
        /* 0x00 */ u32 y : 8;
        /* 0x00 */ u32 affineMode : 2;
        /* 0x00 */ u32 mode : 2;
        /* 0x00 */ u32 mosaic : 1;
        /* 0x00 */ u32 color256 : 1;
        /* 0x00 */ u32 shape : 2;
        /* 0x00 */ u32 attr1 : 16;
        /* 0x04 */ u32 tile : 10;
        /* 0x04 */ u32 priority : 2;
        /* 0x04 */ u32 palette : 4;
        /* 0x04 */ u32 affineParam : 16;
    } fields;
} DisplayOamEntry;

typedef struct {
    DisplayOamEntry entries[4];
} DisplayAffineSlot;

typedef struct {
    DisplayOamEntry entry;
    s16 next;
    u16 unk_A;
} DisplaySprite;

DisplayAffineSlot *Display_GetAffineSlot(s32 display, s32 index);
void Display_AllocBuffers(s32 displays);
void Display_FreeBuffer(s32 display);
void Display_ClearSprites(s32 display);
DisplaySprite *Display_AllocSprite(s32 display, s32 bucket);
void Display_FlushSprites(s32 display);

#endif // DISPLAY_SPRITES_H
