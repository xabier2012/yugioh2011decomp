#pragma optimize_for_size off

#include "ov029/race.h"
#include "ov029/race_finish.h"

// A positive threshold lets a course 1 time trial end in a win at expiry.
#define RACE_COURSE_1_SURVIVAL_LIFE 0

enum {
    DRIVER_FINISHED = 0x80,
};

// Repeated inline in the original, including the loads after each store.
#define FINISH_BOTH() \
    do { \
        gRaceState.context->drivers[0]->flags.raw |= DRIVER_FINISHED; \
        gRaceState.context->drivers[0]->finishPosition = gRaceState.context->positions[0]; \
        gRaceState.context->drivers[1]->flags.raw |= DRIVER_FINISHED; \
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
            race->drivers[0]->flags.raw |= DRIVER_FINISHED;
            gRaceState.context->result = RACE_TIMEOUT;
#if RACE_COURSE_1_SURVIVAL_LIFE > 0
            if (race->settings->course == 1 && race->drivers[0]->life >= RACE_COURSE_1_SURVIVAL_LIFE) {
                race->result = RACE_CLEAR;
            }
#endif
            finished = TRUE;
        } else if (gRaceState.context->drivers[0]->laps > 0 || gRaceState.context->drivers[0]->road->end) {
            gRaceState.context->drivers[0]->flags.raw |= DRIVER_FINISHED;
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
            race->drivers[0]->flags.raw |= DRIVER_FINISHED;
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
