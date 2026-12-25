// FW and LCFont sheets, tile-based text pages and font palette setup.
#pragma thumb on

#include "text_page.h"

#include <mi.h>
#include <os.h>

#include "file.h"
#include "font.h"
#include "heap.h"
#include "variables.h"

#define TEXT_HALF_COLORS       0
#define TEXT_ADVANCE_SIZE      8
#define FONT_GROUP             2
#define FONT_PREFIX_SIZE       0x1000
#define FONT_PATH_SIZE         32
#define FONT_KOREAN_MIDDLE_DOT 0xA1A4

#define MAP_WIDTH          32
#define TEXT_SINGLE_BYTE   2
#define TEXT_COLOR         6
#define TEXT_SHADOW        10
#define TEXT_DEFAULT_COLOR 15
#define TEXT_NO_RESUME     0xFF

enum {
    FONT_PATH_FW,
    FONT_PATH_LZ,
    FONT_PATH_RAW,
    FONT_PATH_COUNT
};

extern const u8 *Font_GetFWGlyph(s32 code, s32 height);

extern const char sFontFWPath[]; // "/font/%s.bin"
extern const char sFontLCPath[]; // "/LCFont/%s.LZbin"
extern const char sFontKoreanPath[]; // "/LCFont/%s.bin"
extern const char sFontLC08Path[]; // "/LCFont/LC08.LZbin"

#define FONT_PATHS { sFontFWPath, sFontLCPath, sFontKoreanPath }

// The file stems occupy word-padded slots. The compiler sorts these and the
// three independent path tables by size, including a tie between 12-byte entries.
static char sFontLC16[8] = "LC16";
static char sFontLC08[8] = "LC08";
static char sFontLC12[8] = "LC12";
static char sFontLC10[8] = "LC10";
static char sFontFWWide16[12] = "fw_r1616a";
static const char *sFontPairPaths[FONT_PATH_COUNT] = FONT_PATHS;
static char sFontLCLatin16[12] = "lc_latin16";
static char sFontLCLatin12[12] = "lc_latin12";
static char sFontLCLatin10[12] = "lc_latin10";
static char sFontLCLatin08[12] = "lc_latin08";
static char sFontFWWide10[12] = "fw_r1010a";
static char sFontFWWide14[12] = "fw_r1414a";
static const char *sFontBufferPaths[FONT_PATH_COUNT] = FONT_PATHS;
static char sFontFWLatin10[12] = "fw_r1010l";
static char sFontFWWide12[12] = "fw_r1212a";
static char sFontFWWide08[12] = "fw_r0808a";
static char sFontKorean14[12] = "LC_KOR14";
static char sFontFWLatin08[12] = "fw_r0808l";
static char sFontFWLatin14[12] = "fw_r1414l";
static char sFontFWLatin12[12] = "fw_r1212l";
static const char *sFontMaskPaths[FONT_PATH_COUNT] = FONT_PATHS;
static char sFontKorean12[12] = "LC_KOR12";
static char sFontKorean10[12] = "LC_KOR10";
static char sFontFWLatin16[12] = "fw_r1616l";

const char *const gFontNames[FONT_COUNT][FONT_SIDES] = {
    { sFontFWLatin08, sFontFWWide08 },
    { sFontFWLatin10, sFontFWWide10 },
    { sFontFWLatin12, sFontFWWide12 },
    { sFontFWLatin14, sFontFWWide14 },
    { sFontFWLatin16, sFontFWWide16 },
    { sFontLCLatin08, sFontLC08 },
    { sFontLCLatin10, sFontLC10 },
    { sFontLCLatin12, sFontLC12 },
    { sFontLCLatin16, sFontLC16 },
    { sFontLCLatin10, sFontKorean10 },
    { sFontLCLatin12, sFontKorean12 },
    { sFontLCLatin12, sFontKorean14 },
};

TextPage gTextPage;
void *gFontSheets[FONT_COUNT][FONT_SIDES];
u8 sFontFWGlyph[128];

#pragma optimize_for_size off

u8 *Font_AdjustFWColors(u8 *glyph, s32 length)
{
    s32 i;
    u8 *p;

    if (gTextState[TEXT_HALF_COLORS] != 0) {
        p = glyph;
        for (i = 0; i < length; i++, p++) {
            u8 high = (*p & 0xF0) >> 4;
            u8 low = *p & 0xF;

            // Halve each palette index without carrying a bit into the next pixel.
            *p = ((high >> 1) << 4) | (low >> 1);
        }
    }
    return glyph;
}

u8 *Font_CopyFWGlyph(s32 code, s32 height)
{
    // Even the smaller fonts copy the full buffer. Only the leading rows are drawn.
    MI_CpuCopy8(Font_GetFWGlyph(code, height), sFontFWGlyph, sizeof(sFontFWGlyph));
    return Font_AdjustFWColors(sFontFWGlyph, sizeof(sFontFWGlyph));
}

s32 Font_GetKoreanShift(s32 code, s32 height)
{
    s32 pixels = 0;

    switch ((u16)code) {
    case '"':
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    case '.':
        switch (height) {
        case 10:
            pixels = 4;
            break;
        case 12:
            pixels = 5;
            break;
        case 14:
            pixels = 3;
            break;
        }
        break;
    case ',':
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 3;
            break;
        }
        break;
    case FONT_KOREAN_MIDDLE_DOT:
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    }
    return pixels;
}

// Zero asks the caller to use the normal advance.
s32 Font_GetKoreanAdvance(s32 code, s32 height)
{
    s32 pixels = 0;

    switch ((u16)code) {
    case '"':
        switch (height) {
        case 10:
            pixels = 5;
            break;
        case 12:
            pixels = 5;
            break;
        case 14:
            pixels = 7;
            break;
        }
        break;
    case '.':
        switch (height) {
        case 10:
            pixels = 3;
            break;
        case 12:
            pixels = 3;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    case ',':
        switch (height) {
        case 10:
            pixels = 4;
            break;
        case 12:
            pixels = 4;
            break;
        case 14:
            pixels = 4;
            break;
        }
        break;
    case FONT_KOREAN_MIDDLE_DOT:
        switch (height) {
        case 10:
            pixels = 5;
            break;
        case 12:
            pixels = 5;
            break;
        case 14:
            pixels = 7;
            break;
        }
        break;
    case '0':
    case '1':
    case '2':
    case '3':
    case '4':
    case '5':
    case '6':
    case '7':
    case '8':
    case '9':
    case '~':
        if (height != 0) {
            pixels = height;
        }
        break;
    }
    return pixels;
}

s32 Font_RemapMask(s32 mask)
{
    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN) {
        if (mask & (1 << FONT_LC10)) {
            mask &= ~(1 << FONT_LC10);
            mask |= 1 << FONT_KOR10;
        }
        if (mask & (1 << FONT_LC12)) {
            mask &= ~(1 << FONT_LC12);
            mask |= 1 << FONT_KOR12;
        }
    }
    return mask;
}

// Both pair loaders try the raw LCFont path if the compressed member is missing.
// Every requested member must exist in one of the formats.
void Font_LoadPairs(s32 mask)
{
    char path[FONT_PATH_SIZE];
    s32 slot, side, format;
    void *data;

    Font_Reset();
    mask = Font_RemapMask(mask);
    for (slot = 0; slot < FONT_COUNT; slot++) {
        if ((mask >> slot) & 1) {
            for (side = 0; side < FONT_SIDES; side++) {
                format = slot >= FONT_LC08 ? FONT_PATH_LZ : FONT_PATH_FW;
                for (;;) {
                    OS_SPrintf(path, sFontPairPaths[format], gFontNames[slot][side]);
                    if (RomFile_Exists(path)) {
                        data = File_Load(path, 4, FONT_GROUP);
                        if (data) {
                            gFontSheets[slot][side] = data;
                        }
                        break;
                    }
                    format++;
                }
            }
        }
    }
}

// Overlay 6 tests this bitwise intersection against zero.
u32 Font_GetPairBits(s32 slot)
{
    return (u32)gFontSheets[slot][FONT_LATIN] & (u32)gFontSheets[slot][FONT_WIDE];
}

// The caller must supply empty slots and enough storage for both sheets.
// A populated slot makes the original retry the same pointer indefinitely.
void Font_LoadInto(s32 mask, u8 *dest, s32 remaining)
{
    char path[FONT_PATH_SIZE];
    s32 slot, side, format, size;

    mask = Font_RemapMask(mask);
    for (slot = 0; slot < FONT_COUNT; slot++) {
        if ((mask >> slot) & 1) {
            for (side = 0; side < FONT_SIDES; side++) {
                format = slot >= FONT_LC08 ? FONT_PATH_LZ : FONT_PATH_FW;
                for (;;) {
                    if (gFontSheets[slot][side]) {
                        continue;
                    }
                    OS_SPrintf(path, sFontBufferPaths[format], gFontNames[slot][side]);
                    if (RomFile_Exists(path)) {
                        size = File_LoadInto(path, dest, remaining);
                        gFontSheets[slot][side] = dest;
                        dest += size;
                        dest = (u8 *)(((u32)dest + 3) & ~3);
                        remaining -= (size + 3) & ~3;
                        break;
                    }
                    format++;
                }
            }
        }
    }
}

void Font_LoadLC08Prefix(void)
{
    void *sheet;

    Font_Reset();
    if (!gFontSheets[FONT_LC08][FONT_WIDE]) {
        gFontSheets[FONT_LC08][FONT_WIDE] = Heap_Alloc(FONT_PREFIX_SIZE, 4, FONT_GROUP);
        sheet = File_Load(sFontLC08Path, 4, FONT_GROUP);
        MIi_CpuCopyFast(sheet, gFontSheets[FONT_LC08][FONT_WIDE], FONT_PREFIX_SIZE);
        Heap_Free(sheet);
    }
}

// Unlike the pair loaders, this takes literal slot bits and loads just one side.
void Font_LoadMask(s32 mask)
{
    char path[FONT_PATH_SIZE];
    s32 slot, format;
    void *data;

    Font_Reset();
    for (slot = 0; slot < FONT_COUNT; slot++) {
        if ((mask >> slot) & 1) {
            format = FONT_PATH_FW;
            if (slot >= FONT_KOR10) {
                format = FONT_PATH_RAW;
            } else if (slot >= FONT_LC08) {
                format = FONT_PATH_LZ;
            }
            if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN && slot >= FONT_KOR10) {
                OS_SPrintf(path, sFontMaskPaths[format], gFontNames[slot][FONT_WIDE]);
            } else {
                OS_SPrintf(path, sFontMaskPaths[format], gFontNames[slot][FONT_LATIN]);
            }
            data = File_Load(path, 4, FONT_GROUP);
            if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN && slot >= FONT_KOR10) {
                if (data) {
                    gFontSheets[slot][FONT_WIDE] = data;
                }
            } else {
                if (data) {
                    gFontSheets[slot][FONT_LATIN] = data;
                }
            }
        }
    }
}

// Sheets in caller storage are forgotten here. Only group 2 is freed.
void Font_Reset(void)
{
    Heap_FreeGroup(FONT_GROUP);
    MIi_CpuClear32(0, gFontSheets, sizeof(gFontSheets));
    gTextState[TEXT_ADVANCE_SIZE] = 0;
}

// The two endpoints are exact. Intermediate colors use sixteenths, not fifteenths.

void TextPage_BuildPalette(u16 *palette, s32 foreground, s32 background)
{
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

void TextPage_SetColors(s32 color, s32 shadow)
{
    gTextPage.color = color;
    gTextPage.shadow = shadow;
    gTextState[TEXT_COLOR] = color;
    gTextState[TEXT_SHADOW] = shadow;
}

void TextPage_SetPageColors(TextPage *page, s32 color, s32 shadow)
{
    page->color = color;
    page->shadow = shadow;
    gTextState[TEXT_COLOR] = color;
    gTextState[TEXT_SHADOW] = shadow;
}

s32 TextPage_GetColor(void)
{
    return gTextPage.color;
}

void TextPage_Init(TextPage *page, s32 width, s32 height)
{
    MIi_CpuClear32(0, page, sizeof(TextPage));
    page->width = (u16)width;
    page->height = (u16)height;
    page->color = TEXT_DEFAULT_COLOR;
    page->resumeMode = TEXT_NO_RESUME;
}

void Font_SetLanguage(s32 language)
{
    gTextState[TEXT_LANGUAGE] = language;
    gTextState[TEXT_SINGLE_BYTE] = language != TEXT_JAPANESE && language != TEXT_KOREAN;
}

void TextPage_SetAdvances(TextPage *page, s32 glyph, s32 line)
{
    page->glyphAdvance = (u8)glyph;
    page->lineAdvance = (u8)line;
}

// Negative values disable the override without changing its stored width.
void TextPage_SetSpaceAdvance(TextPage *page, s32 advance)
{
    if (advance >= 0) {
        page->spaceAdvance = (u8)advance;
        page->useSpaceAdvance = TRUE;
    } else {
        page->useSpaceAdvance = FALSE;
    }
}

void TextPage_SetWrapWidth(TextPage *page, u32 width)
{
    page->wrapWidth = width;
}

void TextPage_GetPen(TextPage *page, u32 *x, u32 *y)
{
    *x = page->x;
    *y = page->y;
}

char *TextPage_GetNext(const TextPage *page)
{
    return page->next;
}

BOOL TextPage_IsAtEnd(const TextPage *page)
{
    return !(page->next && *page->next);
}

BOOL TextPage_IsFull(const TextPage *page)
{
    return page->full;
}

void TextPage_FillTilemap(TextPage *page, u16 *map, s32 firstTile, s32 palette)
{
    u32 row, column;

    for (row = 0; row < page->height; row++) {
        for (column = 0; column < page->width; column++) {
            *map++ = firstTile++ | ((u32)palette << 12);
        }
        map += MAP_WIDTH - page->width;
    }
}

// The rectangle has its own dimensions. Keep tile numbers and flip bits.
void TextPage_SetTilemapPalette(TextPage *page, u16 *map, s32 width, s32 height, s32 palette)
{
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

void TextPage_SetMargins(TextPage *page, s32 right, s32 bottom)
{
    page->rightMargin = right;
    page->bottomMargin = bottom;
}
