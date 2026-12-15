#pragma thumb on

#include "display_gradient.h"
#include "gx.h"

enum {
    PALT_HEADER_SIZE = 12,
    GRADIENT_START = 224,
    BASE_SHADES = 27,
    HIGHLIGHTS = 5,
    CHANNEL_MAX = 31
};

#define HIGHLIGHT(base, delta, i) ((base) + (delta) * ((i) + 1) / (HIGHLIGHTS - 1))
#define CLAMP_CHANNEL(value) ((value) > CHANNEL_MAX ? CHANNEL_MAX : (value))

// Both paths shade from black to the input color, then add 1/4 through 5/4
// of half the remaining distance to white. Only the NTBG path remaps bank I.
#define BUILD_GRADIENT(gradient, color, subObj) {                         \
    u8 red = (color) & CHANNEL_MAX;                                       \
    u8 dr = (CHANNEL_MAX - red) >> 1;                                     \
    u8 green = ((color) >> 5) & CHANNEL_MAX;                              \
    u8 dg = (CHANNEL_MAX - green) >> 1;                                   \
    u8 blue = ((color) >> 10) & CHANNEL_MAX;                              \
    u8 db = (CHANNEL_MAX - blue) >> 1;                                    \
    s32 i;                                                                \
                                                                          \
    if (subObj) {                                                         \
        GX_ResetBankForSubOBJExtPltt();                                   \
    }                                                                     \
                                                                          \
    for (i = 0; i < BASE_SHADES; i++) {                                   \
        (gradient)[i] = red * i / (BASE_SHADES - 1)                       \
                      | (green * i / (BASE_SHADES - 1) << 5)              \
                      | (blue * i / (BASE_SHADES - 1) << 10);             \
    }                                                                     \
                                                                          \
    for (i = 0; i < HIGHLIGHTS; i++) {                                    \
        u8 r = CLAMP_CHANNEL(HIGHLIGHT(red, dr, i));                      \
        u8 g = CLAMP_CHANNEL(HIGHLIGHT(green, dg, i));                    \
        u8 b = CLAMP_CHANNEL(HIGHLIGHT(blue, db, i));                     \
        u32 index = i + BASE_SHADES;                                      \
        (gradient)[index] = r | (g << 5) | (b << 10);                     \
    }                                                                     \
}

void Display_BuildPaletteGradient(u16 *palette, u16 color) {
    u16 *gradient = palette + GRADIENT_START;
    BUILD_GRADIENT(gradient, color, FALSE);
}

void Display_BuildNtbgGradient(NtbgHeader *file, u16 color) {
    u8 *block = (u8 *)file + file->headerSize;
    u16 *gradient = (u16 *)(block + PALT_HEADER_SIZE + GRADIENT_START * sizeof(u16));
    BUILD_GRADIENT(gradient, color, TRUE);
    GX_SetBankForSubOBJExtPltt(VRAM_BANK_I);
}
