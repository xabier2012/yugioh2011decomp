// Text layout and drawing passes. The shared renderer and glyph callbacks still link separately.
#pragma thumb on

#include "font.h"
#include "text_page.h"
#include "variables.h"

#define MEASURE_WIDTH_TILES  128
#define MEASURE_HEIGHT_TILES 2

typedef void (*DrawGlyph)(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);

extern void TextPage_Render(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size, DrawGlyph draw);
extern void Font_DrawLC4bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
extern void Font_DrawLCWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);
extern void Font_DrawLC8bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size);

#pragma optimize_for_size off

void TextPage_Draw(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW4bpp);
}

void TextPage_Measure(TextPage *page, const char *text, s32 x, s32 y, s32 size)
{
    TextPage_Render(page, text, NULL, x, y, size, Font_SkipGlyph);
}

void TextPage_DrawShadowed(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_SetMargins(page, 0, 0);
    TextPage_Render(page, text, tiles, x + 1, y + 1, size, Font_DrawFWMask);
    TextPage_SetMargins(page, 1, 1);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW4bpp);
}

void TextPage_DrawFWOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    TextPage_SetMargins(page, 2, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawFWWideMask);

    TextPage_SetMargins(page, 2, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawFWWideMask);

    TextPage_SetMargins(page, 2, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawFWWideMask);

    TextPage_SetMargins(page, 1, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW4bpp);
}

void TextPage_DrawOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_DrawFWOutlined(page, text, tiles, x, y, size);
}

void TextPage_DrawFW8bpp(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    gTextState[TEXT_COLOR] = page->color;
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW8bpp);
}

void TextPage_DrawFW8bppOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    TextPage_SetMargins(page, 2, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawFW8bppWideMask);

    TextPage_SetMargins(page, 2, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawFW8bppWideMask);

    TextPage_SetMargins(page, 2, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawFW8bppWideMask);

    TextPage_SetMargins(page, 1, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFW8bpp);
}

void TextPage_DrawLinear(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFWLinear);
}

// Visit all eight neighbors, starting at the bottom right, before painting the face.
void TextPage_DrawLinearOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    TextPage_SetMargins(page, 0, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x + 1, y + 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 2, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 1, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y - 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 0, 2);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x + 1, y - 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 2, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 0, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x + 1, y, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 2, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 1, 0);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y + 1, size, Font_DrawFWLinearMask);

    TextPage_SetMargins(page, 1, 1);
    TextPage_SetPageColors(page, color, shadow);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawFWLinear);
}

void TextPage_DrawSinglePass(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = page->color;
    page->fixedLatinAdvance = TRUE;
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC4bpp);
}

void TextPage_DrawLCShadowed(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    page->fixedLatinAdvance = TRUE;
    gTextState[TEXT_SHADOW_PASS] = 1;
    gTextState[TEXT_SHADOW] = shadow;
    TextPage_SetMargins(page, 0, 0);
    TextPage_Render(page, text, tiles, x + 1, y + 1, size, Font_DrawLC4bpp);

    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = color;
    TextPage_SetMargins(page, 1, 1);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC4bpp);
}

// The last widened pass and the face each use their own clipping margins.
void TextPage_DrawLCOutlined(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    s32 color = page->color;
    s32 shadow = page->shadow;

    page->fixedLatinAdvance = TRUE;
    gTextState[TEXT_SHADOW_PASS] = 1;
    gTextState[TEXT_SHADOW] = shadow;
    TextPage_SetMargins(page, 1, 2);
    TextPage_Render(page, text, tiles, x - 1, y - 1, size, Font_DrawLCWideMask);
    TextPage_SetMargins(page, 1, 1);
    TextPage_Render(page, text, tiles, x - 1, y, size, Font_DrawLCWideMask);
    TextPage_SetMargins(page, 2, 1);
    TextPage_Render(page, text, tiles, x - 1, y + 1, size, Font_DrawLCWideMask);

    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = color;
    TextPage_SetMargins(page, 2, 2);
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC4bpp);
}

void TextPage_DrawLC8bpp(TextPage *page, const char *text, u8 *tiles, s32 x, s32 y, s32 size)
{
    gTextState[TEXT_SHADOW_PASS] = 0;
    gTextState[TEXT_COLOR] = page->color;
    page->fixedLatinAdvance = TRUE;
    TextPage_Render(page, text, tiles, x, y, size, Font_DrawLC8bpp);
}

// The width helpers return the final pen x, even when the input spans multiple lines.
s32 Text_MeasureWidth(const char *text, s32 size)
{
    return Text_MeasureWidthWithAdvance(text, 0, size);
}

s32 Text_MeasureWidthWithAdvance(const char *text, s32 advance, s32 size)
{
    TextPage page;

    if (!text) {
        return 0;
    }
    TextPage_Init(&page, MEASURE_WIDTH_TILES, MEASURE_HEIGHT_TILES);
    TextPage_SetAdvances(&page, advance, size);
    TextPage_Render(&page, text, NULL, 0, 0, size, Font_SkipGlyph);
    return page.x;
}

// Track the furthest x across lines in the high half and the final y in the low half.
u32 Text_MeasureBounds(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size)
{
    TextPage page;

    TextPage_Init(&page, width, height);
    TextPage_SetAdvances(&page, advance, line);
    TextPage_Render(&page, text, NULL, x, y, size, Font_SkipGlyph);
    return page.y | ((u32)gTextState[TEXT_MAX_X] << 16);
}

// Add the last x above the maximum x. Widths over 255 carry into the top byte.
u32 Text_MeasurePackedPen(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size)
{
    TextPage page;

    TextPage_Init(&page, width, height);
    TextPage_SetAdvances(&page, advance, line);
    TextPage_Render(&page, text, NULL, x, y, size, Font_SkipGlyph);
    return ((gTextState[TEXT_MAX_X] + (page.x << 8)) << 16) | page.y;
}

s32 Text_MeasureLineIndex(const char *text, s32 width, s32 height, s32 advance, s32 line, s32 x, s32 y, s32 size)
{
    return (u16)Text_MeasureBounds(text, width, height, advance, line, x, y, size) / line;
}

s32 Text_MeasureFixedWidth(const char *text, s32 size, s32 advance)
{
    TextPage page;

    TextPage_Init(&page, MEASURE_WIDTH_TILES, MEASURE_HEIGHT_TILES);
    TextPage_SetAdvances(&page, advance, 0);
    TextPage_Render(&page, text, NULL, 0, 0, size, Font_SkipGlyph);
    return page.x;
}

s32 Text_MeasureWidthWithSpace(const char *text, s32 size, s32 space)
{
    TextPage page;

    TextPage_Init(&page, MEASURE_WIDTH_TILES, MEASURE_HEIGHT_TILES);
    TextPage_SetSpaceAdvance(&page, space);
    TextPage_Render(&page, text, NULL, 0, 0, size, Font_SkipGlyph);
    return page.x;
}

BOOL TextPage_Resume(TextPage *page)
{
    BOOL done = FALSE;

    if (!page->next) {
        return TRUE;
    }
    if (page->resumeCountdown-- == 0) {
        page->resumeCountdown = page->resumeDelay;
        if (page->resumeDraw) {
            page->resumeDraw(page, page->next, page->resumeTiles, page->resumeX, page->y, page->resumeSize);
            page->resumeOffset = page->x - page->resumeX;
            if (!*page->next) {
                page->next = NULL;
                // Only the next call reports completion. mwcc keeps this explicit result across the callback.
                done = FALSE;
            }
        }
    }
    return done;
}

BOOL Text_CannotStartLine(const char *text)
{
    return Text_IsProhibitedLineStart(text);
}
