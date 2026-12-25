#ifndef TEXT_PAGE_H
#define TEXT_PAGE_H

#include "types.h"

// TextPage_Init clears 0x58 bytes. The dimensions are in tiles, the pen is in pixels.
typedef struct {
    /* 0x00 */ u32 width;
    /* 0x04 */ u32 unk_04;
    /* 0x08 */ u32 height;
    /* 0x0C */ u32 x;
    /* 0x10 */ u32 y;
    /* 0x14 */ u8 unk_14[4];
    /* 0x18 */ u32 glyphAdvance;
    /* 0x1C */ u32 lineAdvance;
    /* 0x20 */ u8 unk_20[0x12];
    /* 0x32 */ u16 full;
    /* 0x34 */ u8 unk_34[0x0C];
    /* 0x40 */ u16 color;
    /* 0x42 */ u16 shadow;
    /* 0x44 */ char *next;
    /* 0x48 */ u8 unk_48[0x10];
} TextPage;

extern TextPage gTextPage;

void TextPage_SetAdvances(TextPage *page, s32 glyph, s32 line);
void TextPage_Init(TextPage *page, s32 width, s32 height);
void TextPage_FillTilemap(TextPage *page, u16 *map, s32 firstTile, s32 palette);
void TextPage_Draw(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawSinglePass(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_SetColors(s32 color, s32 shadow);
BOOL Text_CannotStartLine(const char *text);

#endif // TEXT_PAGE_H
