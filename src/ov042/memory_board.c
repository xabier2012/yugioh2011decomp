#pragma optimize_for_size off

#include "ov042/memory_game.h"
#include "card_lists.h"

// The original literal points into gSaveProfile at +0x2800.
extern u16 data_0212686c[];

void MemoryTile_SetOwner(MemoryTile *tile, MemoryGame *game, s32 index);
void MemoryGame_DealTiles(MemoryGame *game);
void MemoryGame_GetTilePosition(s32 index, s32 *x, s32 *y);
void MemoryTile_Move(MemoryTile *tile, s32 x, s32 y, s32 toX, s32 toY, s32 ticks, s32 delay);
void func_ov042_02161204(MemoryGame *game);
void MemoryTile_LoadCard(MemoryTile *tile, s32 frame, s32 cid, s32 arg3, s32 arg4, s32 arg5);
void func_ov042_02160e48(MemoryGame *game);

BOOL MemoryGame_StartBoard(MemoryGame *game)
{
    s32 i;
    s32 x;
    s32 y;
    s32 delay;
    s32 cid;
    s32 slot;

    for (i = 0; i < MEMORY_TILE_COUNT; i++) {
        MemoryTile_SetOwner(&game->tiles[i], game, i);
        game->tiles[i].kind = i + 1;
        game->tiles[i].revealTicks = 0;
    }
    for (i = 0; i < 4; i++) {
        game->extraTiles[i].state = 0;
    }

    game->unk_01C = 0;
    game->surrender = 0;
    game->flips = 2;
    game->doubleReward = FALSE;
    game->unk_2EC = 0;
    MemoryGame_DealTiles(game);

    // A resumed board can have gaps. Only visible tiles add a delay.
    delay = 0;
    for (slot = 0; slot < MEMORY_TILE_COUNT; slot++) {
        if (game->tiles[slot].state != 0) {
            MemoryGame_GetTilePosition(slot, &x, &y);
            MemoryTile_Move(&game->tiles[slot], 128, -64, x, y, 15, delay);
            delay += 10;
        }
    }

    func_ov042_02161204(game);
    cid = data_0212686c[0xB4 / 2];
    MemoryTile_LoadCard(&game->prizes[0], Card_GetFrame(cid), cid, 0x7800, 0x1000, 3);
    cid = data_0212686c[0xB6 / 2];
    MemoryTile_LoadCard(&game->prizes[1], Card_GetFrame(cid), cid, 0x8000, 0x9000, 4);
    cid = data_0212686c[0xB8 / 2];
    MemoryTile_LoadCard(&game->prizes[2], Card_GetFrame(cid), cid, 0x8800, 0xA000, 5);
    func_ov042_02160e48(game);
    return TRUE;
}
