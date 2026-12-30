#include "ov029/race.h"

// Each active contact counts updates separately. Slot 0 covers slow roads and patches.
const s32 gRaceContactRepeatCosts[6] = {2, 3, 3, 0, 0, 4};
const u32 gRaceContactIntervals[6] = {30, 30, 30, 30, 30, 9};
