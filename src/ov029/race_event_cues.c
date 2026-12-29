#include "ov029/race.h"

// Indexed by the player's event bits and by keepPlayer in Race_StopEffects.
// Slots 4 to 7 select low speed, damage, crash and driver contact respectively.
// The two pairs of 352 and 353 are separate events. Keep both pairs in order.
s32 gRaceEventCues[30] = {
    322, 323, 324, 318, 326, 327, 328, 329, 330, 331,
    344, 333, 334, 429, 340, 341, 342, 348, 349, 350,
    351, 352, 353, 352, 353, 354, 355, 360, 356, 365,
};
