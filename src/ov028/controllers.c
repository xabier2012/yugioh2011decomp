#include "ov028/duel_runner.h"

// One bit per controller ID. The empty slot (ID 0) never applies a bonus.
#define PICKUP_BONUS_CONTROLLERS (1u << 7)

// Slot 2 uses variant 6 to set the pickup multiplier flag. If disabled,
// KPC-DG uses variant 0 like KPC-200. The parts menu has its own table.
#define CONTROLLER_VARIANT(id, regular) ((PICKUP_BONUS_CONTROLLERS & (1u << (id))) ? 6 : (regular))

// Keep the four speed thresholds in their original order.
DuelRunnerController gDuelRunnerControllers[8] = {
    { // ID 0
        {"ＮＯＮＥ", 0, 0, 0, 0, 0},
        {
            {0, 0.0f},
            {0, 0.0f},
            {0, 0.0f},
            {0, 0.0f},
        },
    },
    { // ID 1
        {"ＫＰＣ－２００", 0, 1, 10, 2, CONTROLLER_VARIANT(1, 0)},
        {
            {3, 0.015f},
            {6, 0.008f},
            {9, 0.005f},
            {5, 0.002f},
        },
    },
    { // ID 2
        {"ＫＰＣ－２００ｘ", 400, 1, 15, 2, CONTROLLER_VARIANT(2, 1)},
        {
            {3, 0.025f},
            {6, 0.01f},
            {9, 0.005f},
            {5, 0.0025f},
        },
    },
    { // ID 3
        {"ＫＰＣ－４５０", 600, 2, 20, 2, CONTROLLER_VARIANT(3, 2)},
        {
            {3, 0.035f},
            {6, 0.015f},
            {9, 0.01f},
            {5, 0.003f},
        },
    },
    { // ID 4
        {"ＫＰＣ－４５０ｘ", 1000, 3, 25, 2, CONTROLLER_VARIANT(4, 3)},
        {
            {3, 0.035f},
            {6, 0.015f},
            {9, 0.015f},
            {5, 0.004f},
        },
    },
    { // ID 5
        {"ＫＰＣ－９００", 1500, 4, 30, 2, CONTROLLER_VARIANT(5, 4)},
        {
            {3, 0.05f},
            {6, 0.02f},
            {9, 0.015f},
            {5, 0.004f},
        },
    },
    { // ID 6
        {"ＫＰＣ－０００", 2500, 5, 10, 2, CONTROLLER_VARIANT(6, 5)},
        {
            {3, 0.06f},
            {6, 0.03f},
            {9, 0.02f},
            {5, 0.004f},
        },
    },
    { // ID 7
        {"ＫＰＣ－ＤＧ", 0, 5, 15, 2, CONTROLLER_VARIANT(7, 0)},
        {
            {3, 0.025f},
            {6, 0.01f},
            {9, 0.005f},
            {20, 0.0025f},
        },
    },
};
