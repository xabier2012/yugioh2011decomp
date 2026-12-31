#ifndef OV028_DUEL_RUNNER_H
#define OV028_DUEL_RUNNER_H

#include "types.h"

// Internal CP932 label and common attributes of a Duel Runner part.
typedef struct {
    /* 0x00 */ char name[21];
    /* 0x18 */ s32 unk_18;
    /* 0x1C */ u8 unk_1C;
    /* 0x20 */ s32 load; // Contribution for equipped parts in slots 1 through 6.
    /* 0x24 */ s32 unk_24;
    /* 0x28 */ s32 unk_28;
} DuelRunnerPart;

typedef struct {
    /* 0x00 */ DuelRunnerPart part;
    /* 0x2C */ s32 life;
    /* 0x30 */ float steeringStep;
    /* 0x34 */ float steeringReturn;
    /* 0x38 */ s32 steeringLimit;
    /* 0x3C */ s32 loadCapacity;
    /* 0x40 */ float dragDivisor;
    /* 0x44 */ float brakeStep;
    /* 0x48 */ s32 unk_48;
    /* 0x4C */ u8 flag;
} DuelRunnerFrame;

typedef struct {
    /* 0x00 */ DuelRunnerPart part;
    /* 0x2C */ s32 life;
    /* 0x30 */ s32 unk_30;
    /* 0x34 */ s32 unk_34;
    /* 0x38 */ s32 dragPercent;
    /* 0x3C */ s32 brakeHundredths; // Added for Feather I, II and III.
} DuelRunnerSidePart;

typedef struct {
    /* 0x00 */ DuelRunnerPart part;
    /* 0x2C */ s32 speedLimit;
} DuelRunnerEngine;

typedef struct {
    /* 0x00 */ s32 threshold;
    /* 0x04 */ float acceleration;
} DuelRunnerSpeedStep;

typedef struct {
    /* 0x00 */ DuelRunnerPart part;
    /* 0x2C */ DuelRunnerSpeedStep steps[4];
} DuelRunnerController;

typedef struct {
    /* 0x00 */ DuelRunnerPart part;
    /* 0x2C */ s32 uses;
    /* 0x30 */ s32 reduceSteering;
    /* 0x34 */ float accelerationMultiplier;
    /* 0x38 */ float speedLimit;
} DuelRunnerBooster;

typedef struct {
    /* 0x00 */ DuelRunnerPart part;
    /* 0x2C */ s32 accelerationPercent;
    /* 0x30 */ s32 maxSpeedPercent;
    /* 0x34 */ float steeringStep;
    /* 0x38 */ float steeringReturn;
    /* 0x3C */ s32 steeringLimit;
} DuelRunnerChip;

extern DuelRunnerChip gDuelRunnerChips[16];
extern DuelRunnerBooster gDuelRunnerBoosters[13];
extern DuelRunnerEngine gDuelRunnerEngines[8];
extern DuelRunnerController gDuelRunnerControllers[8];
extern DuelRunnerFrame gDuelRunnerFrames[17];
extern DuelRunnerSidePart gDuelRunnerSideParts[13];

s32 DuelRunner_GetEquippedPart(s32 slot);

#endif
