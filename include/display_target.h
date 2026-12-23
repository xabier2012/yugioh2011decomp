#ifndef DISPLAY_TARGET_H
#define DISPLAY_TARGET_H

#include "ntbg.h"
#include "types.h"

#define DISPLAY_SCREEN_ADDRESS_MASK 0xFFF00000

enum {
    DISPLAY_MAIN_BG0 = 0,
    DISPLAY_MAIN_BG1 = 1,
    DISPLAY_MAIN_BG2 = 2,
    DISPLAY_MAIN_BG3 = 3,
    DISPLAY_MAIN_OBJ = 4,
    DISPLAY_SUB_BG0 = 5,
    DISPLAY_SUB_BG1 = 6,
    DISPLAY_SUB_BG2 = 7,
    DISPLAY_SUB_BG3 = 8,
    DISPLAY_SUB_OBJ = 9
};

// Shared by the script queue and direct NTBG loads such as the startup logos.
typedef struct {
    /* 0x00 */ void *handle;
    /* 0x04 */ u8 *objectTable;
    /* 0x08 */ s32 screenDest;
    /* 0x0C */ s32 charOffset;
    /* 0x10 */ s16 paletteOffset;
    /* 0x12 */ u16 objectCount;
    /* 0x14 */ u16 layer : 4;
    /* 0x14 */ u16 extendedPalette : 1;
    /* 0x14 */ u16 mode : 2;
    /* 0x14 */ u16 unk_14_7 : 2;
    /* 0x14 */ u16 color256 : 1;
    /* 0x14 */ u16 unk_14_10 : 2;
    /* 0x14 */ u16 objectShape : 4;
    /* 0x16 */ u16 sourceWidth : 7;
    /* 0x16 */ u16 sourceHeight : 7;
    /* 0x16 */ u16 cropped : 1;
    /* 0x16 */ u16 skipTiles : 1;
    /* 0x18 */ u32 mapX : 7;
    /* 0x18 */ u32 mapY : 7;
    /* 0x18 */ s32 paletteSlot : 3;
    /* 0x18 */ u32 objectColumns : 7;
    /* 0x18 */ u32 unk_18_24 : 2;
    /* 0x18 */ u32 byteMap : 1;
    /* 0x1C */ u32 mapWidth : 8;
    /* 0x1C */ u32 mapHeight : 8;
    /* 0x1C */ u32 alternateLoad : 1;
    /* 0x1C */ u32 skipZeroTile : 1;
    /* 0x1C */ u32 unk_1C_18 : 14;
    /* 0x20 */ u32 paletteSize;
    /* 0x24 */ u16 left : 8;
    /* 0x24 */ u16 top : 8;
    /* 0x26 */ u16 right : 8;
    /* 0x26 */ u16 bottom : 8;
} ScriptLoadTarget; // size 0x28

extern u32 gLastPaletteSize;
extern u32 gLastTileSize;

s32 Display_InitLoadTarget(ScriptLoadTarget *target);
s32 Display_LoadPalette(ScriptLoadTarget *target, const NtbgPalette *palette);
void Display_CopyScreen(const void *src, u32 layer, u32 dest, u32 size);
void Display_CopyBackgroundMap(ScriptLoadTarget *target, const NtbgBackground *background);
s32 Display_GetScreenBlockOffset(const ScriptLoadTarget *target, s32 x, s32 y);
s32 Display_LoadBackground(ScriptLoadTarget *target, NtbgBackground *background);
void Display_Clear4bppRect(u8 *tiles, s32 x, s32 y, s32 width, s32 height);
s32 Display_LoadObject(ScriptLoadTarget *target, NtbgObject *object);
s32 Display_LoadGraphics(ScriptLoadTarget *target);
s32 Display_LoadTexture(const NtbgHeader *header, s32 textureOffset, s32 paletteOffset);
s32 Display_LoadExpandedGraphics(ScriptLoadTarget *target);
void Display_CopyTileRect(s32 color256, const u8 *src, s32 srcColumns, s32 srcRows, u8 *dst,
                          s32 columns, s32 rows, s32 x, s32 y, s32 width, s32 height,
                          s32 fromColor, s32 toColor);

u16 *Display_GetScreenBase(s32 layer);
u8 *Display_GetCharBase(s32 layer);
void Display_SetTargetValue(s32 target, s32 value);
s32 Display_GetTargetValue(s32 target);

#endif // DISPLAY_TARGET_H
