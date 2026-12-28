#pragma optimize_for_size off

#include "game_startup.h"
#include "ov042/memory_game.h"

#define MEMORY_RESULTS_PER_LEVEL 5
#define MEMORY_MAX_LEVEL 4

// Board generation uses the zero-based level. The display draws one more star.
s32 MemoryGame_GetLevel(MemoryGame *game)
{
    s32 level;

    if (game->level != -1) {
        return game->level;
    }

    level = DuelRecords_GetCurrentResult() / MEMORY_RESULTS_PER_LEVEL;
    if (level > MEMORY_MAX_LEVEL) {
        level = MEMORY_MAX_LEVEL;
    }
    game->level = level;
    return level;
}
