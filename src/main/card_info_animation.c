// Card information panel animation slots and their two rendering paths.
#pragma thumb on

#include <mi.h>
#include <os.h>

#include "card_info.h"
#include "display_cell.h"
#include "display_target.h"
#include "file.h"
#include "registers.h"

#define CARD_INFO_OBJECT_COUNT 128
#define CARD_INFO_OPAQUE       31
#define CARD_INFO_PATH_SIZE    40

// The two stat icons use the top eight rows of their cells above the LP bar.
#define CARD_INFO_STAT_ICON_Y 138
#if CARD_INFO_STAT_ICON_Y < 136 || CARD_INFO_STAT_ICON_Y > 144
#error Keep the ATK and DEF icons within the 16-pixel stat strip
#endif

typedef struct {
    /* 0x00 */ fx32 position[2];
    /* 0x08 */ s32 sequence;
    /* 0x0C */ s32 alpha;
    /* 0x10 */ BOOL active;
} CardInfoAnimation;

// The four path formats occupy consecutive three-word slots.
static struct {
    /* 0x00 */ char cells[12];
    /* 0x0C */ char animations[12];
    /* 0x18 */ char image[12];
    /* 0x24 */ char palette[12];
} sCardInfoPaths = {
    "%s.LZncer", "%s.LZnanr", "%s.LZncbr", "%s.LZnclr"
};

// These share the path block's unit while the quad renderer is delinked.
// With file IPA off the linker sees the positions before the texture sizes.
s32 sCardInfoTextureSizes[8] = { 8, 16, 32, 64, 128, 256, 512, 1024 };
CardInfoPosition sCardInfoPositions[3] = {
    { 0, CARD_INFO_STAT_ICON_Y },
    { 48, CARD_INFO_STAT_ICON_Y },
    { 76, 40 },
};

// This part of the panel also owns the nine words used by CardInfo_GetSlot.
// Without file IPA, mwcc emits these BSS arrays in reverse declaration order.
GXOamAttr sCardInfoObjects[CARD_INFO_OBJECT_COUNT];
NNSG2dCellAnimation sCardInfoPlayers[CARD_INFO_ANIMATION_COUNT];
NNSG2dImageProxy sCardInfoImages[CARD_INFO_ANIMATION_COUNT];
NNSG2dImagePaletteProxy sCardInfoPalettes[CARD_INFO_ANIMATION_COUNT];
CardInfoAnimation sCardInfoAnimations[CARD_INFO_ANIMATION_COUNT];
CardInfoSprites sCardInfoSprites;

// The translucent quad renderer is still delinked.
void CardInfo_DrawAnimationQuad(s32 index, const GXOamAttr *obj);

// The FIFO expects a pair of signed 12.4 texture coordinates.
void CardInfo_SetTexCoord(fx32 s, fx32 t)
{
    REG_TEXCOORD = (u16)((s << 8) >> 16) | ((u16)((t << 8) >> 16) << 16);
}

// Keep the cell and sequence banks alive. The two uploads finish before their files are freed.
void CardInfo_LoadAnimation(s32 index, const char *path, u32 texture, u32 palette, s32 sequence)
{
    char name[CARD_INFO_PATH_SIZE];
    NNSG2dCharacterData *character;
    NNSG2dPaletteData *colors;
    void *file;
    NNSG2dImageProxy *image = &sCardInfoImages[index];
    NNSG2dImagePaletteProxy *imagePalette = &sCardInfoPalettes[index];
    NNSG2dCellDataBank **cells = &sCardInfoSprites.cells[index];
    NNSG2dAnimBankData **animations = &sCardInfoSprites.animBanks[index];
    CardInfoAnimation *slot = &sCardInfoAnimations[index];

    NNS_G2dInitImageProxy(image);
    NNS_G2dInitImagePaletteProxy(imagePalette);
    OS_SPrintf(name, sCardInfoPaths.cells, path);
    sCardInfoSprites.cellFiles[index] = Display_LoadCellBank(cells, name);
    OS_SPrintf(name, sCardInfoPaths.animations, path);
    sCardInfoSprites.animFiles[index] = Display_LoadCellAnimBank(animations, name);
    NNS_G2dInitCellAnimation(&sCardInfoPlayers[index],
        NNS_G2dGetAnimSequenceByIdx(*animations, sequence),
        *cells);

    OS_SPrintf(name, sCardInfoPaths.image, path);
    file = Display_LoadBitmapCharacter(&character, name);
    NNS_G2dLoadImage1DMapping(character, texture, NNS_G2D_VRAM_TYPE_3DMAIN, image);
    File_Free(file);
    OS_SPrintf(name, sCardInfoPaths.palette, path);
    file = Display_LoadCellPalette(&colors, name);
    NNS_G2dLoadPalette(colors, palette, NNS_G2D_VRAM_TYPE_3DMAIN, imagePalette);
    File_Free(file);

    MIi_CpuClearFast(0, slot, sizeof(*slot));
    slot->active = TRUE;
    slot->sequence = sequence;
    slot->alpha = CARD_INFO_OPAQUE;
}

void CardInfo_DrawAnimation(s32 index)
{
    u16 count;
    NNSG2dImageProxy *image = &sCardInfoImages[index];
    NNSG2dImagePaletteProxy *palette = &sCardInfoPalettes[index];
    CardInfoAnimation *slot;
    NNSG2dCellAnimation *player;
    NNSG2dSprite sprite;

    player = &sCardInfoPlayers[index];
    slot = &sCardInfoAnimations[index];

    // The original initializes only byte 11 before copying the entire sprite.
    sprite.unk_0B = 16;
    NNS_G2dSetSpriteDefaultAttr(&sprite);
    if (slot->active) {
        NNS_G2dTickCellAnimation(player, 1 << 12);
        count = NNS_G2dMakeCellToOams(sCardInfoObjects, CARD_INFO_OBJECT_COUNT, player->cell, NULL, slot->position, 0, FALSE);
        if (count != 0) {
            if (slot->alpha == CARD_INFO_OPAQUE) {
                NNS_G2dEntryOamManagerOam(sCardInfoSprites.animationManager, sCardInfoObjects, count);
                NNS_G2dSetupSoftwareSpriteCamera();
                NNS_G2dApplyOamManagerToHWSoftEmu(sCardInfoSprites.animationManager, &image->width, image->location[NNS_G2D_VRAM_TYPE_3DMAIN], palette->location[NNS_G2D_VRAM_TYPE_3DMAIN]);
            } else if (slot->alpha > 0) {
                // The translucent path submits one textured quad per object in reverse order.
                while (count != 0) {
                    CardInfo_DrawAnimationQuad(index, &sCardInfoObjects[count - 1]);
                    count--;
                }
            }
        }
        NNS_G2dResetOamManagerBuffer(sCardInfoSprites.animationManager);
    }
}

void CardInfo_FreeAnimation(s32 index)
{
    CardInfoAnimation *slot = &sCardInfoAnimations[index];

    if (sCardInfoSprites.cellFiles[index] != NULL) {
        File_Free(sCardInfoSprites.cellFiles[index]);
        sCardInfoSprites.cellFiles[index] = NULL;
    }
    if (sCardInfoSprites.animFiles[index] != NULL) {
        File_Free(sCardInfoSprites.animFiles[index]);
        sCardInfoSprites.animFiles[index] = NULL;
    }
    slot->active = FALSE;
}

void CardInfo_SetAnimationPosition(s32 index, s32 x, s32 y)
{
    CardInfoAnimation *slot = &sCardInfoAnimations[index];

    slot->position[0] = x * (1 << 12);
    slot->position[1] = y * (1 << 12);
}

BOOL CardInfo_IsSubBackground(s32 layer)
{
    switch (layer) {
    case DISPLAY_SUB_BG0:
    case DISPLAY_SUB_BG1:
    case DISPLAY_SUB_BG2:
    case DISPLAY_SUB_BG3:
        return TRUE;
    default:
        return FALSE;
    }
}

u32 CardInfo_GetBackgroundMask(s32 layer)
{
    switch (layer) {
    case DISPLAY_MAIN_BG0:
        return 1 << 0;
    case DISPLAY_MAIN_BG1:
        return 1 << 1;
    case DISPLAY_MAIN_BG2:
        return 1 << 2;
    case DISPLAY_MAIN_BG3:
        return 1 << 3;
    case DISPLAY_SUB_BG0:
        return 1 << 0;
    case DISPLAY_SUB_BG1:
        return 1 << 1;
    case DISPLAY_SUB_BG2:
        return 1 << 2;
    case DISPLAY_SUB_BG3:
        return 1 << 3;
    default:
        return 0;
    }
}

// The two scroll fields wrap independently at 512 pixels.
void CardInfo_SetBackgroundScroll(s32 layer, s32 x, s32 y)
{
    switch (layer) {
    case DISPLAY_MAIN_BG0:
        REG_BG_SCROLL[0] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case DISPLAY_MAIN_BG1:
        REG_BG_SCROLL[1] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case DISPLAY_MAIN_BG2:
        REG_BG_SCROLL[2] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case DISPLAY_MAIN_BG3:
        REG_BG_SCROLL[3] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case DISPLAY_SUB_BG0:
        REG_DB_BG_SCROLL[0] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case DISPLAY_SUB_BG1:
        REG_DB_BG_SCROLL[1] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case DISPLAY_SUB_BG2:
        REG_DB_BG_SCROLL[2] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    case DISPLAY_SUB_BG3:
        REG_DB_BG_SCROLL[3] = (x & 0x1FF) | (((u32)y << 16) & 0x1FF0000);
        break;
    }
}
