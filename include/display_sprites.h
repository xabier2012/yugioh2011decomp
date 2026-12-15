#ifndef DISPLAY_SPRITES_H
#define DISPLAY_SPRITES_H

#include "types.h"

enum {
    DISPLAY_MAIN = 1,
    DISPLAY_SUB = 2
};

typedef struct {
    u16 attributes[3];
    s16 coefficient;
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
