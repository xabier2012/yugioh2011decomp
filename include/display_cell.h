#ifndef DISPLAY_CELL_H
#define DISPLAY_CELL_H

#include "display_sprites.h"

#include <g2d.h>

extern GXOamAttr gCellObjects[128];

void func_0201d094(void);
BOOL Display_IsCellAnimationActive(const NNSG2dCellAnimation *animation);
void Display_SetCellAnimationActive(NNSG2dCellAnimation *animation, BOOL active);
void Display_SetCellFrame(NNSG2dCellAnimation *animation, u16 frame);
void Display_SetCellFrameTime(NNSG2dCellAnimation *animation, s32 time);
u16 Display_GetCellFrameCount(const NNSG2dCellAnimation *animation);
s32 Display_GetObjectLayer(s32 display);
DisplaySprite *Display_DrawCell(s32 display, const NNSG2dCellData *cell, const fx32 *position,
                                u16 affineIndex, BOOL doubleSize, const MtxFx22 *matrix, s32 bucket,
                                s32 priority, s32 tileOffset, s32 paletteOffset, s32 mode, s32 mosaic);
DisplaySprite *Display_DrawCellAnimation(s32 display, NNSG2dCellAnimation *animation,
                                         const fx32 *position, u16 affineIndex, BOOL doubleSize,
                                         const MtxFx22 *matrix, s32 bucket, s32 priority,
                                         s32 tileOffset, s32 paletteOffset,
                                         s32 mode, s32 mosaic);
void Display_SetAffineMatrix(DisplayAffineSlot *slot, const MtxFx22 *matrix);
GXOamAttr *Display_DrawCellClipped(s32 display, const NNSG2dCellData *cell,
                                   const fx32 *position, u16 affineIndex, BOOL doubleSize,
                                   const MtxFx22 *matrix, s32 bucket, s32 priority,
                                   s32 tileOffset, s32 paletteOffset,
                                   s32 mode, s32 mosaic);

// Return the owning file allocation. A missing file leaves *out unchanged.
void *Display_LoadCellBank(NNSG2dCellDataBank **out, const char *path);
void *Display_LoadCellAnimBank(NNSG2dAnimBankData **out, const char *path);
void *Display_LoadMultiCellBank(NNSG2dMultiCellDataBank **out, const char *path);
void *Display_LoadMultiCellAnimBank(NNSG2dAnimBankData **out, const char *path);
void *Display_LoadCharacter(NNSG2dCharacterData **out, const char *path);
void *Display_LoadCellPalette(NNSG2dPaletteData **out, const char *path);
void *Display_LoadBitmapCharacter(NNSG2dCharacterData **out, const char *path);
void Display_AllocCellAnimations(const NNSG2dAnimBankData *animations, const NNSG2dCellDataBank *cells,
                                NNSG2dCellAnimation **out);

#endif // DISPLAY_CELL_H
