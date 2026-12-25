// LCFont tile drawing and LC and FW glyph callbacks for the text renderer.
#pragma thumb on

#include <mi.h>

#include "font.h"
#include "font_wide.h"
#include "text_page.h"
#include "variables.h"

extern void Font_BlitFW4bpp(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);
extern void Font_BlitFWMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);
extern void Font_BlitFWWideMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);
extern void Font_BlitFW8bpp(const u8 *glyph, s32 x, s32 y, s32 size, s32 bank, u32 width, u8 *tiles, s32 stride);
extern void Font_BlitFW8bppWideMask(const u8 *glyph, s32 x, s32 y, s32 size, s32 bank, u32 width, u8 *tiles, s32 stride);
extern void Font_BlitFWLinear(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);
extern void Font_BlitFWLinearMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);

#pragma optimize_for_size off

// ARM register shifts return zero for the out-of-range counts used below.
// CodeWarrior emits those instructions directly. Check the range on other targets.
#ifdef __MWERKS__
#define FONT_LSL(word, count) ((word) << (count))
#define FONT_LSR(word, count) ((word) >> (count))
#else
#define FONT_LSL(word, count) ((u32)(count) < 32 ? (word) << (count) : 0)
#define FONT_LSR(word, count) ((u32)(count) < 32 ? (word) >> (count) : 0)
#endif

// A row can straddle aligned words. Keep only the one or two source bytes.
static inline u16 Font_ReadLCRow(const u8 *src, s32 stride)
{
#ifdef __MWERKS__
    s32 bits = ((u32)src & 3) * 8;
    const u32 *words = (const u32 *)((u32)src & ~3);
    u32 value = (words[0] >> bits) | FONT_LSL(words[1], 32 - bits);

    return value & (0xFFFF >> ((2 - stride) * 8));
#else
    return src[0] | (stride == 2 ? src[1] << 8 : 0);
#endif
}

static inline u32 Font_ExpandLC4bpp(u8 dots, s32 color)
{
    u8 left = (dots & 0xF0) >> 4;
    u8 right = dots & 15;

    return (gFontMask4bpp[left] | (gFontMask4bpp[right] << 16)) * color;
}

// Set the high bit of each nonzero nibble, then expand the zeros to a
// keep mask. Transparent pixels preserve the previous contents of the tile.
static inline void Font_Blend4bpp(u32 *dest, u32 pixels)
{
    u32 clear = pixels & 0x77777777;

    clear += 0x77777777;
    clear = ((pixels | clear) & 0x88888888) >> 3;
    clear += 0x77777777;
    clear ^= 0x88888888;

    *dest = (*dest & clear) | pixels;
}

static inline void Font_BlitRow4bpp(const u8 *src, s32 x, s32 *y, u32 width, u8 *tiles, s32 stride, BOOL wide, s32 shift, s32 color, BOOL thirdTile)
{
    u16 row = Font_ReadLCRow(src, stride);
    u32 first = Font_ExpandLC4bpp(row, color);
    u32 second = Font_ExpandLC4bpp(row >> 8, color);
    u32 *dest;

    // Widen each dot by two pixels to the right, clipping at the end of the source row.
    if (wide) {
        u32 carry = first >> 24;

        carry |= (second << 8) | (second << 4) | second | (first >> 28);
        first |= (first << 8) | (first << 4);
        second = carry;
    }
    dest = (u32 *)tiles + ((x >> 3) + width * (*y >> 3)) * 8 + (*y & 7);
    (*y)++;
    Font_Blend4bpp(dest, first << shift);
    Font_Blend4bpp(dest + 8, FONT_LSR(first, 32 - shift) | (second << shift));
    if (thirdTile) {
        Font_Blend4bpp(dest + 16, FONT_LSR(second, 32 - shift));
    }
}

static inline void Font_BlitRows4bpp(const u8 *src, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride, BOOL wide)
{
    s32 offset;
    s32 shift;
    s32 i;
    s32 color;

    color = gTextState[TEXT_SHADOW_PASS] ? gTextState[TEXT_SHADOW] : (!wide && gTextState[TEXT_HALF_COLORS] ? 1 : gTextState[TEXT_COLOR]);

    offset = x & 7;
    shift = offset * 4;
    // Only the wide mask touches the third tile at exactly 16 pixels.
    if (wide ? size + offset >= 16 : size + offset > 16) {
        for (i = 0; i < size; i++) {
            Font_BlitRow4bpp(src, x, &y, width, tiles, stride, wide, shift, color, TRUE);
            src += stride;
        }
    } else {
        for (i = 0; i < size; i++) {
            Font_BlitRow4bpp(src, x, &y, width, tiles, stride, wide, shift, color, FALSE);
            src += stride;
        }
    }
}

void Font_BlitLC4bpp(const u8 *src, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride)
{
    Font_BlitRows4bpp(src, x, y, size, width, tiles, stride, FALSE);
}

void Font_BlitLCWideMask(const u8 *src, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride)
{
    Font_BlitRows4bpp(src, x, y, size, width, tiles, stride, TRUE);
}

// The same transparency test works on four bytes at a time.
static inline void Font_Blend8bpp(u32 *dest, u32 pixels)
{
    u32 clear = pixels & 0x7F7F7F7F;

    clear += 0x7F7F7F7F;
    clear = ((clear | pixels) & 0x80808080) >> 7;
    clear += 0x7F7F7F7F;
    clear ^= 0x80808080;

    *dest = (*dest & clear) | pixels;
}

static inline void Font_BlitRow8bpp(const u8 *src, s32 x, s32 *y, u32 width, u8 *tiles, s32 stride, s32 shift, s32 color, BOOL lastWord)
{
    u16 row = Font_ReadLCRow(src, stride);
    u8 left = row;
    u8 right = row >> 8;
    // Each group of four dots expands to one word of palette indices.
    u32 first = gFontMask8bpp[(u8)((left & 0xF0) >> 4)] * color;
    u32 second = gFontMask8bpp[(u8)(left & 15)] * color;
    u32 third = gFontMask8bpp[(u8)((right & 0xF0) >> 4)] * color;
    u32 fourth = gFontMask8bpp[(u8)(right & 15)] * color;
    u32 *dest = (u32 *)tiles + ((x >> 3) + width * (*y >> 3)) * 16 + (*y & 7) * 2;

    (*y)++;
    Font_Blend8bpp(dest, FONT_LSL(first, shift));
    Font_Blend8bpp(dest + 1, FONT_LSR(first, 32 - shift) | FONT_LSL(second, shift));
    if (lastWord) {
        // At x offsets 5, 6 and 7 the original shifts discard the first 3, 2 and 1 dots.
        Font_Blend8bpp(dest + 16, FONT_LSR(first, 64 - shift) | (second << (shift - 32)) | FONT_LSL(third, shift));
        Font_Blend8bpp(dest + 17, FONT_LSR(second, 64 - shift) | (third << (shift - 32)) | FONT_LSL(fourth, shift));
        Font_Blend8bpp(dest + 32, FONT_LSR(third, 64 - shift) | (fourth << (shift - 32)));
        Font_Blend8bpp(dest + 33, FONT_LSR(fourth, 64 - shift));
    } else {
        Font_Blend8bpp(dest + 16, FONT_LSR(first, 64 - shift) | FONT_LSR(second, 32 - shift) | FONT_LSL(third, shift));
        Font_Blend8bpp(dest + 17, FONT_LSR(second, 64 - shift) | FONT_LSR(third, 32 - shift) | FONT_LSL(fourth, shift));
        Font_Blend8bpp(dest + 32, FONT_LSR(third, 64 - shift) | FONT_LSR(fourth, 32 - shift));
    }
}

void Font_BlitLC8bpp(const u8 *src, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride)
{
    s32 color;
    s32 offset;
    s32 shift;
    s32 i;

    if (gTextState[TEXT_SHADOW_PASS]) {
        color = gTextState[TEXT_SHADOW];
    } else {
        color = gTextState[TEXT_COLOR];
    }

    offset = x & 7;
    shift = offset * 8;
    if (offset <= 4) {
        for (i = 0; i < size; i++) {
            Font_BlitRow8bpp(src, x, &y, width, tiles, stride, shift, color, FALSE);
            src += stride;
        }
    } else {
        for (i = 0; i < size; i++) {
            Font_BlitRow8bpp(src, x, &y, width, tiles, stride, shift, color, TRUE);
            src += stride;
        }
    }
}

#undef FONT_LSL
#undef FONT_LSR

// Bits run from left to right across the high byte first.
static inline u16 Font_SwapRow(u16 row)
{
    return (u8)(row >> 8) | ((u8)row << 8);
}

// FW shifts in place. LC keeps the sheet intact and supplies a temporary buffer.
const u8 *Font_ShiftKoreanGlyph(s32 code, s32 height, const u8 *src, u8 *dest)
{
    s32 i;
    s32 shift = Font_GetKoreanShift(code, height);

    if (!shift) {
        return src;
    }
    for (i = 0; i < height; i++) {
        u16 row = Font_SwapRow(((const u16 *)src)[i]);
        row <<= shift;
        ((u16 *)dest)[i] = Font_SwapRow(row);
    }
    return dest;
}

typedef void (*LCBlit)(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);

// The 8-pixel sheets always have one byte per row. Larger wide glyphs have two.
static inline void Font_DrawLC(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size, LCBlit blit)
{
    s32 single = gTextState[TEXT_SINGLE_BYTE];
    const u8 *glyph;
    s32 bytes;
    s32 stride;
    u16 rows[16];

    if (code < 128) {
        single = TRUE;
    }
    switch (size) {
    case 8:
        stride = 1;
        glyph = gFontSheets[FONT_LC08][1 - single];
        bytes = 8;
        break;
    case 10:
        glyph = gFontSheets[gTextState[TEXT_LANGUAGE] == TEXT_KOREAN ? FONT_KOR10 : FONT_LC10][1 - single];
        bytes = 20 >> single;
        stride = 2 >> single;
        break;
    case 12:
        glyph = gFontSheets[gTextState[TEXT_LANGUAGE] == TEXT_KOREAN ? FONT_KOR12 : FONT_LC12][1 - single];
        bytes = 24 >> single;
        stride = 2 >> single;
        break;
    case 16:
        glyph = gFontSheets[FONT_LC16][1 - single];
        bytes = 32 >> single;
        stride = 2 >> single;
        break;
    default:
        return;
    }
    if (!glyph) {
        return;
    }
    if (single) {
        glyph += bytes * code;
    } else {
        glyph += Font_GetWideSlot(code) * bytes;
    }
    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN) {
        glyph = Font_ShiftKoreanGlyph(code, size, glyph, (u8 *)rows);
    }
    blit(glyph, x, y, size, page->width, tiles, stride);
}

void Font_DrawLC4bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    Font_DrawLC(page, code, tiles, x, y, size, Font_BlitLC4bpp);
}

void Font_DrawLCWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    Font_DrawLC(page, code, tiles, x, y, size, Font_BlitLCWideMask);
}

void Font_DrawLC8bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    Font_DrawLC(page, code, tiles, x, y, size, Font_BlitLC8bpp);
}

void Font_DrawFW4bppSingle(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph = Font_CopyFWGlyph(code, size);

    Font_BlitFW4bpp(glyph, x, y, size, page->width, tiles, size / 2);
}

// Turn eight MSB-first dots into eight four-bit pixels. A row can span two words.
static inline void Font_ExpandMask(u8 *dest, u8 dots)
{
    u32 value = (((dots >> 7) & 1) | (((dots >> 6) & 1) << 4)
                    | (((dots >> 5) & 1) << 8) | (((dots >> 4) & 1) << 12)
                    | (((dots >> 3) & 1) << 16) | (((dots >> 2) & 1) << 20)
                    | (((dots >> 1) & 1) << 24) | ((dots & 1) << 28))
        * 15u;
    u32 shift = ((u32)dest & 3) * 8;
    u32 *base = (u32 *)((u32)dest & ~3);

    base[0] |= value << shift;
#ifdef __MWERKS__
    // CodeWarrior emits a register LSR. On ARM a count of 32 produces zero for aligned rows.
    base[1] |= value >> (32 - shift);
#else
    base[1] |= ((u64)value << shift) >> 32;
#endif
}

// Preserve the two-byte source rows before expanding them back into the same cache slot.
void Font_ExpandKoreanGlyph(s32 height, u8 *glyph)
{
    u8 rows[32];
    s32 i;

    MI_CpuCopy8(glyph, rows, height * 2);
    MIi_CpuClear32(0, glyph, FW_GLYPH_SIZE);
    for (i = 0; i < height; i++) {
        Font_ExpandMask(glyph, rows[i * 2]);
        Font_ExpandMask(glyph + 4, rows[i * 2 + 1]);
        glyph += height / 2;
    }
}

void Font_DrawFW4bppMixed(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph;

    if (code < 128) {
        Font_DrawFW4bppSingle(page, code, tiles, x, y, size);
        return;
    }
    glyph = Font_CopyFWGlyph(code, size);

    Font_BlitFW4bpp(glyph, x, y, size, page->width, tiles, size / 2);
}

void Font_DrawFW4bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    if (gTextState[TEXT_SINGLE_BYTE]) {
        Font_DrawFW4bppSingle(page, code, tiles, x, y, size);
    } else {
        Font_DrawFW4bppMixed(page, code, tiles, x, y, size);
    }
}

// Measuring a page still runs the renderer, with no writes to the tile buffer.
void Font_SkipGlyph(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
}

void Font_DrawFWMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph = Font_GetFWGlyph(code, size);

    Font_BlitFWMask(glyph, x, y, size, page->width, tiles, size / 2);
}

void Font_DrawFWWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph = Font_GetFWGlyph(code, size);

    Font_BlitFWWideMask(glyph, x, y, size, page->width, tiles, size / 2);
}

void Font_DrawFW8bppLatin(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph = Font_GetFWLatinGlyph(code, size);

    Font_BlitFW8bpp(glyph, x, y, size, gTextState[TEXT_COLOR], page->width, tiles, size / 2);
}

void Font_DrawFW8bppMixed(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph;

    if (code < 128) {
        Font_DrawFW8bppLatin(page, code, tiles, x, y, size);
        return;
    }
    glyph = Font_GetFWGlyph(code, size);

    Font_BlitFW8bpp(glyph, x, y, size, gTextState[TEXT_COLOR], page->width, tiles, size / 2);
}

void Font_DrawFW8bpp(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    if (gTextState[TEXT_SINGLE_BYTE]) {
        Font_DrawFW8bppLatin(page, code, tiles, x, y, size);
    } else {
        Font_DrawFW8bppMixed(page, code, tiles, x, y, size);
    }
}

void Font_DrawFW8bppWideMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph = Font_GetFWGlyph(code, size);

    Font_BlitFW8bppWideMask(glyph, x, y, size, gTextState[TEXT_COLOR], page->width, tiles, size / 2);
}

void Font_DrawFWLinear(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph = Font_GetFWGlyph(code, size);

    Font_BlitFWLinear(glyph, x, y, size, page->width, tiles, size / 2);
}

void Font_DrawFWLinearMask(TextPage *page, s32 code, u8 *tiles, s32 x, s32 y, s32 size)
{
    const u8 *glyph = Font_GetFWGlyph(code, size);

    Font_BlitFWLinearMask(glyph, x, y, size, page->width, tiles, size / 2);
}

// A zero result lets the renderer pick a proportional width for the next byte.
s32 TextPage_GetGlyphAdvance(const TextPage *page, s32 size)
{
    if (page->glyphAdvance) {
        return page->glyphAdvance;
    }
    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN && size == 14) {
        return 15;
    }
    if (gTextState[TEXT_SINGLE_BYTE]) {
        return page->fixedLatinAdvance ? size / 2 : 0;
    }
    return size;
}

// Check the next pair of bytes before wrapping. Korean also checks single-byte punctuation.
BOOL Text_IsProhibitedLineStart(const char *text)
{
    switch (((u8)text[0] << 8) | (u8)text[1]) {
    case 0x8141:
    case 0x8142:
    case 0x8145:
    case 0x8148:
    case 0x8149:
    case 0x815B:
    case 0x815D:
    case 0x815E:
    case 0x8160:
    case 0x8163:
    case 0x816A:
    case 0x8176:
    case 0x8178:
    case 0x817A:
    case 0x829F:
    case 0x82A1:
    case 0x82A3:
    case 0x82A5:
    case 0x82A7:
    case 0x82C1:
    case 0x82E1:
    case 0x82E3:
    case 0x82E5:
    case 0x8340:
    case 0x8342:
    case 0x8344:
    case 0x8346:
    case 0x8348:
    case 0x8362:
    case 0x8383:
    case 0x8385:
    case 0x8387:
    case 0x8395:
    case 0x8396:
        return TRUE;
    }
    if (gTextState[TEXT_LANGUAGE] == TEXT_KOREAN && !(text[0] & 0x80)) {
        switch (text[0]) {
        case '!':
        case ')':
        case ',':
        case '-':
        case '.':
        case '/':
        case '?':
        case '~':
            return TRUE;
        }
    }
    return FALSE;
}
