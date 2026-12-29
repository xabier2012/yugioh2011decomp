#include "ov029/race.h"

// Q12 acceleration and speed limit pairs before and from the 600 threshold.
RaceSpeedFactors gRaceSpeedFactors[5] = {
    {4096, 4096, 4096, 4096},
    {6144, 4710, 3686, 3686},
    {6554, 4915, 3686, 3686},
    {6963, 5120, 3686, 3686},
    {7373, 5325, 3686, 3686},
};
