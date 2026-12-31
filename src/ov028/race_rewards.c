// Draw race reward cards in report order and terminate the output with -1.
#pragma optimize_for_size off

#include "ov028/race_rewards.h"
#include "msl_rand.h"

s32 gRacePrizeCounts[2];

void Race_DrawRewardCards(s32 tag, s32 pattern, s32 object1Count, s32 object0Count, s32 *out) {
    RacePrize *list = gRacePrizeLists[tag & 0x3FFF];
    BOOL bonus = (tag & 0x4000) != 0;
    s32 i;
    s32 exclusiveCutoff, localCutoff;

    for (i = 0; i < 2; i++) {
        gRacePrizeCounts[i] = 0;
    }
    for (i = 0; list[i].id >= 0; i++) {
        s32 group = list[i].group;

        if (gRacePrizeCounts[group] < 50) {
            gRacePrizePools[group][gRacePrizeCounts[group]] = list[i].id;
            gRacePrizeCounts[group]++;
        }
    }
    {
        // Cumulative cutoffs for each pattern. Both get a 30-point bonus with tag bit 14.
        s32 limits[] = {1, 8, 5, 15, 12, 30};

        exclusiveCutoff = limits[pattern * 2];
        localCutoff = limits[pattern * 2 + 1];
    }
    if (bonus) {
        exclusiveCutoff += 30;
        localCutoff += 30;
    }

    // Object 1 can draw from both local groups. Object 0 skips the exclusive group.
    for (; object1Count > 0; object1Count--) {
        s32 roll = rand() % 100;

        if (roll < exclusiveCutoff) {
            if (gRacePrizeCounts[0]) {
                *out++ = gRacePrizePools[0][rand() % gRacePrizeCounts[0]];
            }
        } else if (roll < localCutoff) {
            if (gRacePrizeCounts[1]) {
                *out++ = gRacePrizePools[1][rand() % gRacePrizeCounts[1]];
            }
        } else {
            *out++ = gRaceCommonPrizes[rand() % RACE_COMMON_PRIZES];
        }
    }
    for (; object0Count > 0; object0Count--) {
        if (rand() % 100 < localCutoff) {
            if (gRacePrizeCounts[1]) {
                *out++ = gRacePrizePools[1][rand() % gRacePrizeCounts[1]];
            }
        } else {
            *out++ = gRaceCommonPrizes[rand() % RACE_COMMON_PRIZES];
        }
    }
    *out = -1;
}
