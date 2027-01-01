#pragma optimize_for_size off

#include "string.h"
#include "variables.h"
#include "ov029/race_finish.h"
#include "ov029/race.h"

// KPC-DG sets the bonus bit. Apply it once, after accumulating all pickups.
#define RACE_PICKUP_MULTIPLIER 3

// Skip the separate results payment on an ordinary course 5 story win.
#define RACE_DIRECT_COURSE_5_RETURN 0
#define RACE_SHOW_RESULTS (1 << 0)
#define RACE_FAILED (1 << 1)
#define COURSE_TAG 0x4000
#define TICKS_TO_MS(ticks) ((ticks) * 64000 / 33514)

void Race_ExportResult(void) {
    u32 *flags;
    RaceContext *race;
    RaceResult *report;

    gRaceState.result = (RaceResult *)data_020b6d90;
    memset(gRaceState.result, 0, sizeof(RaceResult));
    gRaceState.result->course = gRaceState.context->settings->course;
    gRaceState.result->mode = gRaceState.context->settings->mode;
    gRaceState.result->unk_08 = gRaceState.context->settings->unk_08;
    gRaceState.result->status = gRaceState.context->status;
    gRaceState.result->life = gRaceState.context->drivers[0]->life;
    gRaceState.result->effectTimer = gRaceState.context->drivers[0]->effectTimer;
    gRaceState.result->boostUses = gRaceState.context->drivers[0]->boostUses;
    gRaceState.result->unk_20 = gRaceState.context->drivers[0]->unk_550;
    gRaceState.result->boostsUsed = gRaceState.context->drivers[0]->boostsUsed;
    gRaceState.result->elapsed = TICKS_TO_MS(gRaceState.context->settings->elapsed);
    gRaceState.result->timeLimit = TICKS_TO_MS(gRaceState.context->settings->timeLimit);
    gRaceState.result->unk_2C = gRaceState.context->unk_005C;
    gRaceState.result->courseValue = gRaceState.context->settings->courseValue;
    gRaceState.result->objectPattern = gRaceState.context->settings->objectPattern;
    gRaceState.result->object1Count = gRaceState.context->object1Count;
    gRaceState.result->object0Count = gRaceState.context->object0Count;
    gRaceState.result->unk_48 = gRaceState.context->unk_0018;

    if (gRaceState.context->settings->drivers[0].multiplyPickups) {
        gRaceState.context->pickupValue *= RACE_PICKUP_MULTIPLIER;
    }
    gRaceState.result->pickupValue = gRaceState.context->pickupValue;
    gRaceState.result->pickupCount = gRaceState.context->pickupCount;
    if (gRaceState.context->settings->drivers[0].tagCourseValue) {
        gRaceState.result->courseValue |= COURSE_TAG;
    }

    // A group counts as cleared only if at least one member was present.
    {
        s32 i;
        RaceObject *obj;
        s32 count11To12;
        s32 count13To15;

        obj = gRaceState.context->objects;
        gRaceState.result->cleared11To12 = 1;
        gRaceState.result->cleared13To15 = 1;
        count11To12 = 0;
        count13To15 = 0;
        for (i = 0; i < gRaceState.context->objectCount; i++, obj++) {
            if (obj->type >= 11 && obj->type <= 12) {
                if (obj->groupState) {
                    gRaceState.result->cleared11To12 = 0;
                }
                count11To12++;
            } else if (obj->type >= 13 && obj->type <= 15) {
                if (obj->groupState) {
                    gRaceState.result->cleared13To15 = 0;
                }
                count13To15++;
            }
        }
        if (!count11To12) {
            gRaceState.result->cleared11To12 = 0;
        }
        if (!count13To15) {
            gRaceState.result->cleared13To15 = 0;
        }
    }
    {
        s32 j;
        RaceObject *item;
        s32 count16To17;

        item = gRaceState.context->objects;
        gRaceState.result->cleared16To17 = 1;
        count16To17 = 0;
        for (j = 0; j < gRaceState.context->objectCount; j++, item++) {
            if (item->type >= 16 && item->type <= 17) {
                count16To17++;
                if (item->signedState >= 0) {
                    gRaceState.result->cleared16To17 = 0;
                }
            }
        }
        if (!count16To17) {
            gRaceState.result->cleared16To17 = 0;
        }
    }

    flags = &data_020b9140;
    report = gRaceState.result;
    *flags |= RACE_FAILED;
    gGameState.raceObject0Count = report->object0Count;
    gGameState.raceObject1Count = report->object1Count;
    data_020b908c.effects.racePickupValue = report->pickupValue;
    data_020b908c.effects.raceCourseValue = report->courseValue;
    data_020b908c.effects.raceObjectPattern = report->objectPattern;

    if (report->status == 6 || (gRaceState.context->result == RACE_CLEAR && report->life != 0)) {
        report->position = 0;
        *flags &= ~RACE_FAILED;
    }

    race = gRaceState.context;
    if (race->settings->mode == 6 && race->positions[0] == 0) {
        *flags &= ~RACE_FAILED;
    }
    if (race->settings->mode == 3 && race->positions[0] != 0) {
        *flags |= RACE_FAILED;
    }

#if RACE_DIRECT_COURSE_5_RETURN
    if (data_020b908c.effects.postDuelMode == 1 && report->course == 5 && report->mode == 5 &&
        report->status == 0 && !(*flags & RACE_FAILED)) {
        *flags &= ~RACE_SHOW_RESULTS;
    }
#endif

    switch (race->settings->mode) {
    case 0:
    case 1:
    case 4:
    case 5:
        break;
    case 2:
    case 3:
    case 6: {
        s32 lap;
        s32 previous = 0;

        gRaceState.result->position = race->positions[0];
        for (lap = 0; lap < 3; lap++) {
            s32 current = TICKS_TO_MS(gRaceState.context->lapTicks[lap]);
            if (current <= previous) {
                break;
            }
            gRaceState.result->laps[lap] = current - previous;
            previous = current;
        }
        break;
    }
    }
}
