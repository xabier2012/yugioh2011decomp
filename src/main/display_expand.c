// Expand NTBG tiles and copy pixel rectangles into tiled character memory.
#pragma thumb on

#include "display_target.h"
#include "heap.h"

#include <os.h>

enum {
    TILE_SIDE = 8,
    TILE_BYTES_8BPP = 64,
    TILE_BYTES_4BPP = 32,
    // Distance in halfwords from the end of one row to the same row of the next tile.
    GAP_8BPP = 28,
    GAP_4BPP = 14
};

static s32 sPixelShifts[4] = { 0, 4, 8, 12 };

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

// Copy a rectangle from a single 8x8 tile.
// Only the destination column count affects addressing. Callers must bound the height.
void Display_CopyTileRect(s32 color256, const u8 *src, s32 srcColumns, s32 srcRows, u8 *dst,
                          s32 columns, s32 rows, s32 x, s32 y, s32 width, s32 height,
                          s32 fromColor, s32 toColor) {
    s32 cursor, word;

    if (color256 == 1) {
        u16 *line;
        s32 row;
        u16 *out;
        s32 limit;
        s32 words;
        u32 odd = x % 2;

        limit = 4 - (x % TILE_SIDE) / 2;
        words = (width + 2) / 2u;
        line = Heap_Alloc(words * sizeof(u16), 4, 0);
        for (row = 0; row < height; row++) {
            MI_CpuFill8(line, 0, words * sizeof(u16));
            // Reusing the signed cursor for byte alignment keeps the original spill order.
            cursor = odd;
            out = (u16 *)(dst + (y % TILE_SIDE * 8 + y / TILE_SIDE * (columns * TILE_BYTES_8BPP)
                                 + x % TILE_SIDE + x / TILE_SIDE * TILE_BYTES_8BPP) - cursor);
            cursor = 0;
            if (odd) {
                line[0] |= (u16)(out[0] & 0xFF);
                for (cursor = 1; cursor < width + 1; cursor++) {
                    line[cursor / 2] |= (u16)(src[cursor - 1] << (cursor % 2 * 8));
                }
            } else {
                for (; cursor < width; cursor++) {
                    line[cursor / 2] |= (u16)(src[cursor] << (cursor % 2 * 8));
                }
            }
            if (cursor % 2) {
                u16 *last = line + cursor / 2;
                s32 skip;
                if (cursor / 2 >= limit) {
                    skip = GAP_8BPP;
                } else {
                    skip = 0;
                }
                *last |= (u16)((out + cursor / 2)[skip] & 0xFF00);
                cursor++;
            }
            for (word = 0; word < cursor / 2; word++) {
                if (word < limit) {
                    out[word] = line[word];
                } else if (x / TILE_SIDE < columns - 1) {
                    out[word + GAP_8BPP] = line[word];
                }
            }
            src += 8;
            y++;
        }
        Heap_Free(line);
    } else {
        u16 *line;
        s32 row;
        u16 *out;
        s32 limit;
        s32 start, pixel, slot;
        s32 words;

        limit = 2 - (x % TILE_SIDE) / 4;
        words = (width + 6) / 4;
        line = Heap_Alloc(words * sizeof(u16), 4, 0);
        for (row = 0; row < height; row++) {
            MI_CpuFill8(line, 0, words * sizeof(u16));
            start = (x / 2) % 2;
            out = (u16 *)(dst + (y % TILE_SIDE * 4 + y / TILE_SIDE * (columns * TILE_BYTES_4BPP)
                                 + (x % TILE_SIDE) / 2 + x / TILE_SIDE * TILE_BYTES_4BPP) - start);
            cursor = 0;
            // BYYP preserves at most one leading nibble, at the preceding byte boundary.
            for (start = (x % TILE_SIDE) / 2 * 2; start < x % TILE_SIDE; start++) {
                line[cursor] |= (u16)(out[cursor] & (15 << (start * 4)));
                if (start == 3) {
                    cursor++;
                }
            }
            for (pixel = 0; pixel < width; pixel++) {
                s32 color = (src[pixel / 2] & (15 << (pixel % 2 * 4))) >> (pixel % 2 * 4);
                if (fromColor && fromColor == color) {
                    color = toColor;
                }
                slot = (start + pixel) % 4;
                line[cursor] |= (u16)(color << sPixelShifts[slot]);
                if (slot == 3) {
                    cursor++;
                }
            }
            s32 end = (start + pixel) % 4;
            if (end) {
                u16 *last = line + cursor;
                s32 skip = cursor >= limit ? GAP_4BPP : 0;
                for (; end < 4; end++) {
                    *last |= (u16)((out + cursor)[skip] & (15 << (end * 4)));
                }
                cursor++;
            }
            for (word = 0; word < cursor; word++) {
                if (word < limit) {
                    out[word] = line[word];
                } else if (x / TILE_SIDE < columns - 1) {
                    out[word + GAP_4BPP] = line[word];
                }
            }
            src += 4;
            y++;
        }
        Heap_Free(line);
    }
}
