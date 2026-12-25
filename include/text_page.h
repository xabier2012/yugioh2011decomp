#ifndef TEXT_PAGE_H
#define TEXT_PAGE_H

#include "types.h"

#define TEXT_NO_RESUME 0xFF

// TextPage_Init clears 0x58 bytes. The dimensions are in tiles, the pen is in pixels.
typedef struct TextPage TextPage;
typedef void (*TextPageDraw)(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);

typedef void (*DrawGlyph)(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);

struct TextPage {
    /* 0x00 */ u32 width;
    /* 0x04 */ u32 wrapWidth;
    /* 0x08 */ u32 height;
    /* 0x0C */ u32 x;
    /* 0x10 */ u32 y;
    /* 0x14 */ s32 language;
    /* 0x18 */ u32 glyphAdvance;
    /* 0x1C */ u32 lineAdvance;
    /* 0x20 */ u32 spaceAdvance;
    /* 0x24 */ s32 maxLineX;
    /* 0x28 */ u8 resumeDelay; // 0xFF draws the whole page
    /* 0x29 */ u8 resumeCountdown;
    /* 0x2A */ u16 resumeX;
    /* 0x2C */ u16 resumeOffset;
    /* 0x2E */ u16 unk_2E;
    /* 0x30 */ u16 resumeSize;
    /* 0x32 */ u16 full;
    /* 0x34 */ u16 singleLine;
    /* 0x36 */ u16 useSpaceAdvance;
    /* 0x38 */ u16 indent;
    /* 0x3A */ u16 rightMargin;
    /* 0x3C */ u16 bottomMargin;
    /* 0x3E */ u16 fixedLatinAdvance;
    /* 0x40 */ u16 color;
    /* 0x42 */ u16 shadow;
    /* 0x44 */ char *next;
    /* 0x48 */ u8 *resumeTiles;
    /* 0x4C */ TextPageDraw resumeDraw;
    /* 0x50 */ void (*onMarker)(s32 x, s32 y);
    /* 0x54 */ char marker;
    /* 0x55 */ u8 unk_55[3];
};

extern TextPage gTextPage;

void TextPage_BuildPalette(u16 *palette, s32 foreground, s32 background);
void TextPage_SetColors(s32 color, s32 shadow);
void TextPage_SetPageColors(TextPage *page, s32 color, s32 shadow);
s32 TextPage_GetColor(void);
void TextPage_Init(TextPage *page, s32 width, s32 height);
void Font_SetLanguage(s32 language);
void TextPage_SetAdvances(TextPage *page, s32 glyph, s32 line);
void TextPage_SetSpaceAdvance(TextPage *page, s32 advance);
void TextPage_SetWrapWidth(TextPage *page, u32 width);
void TextPage_GetPen(TextPage *page, u32 *x, u32 *y);
char *TextPage_GetNext(const TextPage *page);
BOOL TextPage_IsAtEnd(const TextPage *page);
BOOL TextPage_IsFull(const TextPage *page);
void TextPage_FillTilemap(TextPage *page, u16 *map, s32 firstTile, s32 palette);
void TextPage_SetTilemapPalette(TextPage *page, u16 *map, s32 width, s32 height, s32 palette);
void TextPage_SetMargins(TextPage *page, s32 right, s32 bottom);

void Font_DrawLC4bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawLCWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawLC8bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFW4bppSingle(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFW4bppMixed(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFW4bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_SkipGlyph(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFWMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFWWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFW8bppLatin(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFW8bppMixed(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFW8bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFW8bppWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFWLinear(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
void Font_DrawFWLinearMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
s32 TextPage_GetGlyphAdvance(const TextPage *page, s32 size);
BOOL Text_IsProhibitedLineStart(const char *text);

void TextPage_Render(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size, DrawGlyph draw);
void TextPage_Draw(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_Measure(TextPage *page, const char *text, s32 x, s32 y, s32 size);
void TextPage_DrawShadowed(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawFWOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawFW8bpp(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawFW8bppOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawLinear(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawLinearOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawSinglePass(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawLCShadowed(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawLCOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
void TextPage_DrawLC8bpp(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size);
s32 Text_MeasureWidth(const char *text, s32 size);
s32 Text_MeasureWidthWithAdvance(const char *text, s32 advance, s32 size);
u32 Text_MeasureBounds(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size);
u32 Text_MeasurePackedPen(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size);
s32 Text_MeasureLineIndex(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size);
s32 Text_MeasureFixedWidth(const char *text, s32 size, s32 advance);
s32 Text_MeasureWidthWithSpace(const char *text, s32 size, s32 space);
BOOL TextPage_Resume(TextPage *page);
BOOL Text_CannotStartLine(const char *text);

#endif // TEXT_PAGE_H
