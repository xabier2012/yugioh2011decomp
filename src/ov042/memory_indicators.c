// Draw the memory board's indicators and tile layers.
#pragma optimize_for_size off

#include "ov042/memory_game.h"
#include "display_cell.h"

#define MEMORY_BADGE_X 56
#define MEMORY_BADGE_Y 144
#define MEMORY_ANIMATE (-1)

MtxFx22 gMemoryCellMatrix;

// Initialize the two-dimensional identity matrix.
void func_0203c30c(MtxFx22 *matrix);

void MemoryGame_DrawRewardBadge(MemoryGame *game)
{
    switch (game->board.indicators.phase) {
    case 12:
    case 14:
    case 15:
    case 16:
    case 17:
    case 18:
    case 19:
    case 21:
    case 22:
    case 23:
    case 24:
        if (game->doubleReward) {
            MemoryGame_DrawAnimatedCell(game, DISPLAY_SUB, game->board.indicators.rewardBadge.animation, MEMORY_ANIMATE,
                                        MEMORY_BADGE_X, MEMORY_BADGE_Y, 1, 0, 0xD400, 0x120);
        }
        break;
    }
}

void MemoryGame_DrawPageIndicator(MemoryGame *game)
{
    if (game->board.indicators.phase == 10) {
        MemoryGame_DrawAnimatedCell(game, DISPLAY_SUB, game->board.indicators.page.animation, MEMORY_ANIMATE,
                                    212, 160, 1, 0, 0xB000, 0x160);
    }
}

void MemoryGame_DrawAnimatedCell(MemoryGame *game, s32 display, NNSG2dCellAnimation *animation, s32 frame,
                                 s32 x, s32 y, s32 bucket, s32 priority, s32 tileOffset, s32 paletteOffset)
{
    fx32 position[2];

    position[0] = x * (1 << 12);
    position[1] = y * (1 << 12);
    if (frame != MEMORY_ANIMATE) {
        Display_SetCellFrame(animation, frame);
    }
    Display_DrawCell(display, animation->cell, position, 0, FALSE, NULL, bucket, priority,
                     tileOffset, paletteOffset, 0, FALSE);
    if (frame == MEMORY_ANIMATE) {
        Display_SetCellAnimationActive(animation, TRUE);
        NNS_G2dTickCellAnimation(animation, 1 << 12);
    }
}

void MemoryGame_DrawCell(MemoryGame *game, s32 display, NNSG2dCellAnimation *animation, s32 frame,
                         s32 x, s32 y, s32 bucket, s32 priority, s32 tileOffset, s32 paletteOffset,
                         s32 affineIndex)
{
    fx32 position[2];
    MtxFx22 *matrix;

    func_0203c30c(&gMemoryCellMatrix);
    position[0] = x * (1 << 12);
    position[1] = y * (1 << 12);
    if (frame != MEMORY_ANIMATE) {
        Display_SetCellFrame(animation, frame);
    }
    matrix = &gMemoryCellMatrix;
    if (affineIndex == -1) {
        matrix = NULL;
    }
    Display_DrawCellAnimation(display, animation, position, affineIndex, FALSE, matrix,
                              bucket, priority, tileOffset, paletteOffset, 0, FALSE);
    if (frame == MEMORY_ANIMATE) {
        Display_SetCellAnimationActive(animation, TRUE);
        NNS_G2dTickCellAnimation(animation, 1 << 12);
    }
}
