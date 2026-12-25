// Packed glyph reads and transparent four-bit writes shared by main and ITCM.
#ifndef FONT_BLIT_H
#define FONT_BLIT_H

#include "types.h"

// ARM register shifts return zero for the out-of-range counts used below.
// CodeWarrior emits those instructions directly. Check the range on other targets.
#ifdef __MWERKS__
#define FONT_LSL(word, count) ((word) << (count))
#define FONT_LSR(word, count) ((word) >> (count))
#else
#define FONT_LSL(word, count) ((u32)(count) < 32 ? (word) << (count) : 0)
#define FONT_LSR(word, count) ((u32)(count) < 32 ? (word) >> (count) : 0)
#endif

// On ARM the caller provides padding for a second aligned word. On a
// host, limit reads to the bytes still belonging to this glyph row.
static inline u32 Font_ReadRowWord(const u8 *src, s32 count)
{
#ifdef __MWERKS__
    s32 bits = ((u32)src & 3) * 8;
    const u32 *words = (const u32 *)((u32)src & ~3);

    return (words[0] >> bits) | FONT_LSL(words[1], 32 - bits);
#else
    u32 value = 0;
    s32 i;

    for (i = 0; i < count; i++) {
        value |= (u32)src[i] << (8 * i);
    }
    return value;
#endif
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

#endif // FONT_BLIT_H
