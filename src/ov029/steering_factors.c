#include "ov029/race.h"

// Q12 multipliers indexed by course number. Keep the leading entry at index 0.
// With file IPA the first two arrays are emitted in reverse order.
fx32 gRaceSteeringStepFactors[7] = {4096, 4096, 4096, 4096, 4096, 6144, 4096};
fx32 gRaceSteeringReturnFactors[7] = {4096, 4096, 4096, 4096, 4096, 6144, 4096};
fx32 gRaceSteeringLimitFactors[7] = {4096, 4096, 4096, 4096, 4096, 1966, 4096};
