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
DisplaySprite *Display_DrawCell(s32 display, const NNSG2dCellData *cell, const s32 *position,
                                u16 affineIndex, BOOL doubleSize, const s32 *matrix, s32 bucket,
                                s32 priority, s32 tileOffset, s32 paletteOffset, s32 mode, s32 mosaic);
void Display_AllocCellAnimations(const NNSG2dAnimBankData *animations, const NNSG2dCellDataBank *cells,
                                NNSG2dCellAnimation **out);

#endif // DISPLAY_CELL_H
