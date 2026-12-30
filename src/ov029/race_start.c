#pragma optimize_for_size off

#include "ov029/race.h"
#include "save.h"
#include "touch.h"

extern s32 data_ov029_0217ded4;

// Let Rapid Chip riders hold A from the start, even in the story race.
#define RACE_EARLY_RAPID_START 0
#if RACE_EARLY_RAPID_START != 0 && RACE_EARLY_RAPID_START != 1
#error RACE_EARLY_RAPID_START must be 0 or 1
#endif

// Inclusive last countdown update for no Rapid Chip, then ranks I, II and III.
s32 gRaceStartBoostLast[4] = {221, 223, 224, 225};

void Race_UpdateStartBoost(void *arg)
{
    RaceDriver *driver = gRaceState.context->drivers[0];
    BOOL allowed = TRUE;

    if (data_ov029_0217ded4 == 5) {
        return;
    }
    if (Save_GetVariable(0x2788) && (gRaceState.context->settings->unk_08 & 1)) {
        allowed = FALSE;
    }

    gRaceState.context->startUpdates++;
    if (driver->startBoost < 0) {
        return;
    }
    if (driver->startBoost > 0) {
        if (!(driver->keys & KEY_A) || (driver->keys & KEY_B)) {
            driver->startBoost = -1;
        }
    } else if (driver->keys & KEY_A) {
        if (((allowed && gRaceState.context->startUpdates >= 219)
             || (RACE_EARLY_RAPID_START && driver->rapidChip))
            && gRaceState.context->startUpdates <= gRaceStartBoostLast[driver->rapidChip]) {
            driver->startBoost = 360;
        } else {
            driver->startBoost = -1;
        }
    }
}
