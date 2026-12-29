#include "ov028/duel_runner.h"

// Slot 1. The speed limit applies before load penalties.
DuelRunnerEngine gDuelRunnerEngines[8] = {
    { // ID 0
        {"ＮＯＮＥ", 0, 0, 0, 0, 0},
        0, // speed limit
    },
    { // ID 1
        {"ＤＷＥ－Ｌ１００", 0, 1, 60, 3, 0},
        10, // speed limit
    },
    { // ID 2
        {"ＤＷＥ－１０００", 400, 1, 70, 3, 1},
        12, // speed limit
    },
    { // ID 3
        {"ＤＷＥ－２０００", 600, 2, 80, 3, 2},
        14, // speed limit
    },
    { // ID 4
        {"ＤＷＥー３０００", 1000, 3, 90, 3, 3},
        16, // speed limit
    },
    { // ID 5
        {"ＤＷＥ－４０００", 1500, 4, 100, 3, 4},
        18, // speed limit
    },
    { // ID 6
        {"ＤＷＥーＸ", 2500, 5, 60, 3, 5},
        20, // speed limit
    },
    { // ID 7
        {"ＤＷＥ－ＣＧ", 0, 5, 70, 3, 6},
        12, // speed limit
    },
};
