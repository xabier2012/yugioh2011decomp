#pragma thumb on
// Colors chosen at profile setup and the eight shades used by the LP bar.
#include "duelist.h"
#include "duelist_tables.h"

enum {
    BASE_SHADES = 6,
    HIGHLIGHTS = 2,
    CHANNEL_MAX = 31,
    DEFAULT_COLOR = 0x4210
};
#define HIGHLIGHT(base, delta, i) ((base) + (delta) * ((i) + 1) / HIGHLIGHTS)
#define CLAMP_CHANNEL(value) ((value) > CHANNEL_MAX ? CHANNEL_MAX : (value))

void Duelist_BuildLpBarGradient(u16 *palette, u16 color) {
    u8 red = color & CHANNEL_MAX;
    u8 dr = (CHANNEL_MAX - red) >> 1;
    u8 green = (color >> 5) & CHANNEL_MAX;
    u8 dg = (CHANNEL_MAX - green) >> 1;
    u8 blue = (color >> 10) & CHANNEL_MAX;
    u8 db = (CHANNEL_MAX - blue) >> 1;
    s32 i;

    // Advance after the store so the destination stays live across the three divisions.
    for (i = 0; i < BASE_SHADES; i++, palette++) {
        *palette = red * i / (BASE_SHADES - 1)
                   | (green * i / (BASE_SHADES - 1) << 5)
                   | (blue * i / (BASE_SHADES - 1) << 10);
    }

    // Halve the remaining distance to white before interpolating the highlights.
    for (i = 0; i < HIGHLIGHTS; i++, palette++) {
        u8 r = CLAMP_CHANNEL(HIGHLIGHT(red, dr, i));
        u8 g = CLAMP_CHANNEL(HIGHLIGHT(green, dg, i));
        u8 b = CLAMP_CHANNEL(HIGHLIGHT(blue, db, i));
        *palette = r | (g << 5) | (b << 10);
    }
}

u16 Duelist_GetFacePartColor(u16 gender, u16 index) {
    if (index != 0) {
        return gFacePartColors[index - 1 + DUELIST_PART_COUNT * gender];
    }
    return DEFAULT_COLOR;
}

u16 Duelist_GetThirdPartColor(u16 gender, u16 index) {
    if (index != 0) {
        return gThirdPartColors[index - 1 + DUELIST_PART_COUNT * gender];
    }
    return DEFAULT_COLOR;
}
