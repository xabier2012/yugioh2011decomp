// Tile-based text pages and font palette setup.
#pragma thumb on

#include <mi.h>

#include "text_page.h"
#include "variables.h"

#define MAP_WIDTH          32
#define TEXT_JAPANESE      0
#define TEXT_KOREAN        6
#define TEXT_SINGLE_BYTE   2
#define TEXT_COLOR         6
#define TEXT_LANGUAGE      9
#define TEXT_SHADOW        10
#define TEXT_DEFAULT_COLOR 15
#define TEXT_NO_RESUME     0xFF

TextPage gTextPage;

#pragma optimize_for_size off

// The two endpoints are exact. Intermediate colors use sixteenths, not fifteenths.

void TextPage_BuildPalette(u16 *palette, s32 foreground, s32 background) {
    s32 endpoints[2][3];
    s32 color[3];
    s32 i, channel;

    endpoints[0][0] = background & 31;
    endpoints[0][1] = (background & 0x3E0) >> 5;
    endpoints[0][2] = (background & 0x7C00) >> 10;
    endpoints[1][0] = foreground & 31;
    endpoints[1][1] = (foreground & 0x3E0) >> 5;
    endpoints[1][2] = (foreground & 0x7C00) >> 10;
    palette[0] = background;
    for (i = 1; i < 15; i++) {
        for (channel = 0; channel < 3; channel++) {
            color[channel] = (endpoints[0][channel] * (16 - i) + endpoints[1][channel] * i + 8) / 16;
        }
        palette[i] = color[0] | (color[1] << 5) | (color[2] << 10);
    }
    palette[i] = foreground;
}

void TextPage_SetColors(s32 color, s32 shadow) {
    gTextPage.color = color;
    gTextPage.shadow = shadow;
    gTextState[TEXT_COLOR] = color;
    gTextState[TEXT_SHADOW] = shadow;
}

void TextPage_SetPageColors(TextPage *page, s32 color, s32 shadow) {
    page->color = color;
    page->shadow = shadow;
    gTextState[TEXT_COLOR] = color;
    gTextState[TEXT_SHADOW] = shadow;
}

s32 TextPage_GetColor(void) {
    return gTextPage.color;
}

void TextPage_Init(TextPage *page, s32 width, s32 height) {
    MIi_CpuClear32(0, page, sizeof(TextPage));
    page->width = (u16)width;
    page->height = (u16)height;
    page->color = TEXT_DEFAULT_COLOR;
    page->resumeMode = TEXT_NO_RESUME;
}

void Font_SetLanguage(s32 language) {
    gTextState[TEXT_LANGUAGE] = language;
    gTextState[TEXT_SINGLE_BYTE] = language != TEXT_JAPANESE && language != TEXT_KOREAN;
}

void TextPage_SetAdvances(TextPage *page, s32 glyph, s32 line) {
    page->glyphAdvance = (u8)glyph;
    page->lineAdvance = (u8)line;
}

// Negative values disable the override without changing its stored width.
void TextPage_SetSpaceAdvance(TextPage *page, s32 advance) {
    if (advance >= 0) {
        page->spaceAdvance = (u8)advance;
        page->useSpaceAdvance = TRUE;
    } else {
        page->useSpaceAdvance = FALSE;
    }
}

void TextPage_SetWrapWidth(TextPage *page, u32 width) {
    page->wrapWidth = width;
}

void TextPage_GetPen(TextPage *page, u32 *x, u32 *y) {
    *x = page->x;
    *y = page->y;
}

char *TextPage_GetNext(const TextPage *page) {
    return page->next;
}

BOOL TextPage_IsAtEnd(const TextPage *page) {
    return !(page->next && *page->next);
}

BOOL TextPage_IsFull(const TextPage *page) {
    return page->full;
}

void TextPage_FillTilemap(TextPage *page, u16 *map, s32 firstTile, s32 palette) {
    u32 row, column;

    for (row = 0; row < page->height; row++) {
        for (column = 0; column < page->width; column++) {
            *map++ = firstTile++ | ((u32)palette << 12);
        }
        map += MAP_WIDTH - page->width;
    }
}

// The rectangle has its own dimensions. Keep tile numbers and flip bits.
void TextPage_SetTilemapPalette(TextPage *page, u16 *map, s32 width, s32 height, s32 palette) {
    s32 row, column;

    for (row = 0; row < height; row++) {
        for (column = 0; column < width; column++) {
            *map = (*map & 0xFFF) | ((u32)palette << 12);
            map++;
        }
        map += MAP_WIDTH - width;
    }
}

#pragma optimize_for_size reset

void TextPage_SetMargins(TextPage *page, s32 right, s32 bottom) {
    page->rightMargin = right;
    page->bottomMargin = bottom;
}
