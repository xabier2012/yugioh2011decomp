// Text layout and drawing passes. The shared renderer and glyph callbacks still link separately.
#pragma thumb on

#include "font.h"
#include "text_page.h"
#include "variables.h"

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
