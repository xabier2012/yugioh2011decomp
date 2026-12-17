// NTBG and NTTX block dispatch, graphics transfers and packed tile edits.
#pragma thumb on

#include "display_target.h"

#include <gx.h>
#include <mi.h>
#include <os.h>

// Little-endian block tags as read directly from the file.
#define NTBG_TAG_PALT 0x544C4150
#define NTBG_TAG_BGDT 0x54444742
#define NTBG_TAG_OBJD 0x444A424F
#define NTTX_TAG_IMGE 0x45474D49
#define NTTX_FORMAT_4X4 5
#define TEXTURE_SLOT_SIZE 0x20000u

u32 gLastTileSize;

s32 Display_LoadBackground(ScriptLoadTarget *target, NtbgBackground *background) {
    u32 mapSize = (background->mapSize + 3) & ~3;
    const u8 *map = (const u8 *)(background + 1);

    target->mode = background->mode;
    target->unk_14_7 = background->unk_09;
    target->sourceWidth = (u8)background->width;
    target->sourceHeight = (u8)background->height;
    if (background->mode) {
        target->color256 = 1;
    } else {
        target->color256 = 0;
    }

    // Split the crop at the first 32-tile boundary on each axis.
    if (target->screenDest != -1) {
        if ((target->mapX < 32 && target->mapX + (target->right - target->left) >= 32)
            || (target->mapY < 32 && target->mapY + (target->bottom - target->top) >= 32)) {
            ScriptLoadTarget part = *target;
            s32 splitX = 0;
            s32 splitY = 0;
            s32 endX = target->mapX + (target->right - target->left);
            s32 endY = target->mapY + (target->bottom - target->top);

            if (endX >= 32) {
                part.right = (u16)(target->left + 32 - target->mapX);
                splitX = part.right;
            }
            if (endY >= 32) {
                part.bottom = (u16)(target->top + 32 - target->mapY);
                splitY = part.bottom;
            }
            Display_CopyBackgroundMap(&part, background);
            if (endX >= 32) {
                part = *target;
                part.left = (u16)splitX;
                part.mapX = 0;
                if (endY >= 32) {
                    part.bottom = (u16)(target->top + 32 - target->mapY);
                }
                part.screenDest = Display_GetScreenBlockOffset(target, 32, part.mapY);
                Display_CopyBackgroundMap(&part, background);
            }
            if (endY >= 32) {
                part = *target;
                part.top = (u16)splitY;
                // The lower-left piece keeps mapY and resets mapX in BYYP.
                part.mapX = 0;
                if (endX >= 32) {
                    part.right = (u16)(target->left + 32 - target->mapX);
                }
                part.screenDest = Display_GetScreenBlockOffset(target, part.mapX, 32);
                Display_CopyBackgroundMap(&part, background);
                if (endX >= 32) {
                    part = *target;
                    part.left = (u16)splitX;
                    part.top = (u16)splitY;
                    part.mapX = 0;
                    part.mapY = 0;
                    part.screenDest = Display_GetScreenBlockOffset(target, 32, 32);
                    Display_CopyBackgroundMap(&part, background);
                }
            }
        } else {
            ScriptLoadTarget part = *target;
            if (!(part.screenDest & DISPLAY_SCREEN_ADDRESS_MASK)) {
                part.screenDest = Display_GetScreenBlockOffset(target, part.mapX, part.mapY);
                if (part.mapX >= 32) {
                    part.mapX -= 32;
                }
                if (part.mapY >= 32) {
                    part.mapY -= 32;
                }
            }
            Display_CopyBackgroundMap(&part, background);
        }
    }

    if (target->charOffset != -1 && !target->skipTiles && background->tileSize) {
        gLastTileSize = background->tileSize;
        DC_FlushRange(map + mapSize, background->tileSize);
        if (background->mode >= 10) {
            switch (target->layer) {
            case DISPLAY_MAIN_BG2:
                GX_LoadBG2Scr(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_MAIN_BG3:
                GX_LoadBG3Scr(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_SUB_BG2:
                GXS_LoadBG2Scr(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_SUB_BG3:
                GXS_LoadBG3Scr(map + mapSize, target->charOffset, background->tileSize);
                break;
            }
        } else {
            switch (target->layer) {
            case DISPLAY_MAIN_BG0:
                GX_LoadBG0Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_MAIN_BG1:
                GX_LoadBG1Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_MAIN_BG2:
                GX_LoadBG2Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_MAIN_BG3:
                GX_LoadBG3Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_SUB_BG0:
                GXS_LoadBG0Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_SUB_BG1:
                GXS_LoadBG1Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_SUB_BG2:
                GXS_LoadBG2Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_SUB_BG3:
                GXS_LoadBG3Char(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_MAIN_OBJ:
                GX_LoadOBJ(map + mapSize, target->charOffset, background->tileSize);
                break;
            case DISPLAY_SUB_OBJ:
                GXS_LoadOBJ(map + mapSize, target->charOffset, background->tileSize);
                break;
            }
        }
    }
    return 0;
}

// A row of 32 tiles spans 1024 bytes. Each step visits one packed pair.
void Display_Clear4bppRect(u8 *tiles, s32 x, s32 y, s32 width, s32 height) {
    s32 i, j;

    for (j = y; j < y + height; j++) {
        for (i = x; i < x + width; i += 2) {
            u8 *pair = tiles + (j / 8) * 1024 + (i / 8) * 32 + (j % 8) * 4 + (i % 8) / 2;

            // Preserve the original edge tests even for odd starts and widths.
            if (i == x && i % 2) {
                MI_CpuFill8(pair, *pair & 0xF, 1);
            } else if (i == x + width - 1 && i % 2) {
                MI_CpuFill8(pair, *pair & 0xF0, 1);
            } else {
                MI_CpuFill8(pair, 0, 1);
            }
        }
    }
}

s32 Display_LoadObject(ScriptLoadTarget *target, NtbgObject *object) {
    u8 *table = (u8 *)(object + 1);
    u32 tableSize = (object->tableSize + 3) & ~3;

    if (object->tableSize) {
        target->objectTable = table;
        target->objectCount = (u16)(object->tableSize / object->stride);
        target->objectShape = object->shape;
        target->mode = object->mode;
        target->objectColumns = object->columns;
    }
    if (target->charOffset != -1 && object->tileSize) {
        gLastTileSize = object->tileSize;
        DC_FlushRange(table + tableSize, object->tileSize);
        switch (target->layer) {
        case DISPLAY_MAIN_OBJ:
            GX_LoadOBJ(table + tableSize, target->charOffset, object->tileSize);
            break;
        case DISPLAY_SUB_OBJ:
            GXS_LoadOBJ(table + tableSize, target->charOffset, object->tileSize);
            break;
        case DISPLAY_MAIN_BG0:
            GX_LoadBG0Char(table + tableSize, target->charOffset, object->tileSize);
            break;
        case DISPLAY_MAIN_BG1:
            GX_LoadBG1Char(table + tableSize, target->charOffset, object->tileSize);
            break;
        case DISPLAY_MAIN_BG2:
            GX_LoadBG2Char(table + tableSize, target->charOffset, object->tileSize);
            break;
        case DISPLAY_MAIN_BG3:
            GX_LoadBG3Char(table + tableSize, target->charOffset, object->tileSize);
            break;
        }
    }
    return 0;
}

s32 Display_LoadGraphics(ScriptLoadTarget *target) {
    NtbgHeader *header;
    NtbgBlock *block;
    s32 count, i;

    if (!target->alternateLoad) {
        header = target->handle;
        block = (NtbgBlock *)((u8 *)header + header->headerSize);
        count = header->blockCount;
        for (i = 0; i < count; i++) {
            switch (block->tag) {
            case NTBG_TAG_PALT:
                if (target->paletteOffset != -1) {
                    Display_LoadPalette(target, (NtbgPalette *)block);
                }
                break;
            case NTBG_TAG_BGDT:
                Display_LoadBackground(target, (NtbgBackground *)block);
                break;
            case NTBG_TAG_OBJD:
                Display_LoadObject(target, (NtbgObject *)block);
                break;
            }
            block = (NtbgBlock *)((u8 *)block + block->size);
        }
        DC_StoreAll();
        return 0;
    }
    return func_0201cba0(target);
}

s32 Display_LoadTexture(const NtbgHeader *header, s32 textureOffset, s32 paletteOffset) {
    s32 count = header->blockCount;
    const NtbgBlock *block = (const NtbgBlock *)((const u8 *)header + header->headerSize);
    s32 i;

    for (i = 0; i < count; i++) {
        switch (block->tag) {
        case NTBG_TAG_PALT: {
            const NtbgPalette *palette = (const NtbgPalette *)block;
            const u8 *colors = (const u8 *)(palette + 1);
            u32 size = palette->colorCount * 2;

            if (size && paletteOffset >= 0) {
                DC_FlushRange(colors, size);
                GX_BeginLoadTexPltt();
                GX_LoadTexPltt(colors, paletteOffset, size);
                GX_EndLoadTexPltt();
            }
            break;
        }
        case NTTX_TAG_IMGE: {
            const NttxImage *image = (const NttxImage *)block;
            const u8 *data = (const u8 *)(image + 1);
            u32 size = image->dataSize;

            if (size && textureOffset >= 0) {
                if (image->format == NTTX_FORMAT_4X4) {
                    s32 width = 1 << (image->widthShift + 3);
                    s32 height = 1 << (image->heightShift + 3);
                    s32 texelSize = width * height / 4;
                    u32 indexOffset;

                    DC_FlushRange(data, size);
                    GX_BeginLoadTex();
                    GX_LoadTex(data, textureOffset, texelSize);
                    // Slot 1 holds the two index tables for textures in slots 0 and 2.
                    if (textureOffset < TEXTURE_SLOT_SIZE) {
                        indexOffset = TEXTURE_SLOT_SIZE + (u32)textureOffset / 2;
                    } else {
                        indexOffset = TEXTURE_SLOT_SIZE + TEXTURE_SLOT_SIZE / 2 + (textureOffset - 2 * TEXTURE_SLOT_SIZE) / 2;
                    }
                    GX_LoadTex(data + ((texelSize + 3) & ~3), indexOffset, texelSize / 2);
                } else {
                    DC_FlushRange(data, size);
                    GX_BeginLoadTex();
                    GX_LoadTex(data, textureOffset, size);
                }
                GX_EndLoadTex();
            }
            break;
        }
        }
        block = (const NtbgBlock *)((const u8 *)block + block->size);
    }
    return 0;
}
