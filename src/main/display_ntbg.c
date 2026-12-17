// PALT transfers and screen map copies for NTBG graphics.
#pragma thumb on

#include "display_target.h"
#include "heap.h"

#include <gx.h>
#include <mi.h>
#include <os.h>

#define EXT_PALETTE_SLOT_SIZE 0x2000
#define SCREEN_ADDRESS_MASK 0xFFF00000
#define SCREEN_BLOCK_SIZE 0x800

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

void Display_CopyBackgroundMap(ScriptLoadTarget *target, const NtbgBackground *background) {
    const u16 *map = (const u16 *)(background + 1);
    u16 *buffer;
    s32 paletteShift;
    s32 tileBase;

    if (!background->mapSize) {
        return;
    }
    buffer = Heap_Alloc(4 * SCREEN_BLOCK_SIZE, 4, 0);
    paletteShift = target->color256 ? 9 : 5;
    DC_FlushRange(map, background->mapSize);
    tileBase = (u32)target->charOffset / ((target->color256 + 1) * 32);

    if (target->byteMap) {
        // Two tile indices share a halfword, including the padding entry for an odd cell count.
        s32 i;

        for (i = 0; i < (target->sourceWidth * target->sourceHeight + 1) / 2; i++) {
            buffer[i] = (u8)(tileBase + map[i * 2]) | (u8)(tileBase + map[i * 2 + 1]) << 8;
        }
        map = buffer;
    } else if (background->stride == 4) {
        s32 i;

        for (i = 0; i < target->sourceWidth * target->sourceHeight; i++) {
            u32 entry = ((const u32 *)map)[i];
            u32 index = (tileBase + entry) & 0x3FF;
            u32 flags = (u16)(entry >> 16);
            u32 palette = (u32)(target->paletteOffset >> paletteShift) << 12;

            buffer[i] = (index | flags) + palette;
        }
        map = buffer;
    } else if (tileBase || target->paletteOffset) {
        s32 i;

        for (i = 0; i < target->sourceWidth * target->sourceHeight; i++) {
            buffer[i] = tileBase + map[i] + ((u32)(target->paletteOffset >> paletteShift) << 12);
        }
        map = buffer;
    }

    if (!target->cropped) {
        target->right = (u8)target->sourceWidth;
        target->bottom = (u8)target->sourceHeight;
    }
    // The full-width path always copies halfwords in one transfer.
    if (target->sourceWidth == 32 && !target->cropped) {
        Display_CopyScreen(map, target->layer, target->screenDest, target->sourceWidth * 2 * target->sourceHeight);
    } else {
        s32 size = 2;
        s32 pitch = 32;
        s32 i;

        if (target->byteMap) {
            size = 1;
            pitch = target->mapWidth;
        }
        for (i = 0; i < target->bottom - target->top; i++) {
            Display_CopyScreen((const u8 *)map + (target->left + background->width * (i + target->top)) * size,
                               target->layer, target->screenDest + (target->mapX + (i + target->mapY) * pitch) * size,
                               (target->right - target->left) * size);
        }
    }
    Heap_Free(buffer);
}

s32 Display_GetScreenBlockOffset(const ScriptLoadTarget *target, s32 x, s32 y) {
    s32 offset = 0;

    if (target->mapWidth > 32 && target->mapHeight > 32) {
        if (x >= 32 && y >= 32) {
            offset = 3 * SCREEN_BLOCK_SIZE;
        } else if (x >= 32) {
            offset = SCREEN_BLOCK_SIZE;
        } else if (y >= 32) {
            offset = 2 * SCREEN_BLOCK_SIZE;
        }
    } else if (target->mapWidth > 32) {
        if (x >= 32) {
            offset = SCREEN_BLOCK_SIZE;
        }
    } else if (target->mapHeight > 32) {
        if (y >= 32) {
            offset = SCREEN_BLOCK_SIZE;
        }
    }
    return offset;
}
