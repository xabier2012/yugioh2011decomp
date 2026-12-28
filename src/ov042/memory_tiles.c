#pragma optimize_for_size off

#include "ov042/memory_game.h"

extern int rand(void);

#define MEMORY_REVEAL_TICKS 180

__declspec(noinline) s32 MemoryGame_CountHidden(const MemoryGame *game, BOOL includeRevealed)
{
    s32 count = 0;
    s32 i;

    for (i = 0; i < MEMORY_TILE_COUNT; i++) {
        if (game->tiles[i].state == MEMORY_TILE_HIDDEN) {
            if (includeRevealed == TRUE) {
                count++;
            } else if (game->tiles[i].revealTicks == 0) {
                count++;
            }
        }
    }
    return count;
}

s32 MemoryGame_CountHiddenPrizes(const MemoryGame *game)
{
    s32 count = 0;
    s32 i;

    for (i = 0; i < MEMORY_TILE_COUNT; i++) {
        if (game->tiles[i].state == MEMORY_TILE_HIDDEN &&
            game->tiles[i].kind >= MEMORY_FIRST_PRIZE && game->tiles[i].kind <= MEMORY_LAST_PRIZE) {
            count++;
        }
    }
    return count;
}

s32 MemoryGame_CountUnmarkedPrizes(const MemoryGame *game)
{
    s32 count = 0;
    s32 i;

    for (i = 0; i < MEMORY_TILE_COUNT; i++) {
        if (game->tiles[i].marked == 0 &&
            game->tiles[i].kind >= MEMORY_FIRST_PRIZE && game->tiles[i].kind <= MEMORY_LAST_PRIZE) {
            count++;
        }
    }
    return count;
}

void MemoryGame_RevealRandom(MemoryGame *game, s32 count)
{
    s32 available = MemoryGame_CountHidden(game, FALSE);

    if (count > available) {
        count = available;
    }
    while (count != 0) {
        s32 i = rand() % MEMORY_TILE_COUNT;
        if (game->tiles[i].state == MEMORY_TILE_HIDDEN && game->tiles[i].revealTicks == 0) {
            count--;
            game->tiles[i].revealTicks = MEMORY_REVEAL_TICKS;
        }
    }
}
