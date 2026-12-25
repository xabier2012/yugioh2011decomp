// Packed FW glyph drawing in ITCM.
#pragma thumb on

#include "font_blit.h"

#include "font.h"

#pragma optimize_for_size off

typedef enum {
    FW_TILED_4BPP,
    FW_TILED_8BPP,
    FW_LINEAR_4BPP,
} FWLayout;

typedef enum {
    FW_GLYPH,
    FW_MASK,
    FW_WIDE_MASK,
} FWStyle;

// Test only the low nibble. A zero glyph pixel stays transparent even
// when the palette bank in the high nibble is nonzero.
static inline void Font_BlendFW8(u32 *dest, u32 pixels)
{
    u32 clear = pixels & 0x07070707;

    clear += 0x07070707;
    clear = ((pixels | clear) & 0x08080808) >> 3;
    clear += 0x7F7F7F7F;
    clear ^= 0x80808080;

    *dest = (*dest & clear) | (pixels & ~clear);
}

static inline void Font_BlitFWTile8(u32 *dest, u32 pixels, u32 bank)
{
    u32 first = ((pixels & 0xFF00) << 8) | (pixels & 0xFF);
    u32 second;

    first = ((first & 0x00F000F0) << 4) | (first & 0x000F000F) | bank;
    second = ((pixels & 0x00FF0000) >> 16) | ((pixels & 0xFF000000) >> 8);
    second = ((second & 0x00F000F0) << 4) | (second & 0x000F000F) | bank;
    Font_BlendFW8(dest, first);
    Font_BlendFW8(dest + 1, second);
}

// Map each four-bit value in 4..15 to one. Lower values disappear.
static inline u32 Font_FWMask(u32 pixels)
{
    u32 clear = pixels & 0x77777777;

    clear += 0x44444444;
    pixels |= clear;
    return (pixels & 0x88888888) >> 3;
}

static inline u32 Font_FWRowWord(const u8 *src, s32 count, FWStyle style)
{
    u32 word = Font_ReadRowWord(src, count);

    return style == FW_GLYPH ? word : Font_FWMask(word);
}

static inline void Font_BlitFWRow(const u8 *src, s32 x, s32 *y, s32 size, u32 width, u8 *tiles, s32 shift, u32 bank, BOOL thirdTile, FWStyle style, FWLayout layout)
{
    u32 first = Font_FWRowWord(src, 4, style);
    u32 second = Font_FWRowWord(src + 4, (size - 8) / 2, style) & FONT_LSR(0xFFFFFFFF, 32 - (size - 8) * 4);
    u32 *dest;

    // Widen each dot by two pixels, carrying the last two into the next word.
    if (style == FW_WIDE_MASK) {
        second |= (first >> 28) | (first >> 24) | (second << 4) | (second << 8);
        first |= (first << 4) | (first << 8);
    }

    if (layout == FW_TILED_8BPP) {
        dest = (u32 *)tiles + ((x >> 3) + width * (*y >> 3)) * 16 + (*y & 7) * 2;
        (*y)++;
        Font_BlitFWTile8(dest, first << shift, bank);
        Font_BlitFWTile8(dest + 16, FONT_LSR(first, 32 - shift) | (second << shift), bank);
        if (thirdTile) {
            Font_BlitFWTile8(dest + 32, FONT_LSR(second, 32 - shift), bank);
        }
    } else {
        if (layout == FW_LINEAR_4BPP) {
            dest = (u32 *)tiles + (x >> 3) + width * (*y);
        } else {
            dest = (u32 *)tiles + ((x >> 3) + width * (*y >> 3)) * 8 + (*y & 7);
        }
        (*y)++;
        Font_Blend4bpp(dest, first << shift);
        Font_Blend4bpp(dest + (layout == FW_LINEAR_4BPP ? 1 : 8), FONT_LSR(first, 32 - shift) | (second << shift));
        if (thirdTile) {
            Font_Blend4bpp(dest + (layout == FW_LINEAR_4BPP ? 2 : 16), FONT_LSR(second, 32 - shift));
        }
    }
}

static inline void Font_BlitFWRows(const u8 *glyph, s32 x, s32 y, s32 size, s32 color, u32 width, u8 *tiles, u32 stride, FWStyle style, FWLayout layout)
{
#ifdef __MWERKS__
    // Keep the address and the row stride unsigned in the ARM loop.
    u32 src = (u32)glyph;
#else
    const u8 *src = glyph;
#endif
    s32 offset = x & 7;
    s32 shift = offset * 4;
    s32 i;
    u32 bank = color * 0x10101010U;

    // Split the loops so that the third tile is never touched on short rows.
    if (style == FW_WIDE_MASK ? size + 2 + offset > 16 : size + offset > 16) {
        for (i = 0; i < size; i++) {
            Font_BlitFWRow((const u8 *)src, x, &y, size, width, tiles, shift, bank, TRUE, style, layout);
            src += stride;
        }
    } else {
        for (i = 0; i < size; i++) {
            Font_BlitFWRow((const u8 *)src, x, &y, size, width, tiles, shift, bank, FALSE, style, layout);
            src += stride;
        }
    }
}

void Font_BlitFW4bpp(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride)
{
    Font_BlitFWRows(glyph, x, y, size, 0, width, tiles, stride, FW_GLYPH, FW_TILED_4BPP);
}

void Font_BlitFWMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride)
{
    Font_BlitFWRows(glyph, x, y, size, 0, width, tiles, stride, FW_MASK, FW_TILED_4BPP);
}

void Font_BlitFWWideMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride)
{
    Font_BlitFWRows(glyph, x, y, size, 0, width, tiles, stride, FW_WIDE_MASK, FW_TILED_4BPP);
}

void Font_BlitFW8bpp(const u8 *glyph, s32 x, s32 y, s32 size, s32 color, u32 width, u8 *tiles, u32 stride)
{
    Font_BlitFWRows(glyph, x, y, size, color, width, tiles, stride, FW_GLYPH, FW_TILED_8BPP);
}

void Font_BlitFW8bppWideMask(const u8 *glyph, s32 x, s32 y, s32 size, s32 color, u32 width, u8 *tiles, u32 stride)
{
    Font_BlitFWRows(glyph, x, y, size, color, width, tiles, stride, FW_WIDE_MASK, FW_TILED_8BPP);
}

void Font_BlitFWLinear(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride)
{
    Font_BlitFWRows(glyph, x, y, size, 0, width, tiles, stride, FW_GLYPH, FW_LINEAR_4BPP);
}

void Font_BlitFWLinearMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride)
{
    Font_BlitFWRows(glyph, x, y, size, 0, width, tiles, stride, FW_MASK, FW_LINEAR_4BPP);
}
