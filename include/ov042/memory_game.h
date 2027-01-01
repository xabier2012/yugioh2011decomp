#ifndef OV042_MEMORY_GAME_H
#define OV042_MEMORY_GAME_H

#include "types.h"

#include <g2d.h>

#define MEMORY_TILE_COUNT 9
#define MEMORY_CURRENT_POSITION 10000
#define MEMORY_TILE_HIDDEN 1
#define MEMORY_TILE_REVEALED 4
#define MEMORY_SURRENDER_TILE 8
#define MEMORY_DP_TILE 13
#define MEMORY_FIRST_PRIZE 14
#define MEMORY_LAST_PRIZE 16

typedef struct MemoryGame MemoryGame;

typedef struct {
    /* 0x00 */ const NNSG2dAnimBankData *animBank;
    /* 0x04 */ const NNSG2dCellDataBank *cellBank;
    /* 0x08 */ NNSG2dCellAnimation *animation;
    /* 0x0C */ void *files[2];
} MemoryTileGraphics;

typedef struct {
    /* 0x00 */ s32 kind;
    /* 0x04 */ s32 state;
    /* 0x08 */ s32 marked;
    /* 0x0C */ s32 x;
    /* 0x10 */ s32 y;
    /* 0x14 */ u8 unk_14[4];
    /* 0x18 */ s32 revealTicks;
    /* 0x1C */ u8 unk_1C[4];
    /* 0x20 */ BOOL moving;
    /* 0x24 */ s32 moveDelay;
    /* 0x28 */ s32 startX;
    /* 0x2C */ s32 startY;
    /* 0x30 */ s32 targetX;
    /* 0x34 */ s32 targetY;
    /* 0x38 */ s32 moveDuration;
    /* 0x3C */ s32 moveTick;
    /* 0x40 */ MemoryGame *game;
    /* 0x44 */ s32 affineIndex;
    /* 0x48 */ BOOL moveCuePlayed;
    /* 0x4C */ NNSG2dCellAnimation animation;
} MemoryTile;

// Known prefix of the overlay work area.
struct MemoryGame {
    /* 0x000 */ u8 unk_000[0x1C];
    /* 0x01C */ s32 unk_01C;
    /* 0x020 */ s32 destination;
    /* 0x024 */ BOOL surrender;
    /* 0x028 */ s32 flips;
    /* 0x02C */ BOOL doubleReward;
    /* 0x030 */ u8 unk_030[0x2C4 - 0x30];
    /* 0x2C4 */ s32 dpReward;
    /* 0x2C8 */ u8 unk_2C8[4];
    /* 0x2CC */ s32 level;
    /* 0x2D0 */ u8 unk_2D0[0x2EC - 0x2D0];
    /* 0x2EC */ s32 unk_2EC;
    /* 0x2F0 */ u8 unk_2F0[4];
    /* 0x2F4 */ MemoryTileGraphics graphics[19];
    /* 0x470 */ MemoryTile tiles[MEMORY_TILE_COUNT];
    // Board setup treats this region as four extra tiles when clearing their states.
    /* 0xA34 */ union {
        MemoryTile extraTiles[4];
        struct {
            /* 0xA34 */ MemoryTileGraphics rewardBadge;
            /* 0xA48 */ MemoryTileGraphics page;
            /* 0xA5C */ s32 unk_A5C;
            /* 0xA60 */ s32 phase;
        } indicators;
    } board;
    /* 0xCC4 */ u8 unk_CC4[0xD68 - 0xCC4];
    /* 0xD68 */ MemoryTile prizes[3];
};

s32 MemoryGame_GetLevel(MemoryGame *game);
BOOL MemoryGame_StartBoard(MemoryGame *game);
void MemoryTile_SetOwner(MemoryTile *tile, MemoryGame *game, s32 index);
void MemoryTile_Move(MemoryTile *tile, s32 x, s32 y, s32 toX, s32 toY, s32 ticks, s32 delay);
void MemoryTile_InitAnimation(MemoryTile *tile, s32 sequence);
void MemoryTile_LoadFace(MemoryTile *tile);
void MemoryTile_Update(MemoryTile *tile);
void MemoryTile_UpdateMovement(MemoryTile *tile);
void MemoryTile_Draw(MemoryTile *tile);
void MemoryTile_DrawFace(MemoryTile *tile);
void MemoryTile_DrawHidden(MemoryTile *tile);
void MemoryTile_DrawFlip(MemoryTile *tile);
void MemoryGame_DrawCell(MemoryGame *game, s32 display, NNSG2dCellAnimation *animation, s32 frame,
                         s32 x, s32 y, s32 bucket, s32 priority, s32 tileOffset, s32 paletteOffset,
                         s32 affineIndex);
void MemoryGame_DrawRewardBadge(MemoryGame *game);
void MemoryGame_DrawPageIndicator(MemoryGame *game);
void MemoryGame_DrawAnimatedCell(MemoryGame *game, s32 display, NNSG2dCellAnimation *animation, s32 frame,
                                 s32 x, s32 y, s32 bucket, s32 priority, s32 tileOffset, s32 paletteOffset);
BOOL MemoryGame_AwardPrizes(const MemoryGame *game);
s32 MemoryGame_CountHidden(const MemoryGame *game, BOOL includeRevealed);
s32 MemoryGame_CountHiddenPrizes(const MemoryGame *game);
s32 MemoryGame_CountUnmarkedPrizes(const MemoryGame *game);
void MemoryGame_RevealRandom(MemoryGame *game, s32 count);

#endif
