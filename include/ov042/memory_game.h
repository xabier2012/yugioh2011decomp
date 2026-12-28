#ifndef OV042_MEMORY_GAME_H
#define OV042_MEMORY_GAME_H

#include "types.h"

#define MEMORY_TILE_COUNT 9
#define MEMORY_TILE_HIDDEN 1
#define MEMORY_TILE_REVEALED 4
#define MEMORY_SURRENDER_TILE 8
#define MEMORY_DP_TILE 13
#define MEMORY_FIRST_PRIZE 14
#define MEMORY_LAST_PRIZE 16

typedef struct {
    /* 0x00 */ s32 kind;
    /* 0x04 */ s32 state;
    /* 0x08 */ s32 marked;
    /* 0x0C */ u8 unk_0C[0x18 - 0x0C];
    /* 0x18 */ s32 revealTicks;
    /* 0x1C */ u8 unk_1C[0xA4 - 0x1C];
} MemoryTile;

// Known prefix of the overlay work area.
typedef struct {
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
    /* 0x2F0 */ u8 unk_2F0[0x470 - 0x2F0];
    /* 0x470 */ MemoryTile tiles[MEMORY_TILE_COUNT];
    /* 0xA34 */ MemoryTile extraTiles[4];
    /* 0xCC4 */ u8 unk_CC4[0xD68 - 0xCC4];
    /* 0xD68 */ MemoryTile prizes[3];
} MemoryGame;

s32 MemoryGame_GetLevel(MemoryGame *game);
BOOL MemoryGame_StartBoard(MemoryGame *game);
void MemoryTile_LoadFace(MemoryTile *tile);
BOOL MemoryGame_AwardPrizes(const MemoryGame *game);
s32 MemoryGame_CountHidden(const MemoryGame *game, BOOL includeRevealed);
s32 MemoryGame_CountHiddenPrizes(const MemoryGame *game);
s32 MemoryGame_CountUnmarkedPrizes(const MemoryGame *game);
void MemoryGame_RevealRandom(MemoryGame *game, s32 count);

#endif
