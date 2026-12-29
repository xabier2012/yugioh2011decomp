#ifndef OV029_RACE_H
#define OV029_RACE_H

#include "types.h"

typedef struct {
    /* 0x00 */ u32 course;
    /* 0x04 */ s32 mode;
    /* 0x08 */ u32 unk_08;
    /* 0x0C */ s32 lapLimit;
    /* 0x10 */ u64 elapsed;
    /* 0x18 */ u64 timeLimit;
} RaceSettings;

typedef struct {
    /* 0x00 */ u8 unk_00[8];
    /* 0x08 */ const void *end;
} RaceRoad;

typedef union {
    u32 raw;
    struct {
        u32 unk_0 : 1;
        u32 active : 1;
        u32 crash : 2;
        u32 unk_4 : 3;
        u32 finished : 1;
    } bits;
} RaceDriverFlags;

// Known fields of a driver. The impact handlers share this state with the finish check.
typedef struct {
    /* 0x000 */ s32 roadIndex;
    /* 0x004 */ RaceRoad *road;
    /* 0x008 */ u8 unk_008[0x1C0 - 8];
    /* 0x1C0 */ s32 speed;
    /* 0x1C4 */ s32 previousSpeed;
    /* 0x1C8 */ s32 steering;
    /* 0x1CC */ u8 unk_1CC[0x534 - 0x1CC];
    /* 0x534 */ s32 effectTimer;
    /* 0x538 */ s32 effectType;
    /* 0x53C */ s32 unk_53C;
    /* 0x540 */ s32 life;
    /* 0x544 */ s32 laps;
    /* 0x548 */ u8 unk_548[8];
    /* 0x550 */ s32 unk_550;
    /* 0x554 */ s32 unk_554;
    /* 0x558 */ s32 unk_558;
    /* 0x55C */ s32 finishPosition;
    /* 0x560 */ u8 unk_560[0x56C - 0x560];
    /* 0x56C */ RaceDriverFlags flags;
    /* 0x570 */ u8 unk_570[0x70C - 0x570];
    /* 0x70C */ s32 impactCooldown;
    /* 0x710 */ u8 unk_710[0x74C - 0x710];
    /* 0x74C */ u32 contacts;
    /* 0x750 */ u8 unk_750[0x760 - 0x750];
    /* 0x760 */ u32 crashReported : 1;
    /* 0x764 */ u32 events;
} RaceDriver;

typedef struct {
    /* 0x0000 */ RaceSettings *settings;
    /* 0x0004 */ u8 unk_0004[0x58 - 4];
    /* 0x0058 */ s32 result;
    /* 0x005C */ u8 unk_005C[0x178 - 0x5C];
    /* 0x0178 */ RaceDriver *drivers[2];
    /* 0x0180 */ u8 unk_0180[0x736C - 0x180];
    /* 0x736C */ s32 positions[2];
} RaceContext;

typedef struct {
    /* 0x00 */ u8 unk_00[0xC];
    /* 0x0C */ RaceContext *context;
} RaceState;

extern RaceState gRaceState;

#endif // OV029_RACE_H
