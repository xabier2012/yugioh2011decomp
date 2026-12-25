#ifndef FONT_H
#define FONT_H

#include "types.h"

#define TEXT_JAPANESE 0
#define TEXT_KOREAN   6
#define FW_GLYPH_SIZE 128

// Word indices in gTextState.
#define TEXT_HALF_COLORS 0
#define TEXT_SHADOW_PASS 1
#define TEXT_SINGLE_BYTE 2
#define TEXT_WIDE_LATIN  3
#define TEXT_COLOR       6
#define TEXT_MAX_X       7
#define TEXT_LANGUAGE    9
#define TEXT_SHADOW      10

// Bits in the mask select rows in both tables.
enum {
    FONT_FW08,
    FONT_FW10,
    FONT_FW12,
    FONT_FW14,
    FONT_FW16,
    FONT_LC08,
    FONT_LC10,
    FONT_LC12,
    FONT_LC16,
    FONT_KOR10,
    FONT_KOR12,
    FONT_KOR14,
    FONT_COUNT
};

enum {
    FONT_LATIN,
    FONT_WIDE,
    FONT_SIDES
};

extern const u16 gFontMask4bpp[16];
extern const u32 gFontMask8bpp[16];
extern const char *const gFontNames[FONT_COUNT][FONT_SIDES];
extern void *gFontSheets[FONT_COUNT][FONT_SIDES];

s32 Font_GetFWLatinAdvance(s32 code, s32 height);
const u8 *Font_GetFWLatinGlyph(s32 code, s32 height);
void Font_ClearWideCodes(void);
void Font_ExpandKoreanGlyph(s32 height, u8 *glyph);
const u8 *Font_GetFWGlyph(s32 code, s32 height);
u8 *Font_AdjustFWColors(u8 *glyph, s32 length);
u8 *Font_CopyFWGlyph(s32 code, s32 height);
void Font_BlitFW4bpp(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride);
void Font_BlitFWMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride);
void Font_BlitFWWideMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride);
void Font_BlitFW8bpp(const u8 *glyph, s32 x, s32 y, s32 size, s32 color, u32 width, u8 *tiles, u32 stride);
void Font_BlitFW8bppWideMask(const u8 *glyph, s32 x, s32 y, s32 size, s32 color, u32 width, u8 *tiles, u32 stride);
void Font_BlitFWLinear(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride);
void Font_BlitFWLinearMask(const u8 *glyph, s32 x, s32 y, s32 size, u32 width, u8 *tiles, u32 stride);
void Font_BlitLC4bpp(const u8 *src, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);
void Font_BlitLCWideMask(const u8 *src, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);
void Font_BlitLC8bpp(const u8 *src, s32 x, s32 y, s32 size, u32 width, u8 *tiles, s32 stride);
const u8 *Font_ShiftKoreanGlyph(s32 code, s32 height, const u8 *src, u8 *dest);
s32 Font_GetKoreanShift(s32 code, s32 height);
s32 Font_GetKoreanAdvance(s32 code, s32 height);
s32 Font_RemapMask(s32 mask);
void Font_LoadPairs(s32 mask);
u32 Font_GetPairBits(s32 slot);
void Font_LoadInto(s32 mask, u8 *dest, s32 remaining);
void Font_LoadLC08Prefix(void);
void Font_LoadMask(s32 mask);
void Font_Reset(void);

#endif // FONT_H
