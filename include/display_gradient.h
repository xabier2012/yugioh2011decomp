#ifndef DISPLAY_GRADIENT_H
#define DISPLAY_GRADIENT_H

#include "types.h"

typedef struct {
    u32 signature;
    u16 byteOrder;
    u16 version;
    u32 fileSize;
    u16 headerSize;
    u16 blockCount;
} NtbgHeader;

// Both functions replace colors 224 through 255. NTBG must begin with a 256-color PALT.
void Display_BuildPaletteGradient(u16 *palette, u16 color);
void Display_BuildNtbgGradient(NtbgHeader *file, u16 color);

#endif // DISPLAY_GRADIENT_H
