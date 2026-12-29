#include "ov029/race.h"

// Each index list ends in -1. The loader stops at NULL for the bit 2 pointers.
typedef struct {
    /* 0x00 */ s32 boostRoads[10];
    /* 0x28 */ s32 flag1Roads[10];
    /* 0x50 */ RaceRoad *flag2Roads[10];
    /* 0x78 */ RaceRoad *unk_78[10];
    /* 0xA0 */ RaceRoad *unk_A0[10][5];
} RaceRoadEffects;

// Road descriptors in overlay 29 BSS, numbered like the road files.
extern RaceRoad gRaceRoad02;
extern RaceRoad gRaceRoad03;
extern RaceRoad gRaceRoad04;
extern RaceRoad gRaceRoad05;
extern RaceRoad gRaceRoad08;
extern RaceRoad gRaceRoad09;
extern RaceRoad gRaceRoad10;
extern RaceRoad gRaceRoad12;
extern RaceRoad gRaceRoad16;
extern RaceRoad gRaceRoad17;

RaceRoadEffects gRaceRoadEffects[8] = {
    {{-1}, {-1}}, // 0
    {{-1}, {-1}}, // 1
    {{-1}, {-1}}, // 2
    { // 3
        {1, 8, 15, -1},
        {12, 16, -1},
        {&gRaceRoad02, &gRaceRoad09, &gRaceRoad16},
        {&gRaceRoad03, &gRaceRoad10},
        {
            {&gRaceRoad03, &gRaceRoad04, &gRaceRoad05},
            {&gRaceRoad10, &gRaceRoad12},
            {&gRaceRoad16, &gRaceRoad17},
        },
    },
    { // 4
        {7, -1},
        {8, -1},
        {&gRaceRoad08},
        {0},
        {{&gRaceRoad08, &gRaceRoad09}},
    },
    {{-1}, {-1}}, // 5
    {{-1}, {-1}}, // 6
    {{-1}, {-1}}, // 7
};
