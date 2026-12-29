#pragma optimize_for_size off

#include "ov042/memory_game.h"
#include "save.h"

#define MEMORY_REWARD_MULTIPLIER 1
#define MEMORY_DOUBLE_FACTOR 2
#define MEMORY_DP_CAP 9999999

#if MEMORY_DOUBLE_FACTOR < 1 || MEMORY_DOUBLE_FACTOR > 9
#error "Choose a Present 2x Card factor from 1 to 9"
#endif

// Cards require a pair. The DP tile pays on its own, with the same multiplier.
BOOL MemoryGame_AwardPrizes(const MemoryGame *game)
{
    BOOL awarded = FALSE;
    s32 multiplier = (game->doubleReward == TRUE ? MEMORY_DOUBLE_FACTOR : 1) * MEMORY_REWARD_MULTIPLIER;
    s32 counts[4];
    s32 i;

    for (i = 0; i < 4; i++) {
        counts[i] = 0;
    }

    for (i = 0; i < MEMORY_TILE_COUNT; i++) {
        if (game->tiles[i].state == MEMORY_TILE_REVEALED) {
            switch (game->tiles[i].kind) {
            case MEMORY_FIRST_PRIZE:
                counts[0]++;
                break;
            case MEMORY_FIRST_PRIZE + 1:
                counts[1]++;
                break;
            case MEMORY_LAST_PRIZE:
                counts[2]++;
                break;
            case MEMORY_DP_TILE:
                counts[3]++;
                break;
            }
        }
    }

    for (i = 0; i < 4; i++) {
        switch (i) {
        case 0:
        case 1:
        case 2:
            if (counts[i] == 2) {
                Card_AddCopies(SAVE_PROFILE->memoryPrizes[i], multiplier);
                awarded = TRUE;
            }
            break;
        case 3:
            if (counts[i] == 1) {
                awarded = TRUE;
                SAVE_PROFILE->duelPoints += game->dpReward * multiplier;
                if ((s32)SAVE_PROFILE->duelPoints > MEMORY_DP_CAP) {
                    SAVE_PROFILE->duelPoints = MEMORY_DP_CAP;
                }
            }
            break;
        }
    }
    return awarded;
}
