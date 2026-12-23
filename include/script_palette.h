#ifndef SCRIPT_PALETTE_H
#define SCRIPT_PALETTE_H

#include "types.h"

// Interpolate from the original RGB555 color to the brightened or darkened one.
static inline u16 ScriptPalette_Blend(s32 color, s32 brightness, s32 amount, s32 weight, s32 frame, s32 half)
{
    s32 blue, green, red;
    s32 b, g, r;

    r = color & 31;
    g = (color >> 5) & 31;
    b = (color >> 10) & 31;

    if (brightness >= 0) {
        red = (31 * amount + r * weight) / 16;
        green = (31 * amount + g * weight) / 16;
        blue = (31 * amount + b * weight) / 16;
    } else {
        red = r * weight / 16;
        green = g * weight / 16;
        blue = b * weight / 16;
    }
    r = (red * frame + (half - frame) * r) / half;
    b = (blue * frame + (half - frame) * b) / half;
    g = (green * frame + (half - frame) * g) / half;
    return (r & 31) | ((u16)((b & 31) << 10) | ((g & 31) << 5));
}

#endif // SCRIPT_PALETTE_H
