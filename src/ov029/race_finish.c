#pragma optimize_for_size off

#include "ov029/race_finish.h"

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

typedef struct {
    /* 0x000 */ s32 roadIndex;
    /* 0x004 */ RaceRoad *road;
    /* 0x008 */ u8 unk_008[0x540 - 8];
    /* 0x540 */ s32 life;
    /* 0x544 */ s32 laps;
    /* 0x548 */ u8 unk_548[0x55C - 0x548];
    /* 0x55C */ s32 finishPosition;
    /* 0x560 */ u8 unk_560[0x56C - 0x560];
    /* 0x56C */ u32 flags;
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

enum {
    RACE_CLEAR = -1,
    RACE_CRASH = 60,
    RACE_TIMEOUT,
    RACE_RESULT_62,
    RACE_RESULT_63,
    DRIVER_FINISHED = 0x80,
};

// Repeated inline in the original, including the loads after each store.
#define FINISH_BOTH() \
    do { \
        gRaceState.context->drivers[0]->flags |= DRIVER_FINISHED; \
        gRaceState.context->drivers[0]->finishPosition = gRaceState.context->positions[0]; \
        gRaceState.context->drivers[1]->flags |= DRIVER_FINISHED; \
        gRaceState.context->drivers[1]->finishPosition = gRaceState.context->positions[1]; \
    } while (0)

BOOL Race_CheckFinish(void) {
    BOOL finished = FALSE;

    if (gRaceState.context->drivers[0]->life == 0) {
        gRaceState.context->result = RACE_CRASH;
        if (gRaceState.context->settings->mode == 6) {
            gRaceState.context->result = RACE_CLEAR;
        }
        return TRUE;
    }

    switch (gRaceState.context->settings->mode) {
    case 0:
        if (gRaceState.context->settings->elapsed >= gRaceState.context->settings->timeLimit) {
            RaceContext *race = gRaceState.context;

            gRaceState.context->settings->elapsed = gRaceState.context->settings->timeLimit;
            race->drivers[0]->flags |= DRIVER_FINISHED;
            gRaceState.context->result = RACE_TIMEOUT;
            finished = TRUE;
        } else if (gRaceState.context->drivers[0]->laps > 0 || gRaceState.context->drivers[0]->road->end) {
            gRaceState.context->drivers[0]->flags |= DRIVER_FINISHED;
            gRaceState.context->result = RACE_CLEAR;
            finished = TRUE;
        }
        break;
    case 1:
        if (gRaceState.context->positions[0] > gRaceState.context->positions[1]) {
            gRaceState.context->result = RACE_RESULT_62;
            FINISH_BOTH();
            finished = TRUE;
        } else if (gRaceState.context->drivers[0]->road->end) {
            gRaceState.context->result = RACE_CLEAR;
            FINISH_BOTH();
            finished = TRUE;
        }
        break;
    case 2:
        if (gRaceState.context->drivers[0]->laps > gRaceState.context->settings->lapLimit) {
            gRaceState.context->result = RACE_CLEAR;
            finished = TRUE;
        }
        break;
    case 3:
        if (gRaceState.context->drivers[0]->laps > gRaceState.context->settings->lapLimit
            || gRaceState.context->drivers[1]->laps > gRaceState.context->settings->lapLimit) {
            gRaceState.context->result = RACE_CLEAR;
            finished = TRUE;
        }
        break;
    case 4:
        if (gRaceState.context->positions[0] < gRaceState.context->positions[1]) {
            gRaceState.context->result = RACE_CLEAR;
            FINISH_BOTH();
            finished = TRUE;
        } else if (gRaceState.context->drivers[1]->road->end) {
            gRaceState.context->result = RACE_RESULT_63;
            FINISH_BOTH();
            finished = TRUE;
        }
        break;
    case 5:
        if (gRaceState.context->settings->elapsed >= gRaceState.context->settings->timeLimit) {
            RaceContext *race = gRaceState.context;

            gRaceState.context->settings->elapsed = gRaceState.context->settings->timeLimit;
            race->drivers[0]->flags |= DRIVER_FINISHED;
            gRaceState.context->result = RACE_CLEAR;
            finished = TRUE;
        }
        break;
    case 6:
        if (gRaceState.context->drivers[0]->road->end || gRaceState.context->drivers[1]->road->end) {
            gRaceState.context->result = RACE_CLEAR;
            FINISH_BOTH();
            finished = TRUE;
        }
        break;
    }
    return finished;
}

#pragma optimize_for_size reset
