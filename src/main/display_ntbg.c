// PALT transfers and screen map copies for NTBG graphics.
#pragma thumb on

#include "display_target.h"

#include <gx.h>
#include <mi.h>
#include <os.h>

#define EXT_PALETTE_SLOT_SIZE 0x2000
#define SCREEN_ADDRESS_MASK 0xFFF00000

u32 gLastPaletteSize;

s32 Display_LoadPalette(ScriptLoadTarget *target, const NtbgPalette *palette) {
    const u16 *colors = (const u16 *)(palette + 1);
    u32 size = target->paletteSize;
    s32 slotOffset;

    if (size == 0) {
        size = palette->colorCount * sizeof(u16);
    }

    slotOffset = target->paletteSlot * EXT_PALETTE_SLOT_SIZE;
    if (target->paletteOffset < 0 || target->paletteSlot < 0) {
        return 0;
    }
    if (size == 0) {
        return 0;
    }

    gLastPaletteSize = size;
    DC_FlushRange(colors, size);
    switch (target->layer) {
    case DISPLAY_MAIN_OBJ:
        if (target->extendedPalette) {
            GX_BeginLoadOBJExtPltt();
            GX_LoadOBJExtPltt(colors, target->paletteOffset + slotOffset, size);
            GX_EndLoadOBJExtPltt();
        } else {
            GX_LoadOBJPltt(colors, target->paletteOffset, size);
        }
        break;
    case DISPLAY_SUB_OBJ:
        if (target->extendedPalette) {
            GXS_BeginLoadOBJExtPltt();
            GXS_LoadOBJExtPltt(colors, target->paletteOffset + slotOffset, size);
            GXS_EndLoadOBJExtPltt();
        } else {
            GXS_LoadOBJPltt(colors, target->paletteOffset, size);
        }
        break;
    case DISPLAY_MAIN_BG0:
    case DISPLAY_MAIN_BG1:
    case DISPLAY_MAIN_BG2:
    case DISPLAY_MAIN_BG3:
        if (target->extendedPalette) {
            GX_BeginLoadBGExtPltt();
            GX_LoadBGExtPltt(colors, target->paletteOffset + slotOffset, size);
            GX_EndLoadBGExtPltt();
        } else {
            GX_LoadBGPltt(colors, target->paletteOffset, size);
        }
        break;
    case DISPLAY_SUB_BG0:
    case DISPLAY_SUB_BG1:
    case DISPLAY_SUB_BG2:
    case DISPLAY_SUB_BG3:
        if (target->extendedPalette) {
            GXS_BeginLoadBGExtPltt();
            GXS_LoadBGExtPltt(colors, target->paletteOffset + slotOffset, size);
            GXS_EndLoadBGExtPltt();
        } else {
            GXS_LoadBGPltt(colors, target->paletteOffset, size);
        }
        break;
    }
    return 0;
}

void Display_CopyScreen(const void *src, u32 layer, u32 dest, u32 size) {
    // The map destination can be a RAM address or a byte offset within a screen.
    if (dest & SCREEN_ADDRESS_MASK) {
        MIi_CpuCopy16(src, (void *)dest, size);
        return;
    }
    DC_FlushRange(src, size);
    switch (layer) {
    case DISPLAY_MAIN_BG0:
        GX_LoadBG0Scr(src, dest, size);
        break;
    case DISPLAY_MAIN_BG1:
        GX_LoadBG1Scr(src, dest, size);
        break;
    case DISPLAY_MAIN_BG2:
        GX_LoadBG2Scr(src, dest, size);
        break;
    case DISPLAY_MAIN_BG3:
        GX_LoadBG3Scr(src, dest, size);
        break;
    case DISPLAY_SUB_BG0:
        GXS_LoadBG0Scr(src, dest, size);
        break;
    case DISPLAY_SUB_BG1:
        GXS_LoadBG1Scr(src, dest, size);
        break;
    case DISPLAY_SUB_BG2:
        GXS_LoadBG2Scr(src, dest, size);
        break;
    case DISPLAY_SUB_BG3:
        GXS_LoadBG3Scr(src, dest, size);
        break;
    }
}
