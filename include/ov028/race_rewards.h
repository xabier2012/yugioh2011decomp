#ifndef OV028_RACE_REWARDS_H
#define OV028_RACE_REWARDS_H

#include "types.h"

#define RACE_COMMON_PRIZES 150u

typedef struct {
    /* 0x00 */ s32 id;    // Card ID, negative at the end of the list.
    /* 0x04 */ s32 group; // 0 for object 1 only, 1 for either object.
} RacePrize;

extern RacePrize gRacePrizeList0[];
extern RacePrize gRacePrizeList1[];
extern RacePrize gRacePrizeList2[];
extern RacePrize gRacePrizeList3[];
extern RacePrize gRacePrizeList4[];
extern RacePrize *gRacePrizeLists[5];
extern s32 gRacePrizeCounts[2];
extern s32 gRacePrizePools[2][50];
extern s32 gRaceCommonPrizes[RACE_COMMON_PRIZES];

void Race_DrawRewardCards(s32 tag, s32 pattern, s32 object1Count, s32 object0Count, s32 *out);

#endif // OV028_RACE_REWARDS_H
