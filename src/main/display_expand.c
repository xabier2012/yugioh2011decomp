// Expand packed NTBG background tiles to 256-color character memory.
#pragma thumb on

#include "display_target.h"

#include <os.h>

// Duplicate the palette number into the high nibble of each pixel.
static u16 sPaletteBits[16] = {
    0x0000, 0x1010, 0x2020, 0x3030, 0x4040, 0x5050, 0x6060, 0x7070,
    0x8080, 0x9090, 0xA0A0, 0xB0B0, 0xC0C0, 0xD0D0, 0xE0E0, 0xF0F0,
};

// Color zero stays transparent in every palette.
#define COLOR_ROW(base) \
    0, (base) + 1, (base) + 2, (base) + 3, (base) + 4, (base) + 5, (base) + 6, (base) + 7, \
    (base) + 8, (base) + 9, (base) + 10, (base) + 11, (base) + 12, (base) + 13, (base) + 14, (base) + 15

static u8 sOpaqueIndex[256] = {
    COLOR_ROW(0x00), COLOR_ROW(0x10), COLOR_ROW(0x20), COLOR_ROW(0x30),
    COLOR_ROW(0x40), COLOR_ROW(0x50), COLOR_ROW(0x60), COLOR_ROW(0x70),
    COLOR_ROW(0x80), COLOR_ROW(0x90), COLOR_ROW(0xA0), COLOR_ROW(0xB0),
    COLOR_ROW(0xC0), COLOR_ROW(0xD0), COLOR_ROW(0xE0), COLOR_ROW(0xF0),
};

// Separate the two nibbles of a packed byte into adjacent bytes.
#define PAIR_ROW(base) \
    (base), (base) + 1, (base) + 2, (base) + 3, (base) + 4, (base) + 5, (base) + 6, (base) + 7, \
    (base) + 8, (base) + 9, (base) + 10, (base) + 11, (base) + 12, (base) + 13, (base) + 14, (base) + 15

static u16 sExpandedPairs[256] = {
    PAIR_ROW(0x000), PAIR_ROW(0x100), PAIR_ROW(0x200), PAIR_ROW(0x300),
    PAIR_ROW(0x400), PAIR_ROW(0x500), PAIR_ROW(0x600), PAIR_ROW(0x700),
    PAIR_ROW(0x800), PAIR_ROW(0x900), PAIR_ROW(0xA00), PAIR_ROW(0xB00),
    PAIR_ROW(0xC00), PAIR_ROW(0xD00), PAIR_ROW(0xE00), PAIR_ROW(0xF00),
};

#define APPLY_TRANSPARENCY(value) ((u16)((sOpaqueIndex[(value) >> 8] << 8) | sOpaqueIndex[(value) & 0xFF]))

// Both Thumb paths unroll all sixteen stores of a single 8x8 tile.
#define EXPAND_WORD(i) \
    { \
        packed = src[i]; \
        pair = palette | sExpandedPairs[packed & 0xFF]; \
        lo = APPLY_TRANSPARENCY(pair); \
        pair = palette | sExpandedPairs[packed >> 8]; \
        hi = APPLY_TRANSPARENCY(pair); \
        dst[i] = ((u32)hi << 16) | lo; \
    }

#define EXPAND_TILE(tiles, output, tile, slot) \
    { \
        u16 *src = (tiles) + (tile) * 16; \
        u32 *dst = (output) + (tile) * 16; \
        u16 palette = sPaletteBits[slot]; \
        u16 packed, pair, lo, hi; \
        EXPAND_WORD(0); \
        EXPAND_WORD(1); \
        EXPAND_WORD(2); \
        EXPAND_WORD(3); \
        EXPAND_WORD(4); \
        EXPAND_WORD(5); \
        EXPAND_WORD(6); \
        EXPAND_WORD(7); \
        EXPAND_WORD(8); \
        EXPAND_WORD(9); \
        EXPAND_WORD(10); \
        EXPAND_WORD(11); \
        EXPAND_WORD(12); \
        EXPAND_WORD(13); \
        EXPAND_WORD(14); \
        EXPAND_WORD(15); \
    }

static void Display_ExpandTilesAndMap(u16 *tiles, u16 *map, u32 *output, u16 *screen,
                                      s32 width, s32 height, u16 bank, s32 skipZero) {
    s32 x, y;

    for (y = 0; y < height; y++) {
        u16 *row = screen + y * 32;
        for (x = 0; x < width; x++) {
            s32 entry = *map;
            s32 slot = (entry >> 12) & 15;
            s32 tile = entry & 0x3FF;

            if (!tile && skipZero) {
                row++;
            } else {
                EXPAND_TILE(tiles, output, tile, slot);
                // Keep the destination tile index and both flip bits.
                *row &= 0xFFF;
                *row |= bank;
                row++;
            }
            map++;
        }
    }
}

static void Display_ExpandTiles(u16 *tiles, u16 *map, u32 *output, s32 width, s32 height, s32 skipZero) {
    s32 x, y;

    for (y = 0; y < height; y++) {
        for (x = 0; x < width; x++) {
            s32 entry = *map;
            s32 slot = (entry >> 12) & 15;
            s32 tile = entry & 0x3FF;

            if (tile != 0 || !skipZero) {
                EXPAND_TILE(tiles, output, tile, slot);
            }
            map++;
        }
    }
}

s32 Display_LoadExpandedGraphics(ScriptLoadTarget *target) {
    NtbgHeader *header = target->handle;
    s32 count = header->blockCount;
    NtbgBlock *block = (NtbgBlock *)((u8 *)header + header->headerSize);
    s32 i;

    for (i = 0; i < count; i++) {
        switch (block->tag) {
        case NTBG_TAG_PALT:
            if (target->paletteOffset != -1) {
                Display_LoadPalette(target, (NtbgPalette *)block);
            }
            break;
        case NTBG_TAG_BGDT: {
            NtbgBackground *background = (NtbgBackground *)block;

            if ((s32)(background->tileSize / (background->tileColumns * background->tileRows)) <= 32) {
                u32 charBase;
                s32 offset;
                u16 *screen;
                u16 *tiles;
                u16 *map;

                target->skipTiles = 1;
                background->mode = 1;
                Display_LoadBackground(target, background);
                charBase = (u32)Display_GetCharBase(target->layer);
                offset = target->charOffset;
                screen = Display_GetScreenBase(target->layer) + target->mapY * 32 + target->mapX;
                tiles = (u16 *)Ntbg_GetBackgroundTiles(header);
                map = (u16 *)((NtbgBackground *)Ntbg_FindBlock(header, NTBG_BGDT) + 1);
                if (screen != NULL) {
                    Display_ExpandTilesAndMap(tiles, map, (u32 *)(offset + charBase), screen,
                                              background->width, background->height,
                                              (u16)((u32)(target->paletteOffset / 512) << 12), target->skipZeroTile);
                } else {
                    Display_ExpandTiles(tiles, map, (u32 *)(offset + charBase), background->width,
                                        background->height, target->skipZeroTile);
                }
            } else {
                Display_LoadBackground(target, background);
            }
            break;
        }
        case NTBG_TAG_OBJD:
            Display_LoadObject(target, (NtbgObject *)block);
            break;
        }
        block = (NtbgBlock *)((u8 *)block + block->size);
    }
    DC_StoreAll();
    return 0;
}
