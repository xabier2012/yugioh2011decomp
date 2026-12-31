// The race report stores a course value in the low 14 bits of its tag.
#include "ov028/race_rewards.h"

RacePrize *gRacePrizeLists[5] = {
    gRacePrizeList0, gRacePrizeList1, gRacePrizeList2, gRacePrizeList3, gRacePrizeList4,
};
