#ifndef OV029_RACE_H
#define OV029_RACE_H

#include "fx.h"

typedef struct {
    /* 0x00 */ s32 unk_00;
    /* 0x04 */ s32 boostUses;
    /* 0x08 */ s32 effectEnabled;
    /* 0x0C */ s32 effectTimer;
    /* 0x10 */ s32 life;
    /* 0x14 */ s32 unk_14;
    /* 0x18 */ s32 unk_18;
    /* 0x1C */ s32 effectType;
    /* 0x20 */ u8 unk_20[0xC];
    /* 0x2C */ s32 reduceSteeringOnBoost;
    /* 0x30 */ u8 unk_30[0xC];
    /* 0x3C */ u32 unk_3C : 8;
    /* 0x3C */ u32 tagCourseValue : 1;
    /* 0x3C */ u32 multiplyPickups : 1;
    /* 0x40 */ u8 unk_40[0x8C - 0x40];
} RaceDriverSettings;

typedef struct {
    /* 0x00 */ u32 course;
    /* 0x04 */ s32 mode;
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ s32 lapLimit;
    /* 0x10 */ u64 elapsed;
    /* 0x18 */ u64 timeLimit;
    /* 0x20 */ u8 unk_20[0x78 - 0x20];
    /* 0x78 */ s32 lineup;
    /* 0x7C */ RaceDriverSettings drivers[4];
    /* 0x2AC */ u32 courseValue;
    /* 0x2B0 */ u32 objectPattern; // Course 5 timing and weighted object tables (0..2).
} RaceSettings;

// Size copied between overlays, excluding any trailing alignment padding.
#define RACE_SETTINGS_SIZE 0x2B4

typedef struct {
    /* 0x00 */ u8 unk_00[8];
    /* 0x08 */ const void *end;
} RaceRoad;

typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ VecFx32 position;
    /* 0x30 */ MtxFx33 rotation;
} RaceContactTransform;

typedef struct {
    /* 0x00 */ void *model;
    /* 0x04 */ u8 unk_04[0x2C - 4];
    /* 0x2C */ RaceContactTransform *contact;
    /* 0x30 */ u8 unk_30[0x10];
} RaceDriverDisplay;

typedef struct {
    /* 0x000 */ s32 type;
    /* 0x004 */ u8 unk_004[0x18 - 4];
    /* 0x018 */ MtxFx33 rotation;
    /* 0x03C */ u8 unk_03C[0x48 - 0x3C];
    /* 0x048 */ union {
        fx32 radius;
        VecFx32 vertex;
    } shape;
    /* 0x054 */ u8 unk_054[0x170 - 0x54];
    /* 0x170 */ s32 groupState; // Types 11..15. Other types can store vertices here.
    /* 0x174 */ u8 unk_174[0x1E8 - 0x174];
    /* 0x1E8 */ s32 signedState; // Types 16 and 17.
    /* 0x1EC */ u8 unk_1EC[0x3D0 - 0x1EC];
    /* 0x3D0 */ void *model;
    /* 0x3D4 */ u8 unk_3D4[0x3E0 - 0x3D4];
} RaceObject;

typedef union {
    u32 raw;
    struct {
        u32 boostReady : 1;
        u32 active : 1;
        u32 crash : 2;
        u32 unk_4 : 2;
        u32 braking : 1;
        u32 finished : 1;
        u32 unk_8 : 1;
        u32 unk_9 : 2;
    } bits;
} RaceDriverFlags;

// Known fields of a driver. The impact handlers share this state with the finish check.
typedef struct {
    /* 0x000 */ s32 roadIndex;
    /* 0x004 */ RaceRoad *road;
    /* 0x008 */ u8 unk_008[0xBC - 8];
    /* 0x0BC */ VecFx32 position;
    /* 0x0C8 */ VecFx32 contact;
    /* 0x0D4 */ VecFx32 secondPoint;
    /* 0x0E0 */ u8 unk_0E0[0x104 - 0xE0];
    /* 0x104 */ VecFx32 direction;
    /* 0x110 */ u8 unk_110[0x17C - 0x110];
    /* 0x17C */ MtxFx33 rotation;
    /* 0x1A0 */ u8 unk_1A0[0x1C0 - 0x1A0];
    /* 0x1C0 */ s32 speed;
    /* 0x1C4 */ s32 previousSpeed;
    /* 0x1C8 */ s32 steering;
    /* 0x1CC */ u8 unk_1CC[0x200 - 0x1CC];
    /* 0x200 */ fx32 dragCoefficient;
    /* 0x204 */ fx32 brakeStep;
    /* 0x208 */ u8 unk_208[0x214 - 0x208];
    /* 0x214 */ fx32 boostAccelerationMultiplier;
    /* 0x218 */ fx32 boostSpeedLimit;
    /* 0x21C */ u8 unk_21C[0x500 - 0x21C];
    /* 0x500 */ s32 contactOffset;
    /* 0x504 */ s32 secondOffset;
    /* 0x508 */ u8 unk_508[0x51C - 0x508];
    /* 0x51C */ u16 keys;
    /* 0x51E */ u8 unk_51E[2];
    /* 0x520 */ s32 boostUses;
    /* 0x524 */ s32 boostsUsed;
    /* 0x528 */ s32 boostTimer;
    /* 0x52C */ s32 reduceSteeringOnBoost;
    /* 0x530 */ s32 maxEffectTimer;
    /* 0x534 */ s32 effectTimer;
    /* 0x538 */ s32 effectType;
    /* 0x53C */ s32 maxLife;
    /* 0x540 */ s32 life;
    /* 0x544 */ s32 laps;
    /* 0x548 */ u8 unk_548[4];
    /* 0x54C */ s32 startBoost;
    /* 0x550 */ s32 unk_550;
    /* 0x554 */ s32 unk_554;
    /* 0x558 */ s32 unk_558;
    /* 0x55C */ s32 finishPosition;
    /* 0x560 */ u32 unk_560 : 2;
    /* 0x560 */ u32 turboJet : 3;
    /* 0x560 */ u32 speedFactorIndex : 3;
    /* 0x560 */ u32 unk_560_8 : 6;
    /* 0x560 */ u32 rapidChip : 2;
    /* 0x564 */ u8 unk_564[4];
    /* 0x568 */ s32 phase3Updates;
    /* 0x56C */ RaceDriverFlags flags;
    /* 0x570 */ s32 unk_570;
    /* 0x574 */ s32 unk_574;
    /* 0x578 */ s32 driverIndex;
    /* 0x57C */ s32 unk_57C;
    /* 0x580 */ s32 unk_580;
    /* 0x584 */ s32 unk_584;
    /* 0x588 */ u8 unk_588[0x660 - 0x588];
    /* 0x660 */ u32 chosenBranches;
    /* 0x664 */ u8 unk_664[0x70C - 0x664];
    /* 0x70C */ s32 impactCooldown;
    /* 0x710 */ s32 unk_710;
    /* 0x714 */ s32 contactTimer;
    /* 0x718 */ s32 type8Timer;
    /* 0x71C */ VecFx32 type8Position;
    /* 0x728 */ MtxFx33 type8Rotation;
    /* 0x74C */ union {
        u32 raw;
        struct {
            u32 slowSurface : 1;
            u32 unk_1 : 4;
            u32 type9 : 1;
        } bits;
    } contacts;
    /* 0x750 */ u8 unk_750[4];
    /* 0x754 */ s32 type6Timer;
    /* 0x758 */ s32 contactBoostTimer;
    /* 0x75C */ u8 unk_75C[4];
    /* 0x760 */ u32 crashReported : 1;
    /* 0x764 */ u32 events;
    /* 0x768 */ u32 unk_768;
    /* 0x76C */ u32 previousContacts;
    /* 0x770 */ u32 currentContacts;
    /* 0x774 */ u32 contactUpdates[6];
} RaceDriver;

typedef struct {
    /* 0x0000 */ RaceSettings *settings;
    /* 0x0004 */ u32 object1Count;
    /* 0x0008 */ u32 object0Count;
    /* 0x000C */ u32 pickupValue;
    /* 0x0010 */ u32 pickupCount;
    /* 0x0014 */ s32 startUpdates;
    /* 0x0018 */ u32 unk_0018;
    /* 0x001C */ u8 unk_001C[0x4C - 0x1C];
    /* 0x004C */ s32 driverCount;
    /* 0x0050 */ u8 unk_0050[8];
    /* 0x0058 */ s32 result;
    /* 0x005C */ s32 unk_005C;
    /* 0x0060 */ s32 sceneCue;
    /* 0x0064 */ u64 lapTicks[3];
    /* 0x007C */ u8 unk_007C[0x110 - 0x7C];
    /* 0x0110 */ s32 status;
    /* 0x0114 */ u8 unk_0114[0x178 - 0x114];
    /* 0x0178 */ RaceDriver *drivers[4];
    /* 0x0188 */ u8 unk_0188[8];
    /* 0x0190 */ RaceDriverDisplay display[4];
    /* 0x0290 */ u8 unk_0290[0x736C - 0x290];
    /* 0x736C */ s32 positions[2];
    /* 0x7374 */ u8 unk_7374[0x7424 - 0x7374];
    /* 0x7424 */ s32 objectCount;
    /* 0x7428 */ RaceObject objects[];
} RaceContext;

typedef struct {
    /* 0x00 */ u32 course;
    /* 0x04 */ s32 mode;
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ s32 status;
    /* 0x10 */ s32 life;
    /* 0x14 */ s32 effectTimer;
    /* 0x18 */ s32 boostUses;
    /* 0x1C */ s32 boostsUsed;
    /* 0x20 */ s32 unk_20;
    /* 0x24 */ u32 elapsed;
    /* 0x28 */ u32 timeLimit;
    /* 0x2C */ s32 unk_2C;
    /* 0x30 */ u32 courseValue;
    /* 0x34 */ u32 objectPattern;
    /* 0x38 */ u32 pickupValue;
    /* 0x3C */ u32 pickupCount;
    /* 0x40 */ u32 object1Count;
    /* 0x44 */ u32 object0Count;
    /* 0x48 */ u32 unk_48;
    /* 0x4C */ u32 cleared11To12 : 1;
    /* 0x4C */ u32 cleared13To15 : 1;
    /* 0x4C */ u32 cleared16To17 : 1;
    /* 0x50 */ s32 position;
    /* 0x54 */ s32 laps[3];
} RaceResult;

typedef struct {
    /* 0x00 */ u8 unk_00[0xC];
    /* 0x0C */ RaceContext *context;
    /* 0x10 */ void *unk_10;
    /* 0x14 */ RaceResult *result;
} RaceState;

typedef struct {
    /* 0x00 */ fx32 acceleration;
    /* 0x04 */ fx32 limit;
    /* 0x08 */ fx32 lateAcceleration;
    /* 0x0C */ fx32 lateLimit;
} RaceSpeedFactors;

extern const s32 gRaceContactEntryCosts[6];
extern const s32 gRaceContactRepeatCosts[6];
extern const u32 gRaceContactIntervals[6];
extern fx32 gRaceSteeringReturnFactors[7];
extern fx32 gRaceSteeringStepFactors[7];
extern fx32 gRaceSteeringLimitFactors[7];
extern RaceSpeedFactors gRaceSpeedFactors[5];
extern RaceState gRaceState;
extern s32 gRaceStartBoostLast[4];
extern u32 gRacePickupValues[3];
extern s32 gRaceBoostDurations[4];
extern s32 gRaceDriverCues[4];
extern s32 gRaceSpatialCues[7];
extern s32 gRaceCommonCues[8];
extern s32 gRaceEventCues[30];

void Race_UpdateOpponentKeys(RaceContext *context, s32 index);
void Race_ReadOpponentKeys(RaceContext *context, s32 index);
void Race_ReadPlayerKeys(RaceContext *context, s32 index);
void Race_InitDrivers(void);
void Race_ExportResult(void);
void Race_UpdateStartBoost(void *arg);
void Race_InitOpponents(void);
void Race_UpdateLifeGauge(void);
void Race_StartDriverCues(RaceState *state);
void Race_StopSceneCue(s32 fade);
void Race_StopSceneCueDefault(RaceState *state);
void Race_StopEffects(u32 keepCommon, u32 keepPlayer, s32 fade);
void Race_StopEffectsDefault(RaceState *state, u32 keepCommon, u32 keepPlayer);

#endif // OV029_RACE_H
