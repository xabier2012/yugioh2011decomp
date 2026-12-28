// Cell animation, sprite submission and G2D resource loading.
#pragma thumb on

#include "display_cell.h"
#include "display_target.h"
#include "file.h"
#include "heap.h"
#include "variables.h"

#include <mi.h>
#include <os.h>

// All three draw paths share this staging buffer.
GXOamAttr gCellObjects[128];

// Keep the buffer first in the source. mwcc groups the three words below
// at the start of BSS and addresses all three from the palette size.
u32 gLastPaletteSize;
u32 gLastTileSize;
BOOL gWaitForCellPalette;

// Empty in BYYP. The display setup calls this after setting both OBJ mapping shifts.
void func_0201d094(void) {}

BOOL Display_IsCellAnimationActive(const NNSG2dCellAnimation *animation) {
    return animation->controller.active;
}

void Display_SetCellAnimationActive(NNSG2dCellAnimation *animation, BOOL active) {
    animation->controller.active = active;
}

void Display_SetCellFrame(NNSG2dCellAnimation *animation, u16 frame) {
    NNS_G2dSetCellAnimationCurrentFrame(animation, frame);
}

void Display_SetCellFrameTime(NNSG2dCellAnimation *animation, s32 time) {
    animation->controller.frameTime = time;
}

u16 Display_GetCellFrameCount(const NNSG2dCellAnimation *animation) {
    return animation->controller.sequence->frameCount;
}

s32 Display_GetObjectLayer(s32 display) {
    switch (display) {
    case DISPLAY_MAIN:
        return DISPLAY_MAIN_OBJ;
    case DISPLAY_SUB:
        return DISPLAY_SUB_OBJ;
    default:
        return 0;
    }
}

// Requires a nonempty cell and enough free sprites. Inserting in reverse preserves
// the order of the objects because each allocation prepends to the bucket.
DisplaySprite *Display_DrawCell(s32 display, const NNSG2dCellData *cell, const fx32 *position,
                                u16 affineIndex, BOOL doubleSize, const MtxFx22 *matrix, s32 bucket,
                                s32 priority, s32 tileOffset, s32 paletteOffset, s32 mode, s32 mosaic) {
    s32 tile = tileOffset >> (Display_GetTargetValue(Display_GetObjectLayer(display)) + 5);
    s32 bank = paletteOffset >> 9;
    DisplaySprite *sprite;
    s32 i, count;

    // The first 512 bytes use 16-color banks, larger offsets use 256-color banks.
    if (paletteOffset < 512) {
        bank = paletteOffset >> 5;
    }
    count = NNS_G2dMakeCellToOams(gCellObjects, ARRAY_COUNT(gCellObjects), cell, matrix,
                                   position, affineIndex, doubleSize);
    for (i = 0; i < count; i++) {
        sprite = Display_AllocSprite(display, bucket);
        MIi_CpuCopy16(&gCellObjects[count - i - 1], sprite, sizeof(sprite->entry.attributes));
        sprite->entry.fields.tile += tile;
        sprite->entry.fields.palette += bank;
        sprite->entry.fields.priority = priority;
        sprite->entry.fields.mosaic = mosaic;
        sprite->entry.fields.mode = mode;
    }
    return sprite;
}

static inline void SetRotation(MtxFx22 *out, fx32 sine, fx32 cosine) {
    out->m[0][0] = cosine;
    out->m[0][1] = sine;
    out->m[1][0] = -sine;
    out->m[1][1] = cosine;
}

// Cell data packs three halfwords per object, without the OAM affine parameter.
static inline s32 ObjectY(const NNSG2dCellData *cell, u16 index) {
    GXOamAttr entry;
    const u16 *source = cell->objects[index];

    entry.attributes[0] = source[0];
    entry.attributes[1] = source[1];
    entry.attributes[2] = source[2];
    return (s16)entry.fields.y;
}

// Clip the original object before applying frame translation. The return value
// is defined only when at least one sprite was submitted.
DisplaySprite *Display_DrawCellAnimation(s32 display, NNSG2dCellAnimation *animation,
                                         const fx32 *position, u16 affineIndex, BOOL doubleSize,
                                         const MtxFx22 *matrix, s32 bucket, s32 priority,
                                         s32 tileOffset, s32 paletteOffset,
                                         s32 mode, s32 mosaic) {
    const NNSG2dCellData *cell = animation->cell;
    s32 tile = tileOffset >> (Display_GetTargetValue(Display_GetObjectLayer(display)) + 5);
    s32 dx = 0;
    s32 dy = 0;
    s32 bank;
    s32 count, type;
    DisplaySprite *sprite;
    s32 i;
    const void *frame;

    if (paletteOffset >= 512) {
        bank = paletteOffset >> 9;
    } else {
        bank = paletteOffset >> 5;
    }
    count = NNS_G2dMakeCellToOams(gCellObjects, ARRAY_COUNT(gCellObjects), cell, matrix,
                                   position, affineIndex, doubleSize);
    type = animation->controller.sequence->type & 0xFF;
    frame = NNS_G2dGetAnimCtrlCurrentElement(animation);
    NNS_G2dInitSRTControl(&animation->transform, 1);
    if (matrix != NULL) {
        MtxFx22 identity;
        fx32 sine = data_0209d568[0];
        fx32 cosine = data_0209d568[1];

        identity.m[0][0] = cosine;
        identity.m[0][1] = sine;
        identity.m[1][0] = -sine;
        identity.m[1][1] = cosine;
        Display_SetAffineMatrix(Display_GetAffineSlot(display, affineIndex), &identity);
    }
    if (type != 0) {
        if (type == 2) {
            const NNSG2dAnimDataT *translation = frame;

            dx = translation->x;
            dy = translation->y;
        } else {
            const NNSG2dAnimDataSRT *srt = frame;

            if (matrix != NULL) {
                MtxFx22 transform;
                s32 index = (srt->angle >> 4) * 2;
                fx32 sine = data_0209d568[index];
                fx32 cosine = data_0209d568[index + 1];

                SetRotation(&transform, sine, cosine);
                MTX_ScaleApply22(&transform, &transform, FX_Inv(srt->scaleX), FX_Inv(srt->scaleY));
                MTX_Concat22(matrix, &transform, &transform);
                Display_SetAffineMatrix(Display_GetAffineSlot(display, affineIndex), &transform);
            }
            dx = srt->x;
            dy = srt->y;
        }
    }
    for (i = 0; i < count; i++) {
        s32 index = count - i - 1;
        s16 y = ObjectY(cell, index);
        s32 screenY;

        if (y > 127) {
            y |= 0xFF00;
        }
        screenY = (s32)(((u32)y << 12) + position[1] + 0x800) >> 12;
        if (screenY <= -64 || screenY >= 192) {
            continue;
        }
        sprite = Display_AllocSprite(display, bucket);
        MIi_CpuCopy16(&gCellObjects[index], sprite, sizeof(sprite->entry.attributes));
        sprite->entry.fields.tile += tile;
        sprite->entry.fields.palette += bank;
        sprite->entry.fields.x += dx;
        sprite->entry.fields.y += dy;
        sprite->entry.fields.priority = priority;
        sprite->entry.fields.mosaic = mosaic;
        sprite->entry.fields.mode = mode;
    }
    return sprite;
}

// Convert signed 20.12 coefficients to the 8.8 values interleaved with four OAM entries.
void Display_SetAffineMatrix(DisplayAffineSlot *slot, const MtxFx22 *matrix) {
    slot->entries[0].coefficient = matrix->m[0][0] >> 4;
    slot->entries[1].coefficient = matrix->m[0][1] >> 4;
    slot->entries[2].coefficient = matrix->m[1][0] >> 4;
    slot->entries[3].coefficient = matrix->m[1][1] >> 4;
}

// Requires a nonempty cell with valid OBJ shapes and enough free sprites.
// If object zero is clipped, return its staging entry instead of a list node.
GXOamAttr *Display_DrawCellClipped(s32 display, const NNSG2dCellData *cell,
                                   const fx32 *position, u16 affineIndex, BOOL doubleSize,
                                   const MtxFx22 *matrix, s32 bucket, s32 priority,
                                   s32 tileOffset, s32 paletteOffset,
                                   s32 mode, s32 mosaic) {
    s32 tile = tileOffset >> (Display_GetTargetValue(Display_GetObjectLayer(display)) + 5);
    fx32 origin[2];
    s32 bank;
    GXOamAttr *sprite;
    s32 i, count;

    origin[0] = 0;
    origin[1] = 0;
    if (paletteOffset >= 512) {
        bank = paletteOffset >> 9;
    } else {
        bank = paletteOffset >> 5;
    }
    count = NNS_G2dMakeCellToOams(gCellObjects, ARRAY_COUNT(gCellObjects), cell, matrix,
                                   origin, affineIndex, doubleSize);
    for (i = 0; i < count; i++) {
        s32 index = count - i - 1;
        s32 x, y;
        s32 width;
        s32 newX, newY;
        u16 shape;

        sprite = &gCellObjects[index];
        x = sprite->fields.x;
        y = sprite->fields.y;
        shape = (u8)sprite->fields.shape | ((u8)sprite->fields.size << 8);

        // Low byte selects square, wide or tall. The high byte selects the size.
        switch (shape) {
        case 0x000:
            width = 8;
            break;
        case 0x001:
            width = 16;
            break;
        case 0x002:
            width = 8;
            break;
        case 0x100:
            width = 16;
            break;
        case 0x101:
            width = 32;
            break;
        case 0x102:
            width = 8;
            break;
        case 0x200:
            width = 32;
            break;
        case 0x201:
            width = 32;
            break;
        case 0x202:
            width = 16;
            break;
        case 0x300:
            width = 64;
            break;
        case 0x301:
            width = 64;
            break;
        case 0x302:
            width = 32;
            break;
        }

        newY = (y + (position[1] >> 12)) & 255;
        if ((position[0] >> 12) < 0) {
            if (x >= 256) {
                x -= 512;
            }
            x += position[0] >> 12;
            if (x < -width) {
                continue;
            }
            newX = x & 511;
        } else {
            newX = x + (position[0] >> 12);
            if (x >= 256) {
                // Negative object coordinates wrap at 512 before the right edge.
                if (newX >= 512 + 256) {
                    continue;
                }
            } else if (newX >= 256) {
                continue;
            }
            newX &= 511;
        }
        sprite->fields.x = newX;
        sprite->fields.y = newY;
        sprite = &Display_AllocSprite(display, bucket)->entry;
        MIi_CpuCopy16(&gCellObjects[index], sprite, sizeof(sprite->attributes));
        sprite->fields.tile += tile;
        sprite->fields.palette += bank;
        sprite->fields.priority = priority;
        sprite->fields.mosaic = mosaic;
        sprite->fields.mode = mode;
    }
    return sprite;
}

// The unpacked data points into the loaded file. Keep the allocation on success.
#define DEFINE_CELL_LOADER(name, type, unpack)             \
    void *name(type **out, const char *path) {             \
        void *file = File_Load(path, 4, 0);                \
        if (file != NULL) {                                \
            if (unpack(file, out)) {                       \
                return file;                               \
            }                                              \
            Heap_Free(file);                               \
        }                                                  \
        return NULL;                                       \
    }

DEFINE_CELL_LOADER(Display_LoadCellBank, NNSG2dCellDataBank, NNS_G2dGetUnpackedCellBank)
DEFINE_CELL_LOADER(Display_LoadCellAnimBank, NNSG2dAnimBankData, NNS_G2dGetUnpackedAnimBank)
DEFINE_CELL_LOADER(Display_LoadMultiCellBank, NNSG2dMultiCellDataBank, NNS_G2dGetUnpackedMultiCellBank)
DEFINE_CELL_LOADER(Display_LoadMultiCellAnimBank, NNSG2dAnimBankData, NNS_G2dGetUnpackedMCAnimBank)
DEFINE_CELL_LOADER(Display_LoadCharacter, NNSG2dCharacterData, NNS_G2dGetUnpackedCharacterData)
DEFINE_CELL_LOADER(Display_LoadCellPalette, NNSG2dPaletteData, NNS_G2dGetUnpackedPaletteData)
DEFINE_CELL_LOADER(Display_LoadBitmapCharacter, NNSG2dCharacterData, NNS_G2dGetUnpackedCharacterData)

void Display_UploadCellPalette(const NNSG2dPaletteData *palette, u32 offset, s32 type, NNSG2dImagePaletteProxy *proxy, s32 byteCount)
{
    u32 size = byteCount;

    DC_FlushRange(palette->colors, size);
    switch (type) {
    case NNS_G2D_VRAM_TYPE_2DMAIN:
        if (palette->extended) {
            if (gWaitForCellPalette) {
                OS_WaitVBlankIntr();
            }
            GX_BeginLoadOBJExtPltt();
            GX_LoadOBJExtPltt(palette->colors, offset, size);
            GX_EndLoadOBJExtPltt();
        } else {
            GX_LoadOBJPltt(palette->colors, offset, size);
        }
        break;
    case NNS_G2D_VRAM_TYPE_2DSUB:
        if (palette->extended) {
            if (gWaitForCellPalette) {
                OS_WaitVBlankIntr();
            }
            GXS_BeginLoadOBJExtPltt();
            GXS_LoadOBJExtPltt(palette->colors, offset, size);
            GXS_EndLoadOBJExtPltt();
        } else {
            GXS_LoadOBJPltt(palette->colors, offset, size);
        }
        break;
    case NNS_G2D_VRAM_TYPE_3DMAIN:
        if (gWaitForCellPalette) {
            OS_WaitVBlankIntr();
        }
        GX_BeginLoadTexPltt();
        GX_LoadTexPltt(palette->colors, offset, size);
        GX_EndLoadTexPltt();
        break;
    }
    proxy->format = palette->format;
    proxy->extended = palette->extended;
    NNS_G2dSetImagePaletteLocation(proxy, type, offset);
}

// The caller passes the bank too, but only the players and their backing files are freed.
void Display_FreeCellResources(const NNSG2dAnimBankData *bank, NNSG2dCellAnimation **players, void **files)
{
    s32 i;

    Heap_Free(*players);
    for (i = 0; i < DISPLAY_CELL_FILE_COUNT; i++) {
        if (files[i] != NULL) {
            Heap_Free(files[i]);
        }
    }
}

// Keep both bank files for the players. Tile and palette files are temporary.
void Display_LoadCellResources(NNSG2dAnimBankData **animations, NNSG2dCellDataBank **cells, NNSG2dCellAnimation **players, u32 tileOffset, u32 paletteOffset, s32 type, const DisplayCellPaths *paths, BOOL extended, s32 paletteSize, void **files)
{
    NNSG2dImageProxy image;
    NNSG2dImagePaletteProxy colors;
    NNSG2dCharacterData *tiles;
    NNSG2dPaletteData *palette;
    void *file;

    NNS_G2dInitImageProxy(&image);
    NNS_G2dInitImagePaletteProxy(&colors);
    if (paths->cells != NULL && paths->animations != NULL) {
        files[0] = Display_LoadCellBank(cells, paths->cells);
        files[1] = Display_LoadCellAnimBank(animations, paths->animations);
        Display_AllocCellAnimations(*animations, *cells, players);
    }
    if (paths->tiles != NULL) {
        file = Display_LoadCharacter(&tiles, paths->tiles);
        gLastTileSize = tiles->size;
        NNS_G2dLoadImage1DMapping(tiles, tileOffset, type, &image);
        Heap_Free(file);
    }
    if (paths->palette != NULL) {
        file = Display_LoadCellPalette(&palette, paths->palette);
        gLastPaletteSize = palette->size;
        // The caller overrides the file flag and can upload just part of the palette.
        palette->extended = extended;
        if (paletteSize > 0) {
            Display_UploadCellPalette(palette, paletteOffset, type, &colors, paletteSize);
        }
        Heap_Free(file);
    }
}

void Display_AllocCellAnimations(const NNSG2dAnimBankData *animations, const NNSG2dCellDataBank *cells, NNSG2dCellAnimation **out)
{
    NNSG2dCellAnimation *animation;
    s32 i;

    animation = Heap_Alloc(animations->count * sizeof(NNSG2dCellAnimation), 4, 0);
    *out = animation;
    i = 0;
    // With -ipa file a for loop adds a count > 0 guard before the loop.
    while (i < animations->count) {
        NNS_G2dInitCellAnimation(animation, NNS_G2dGetAnimSequenceByIdx(animations, i), cells);
        i++;
        animation++;
    }
}
