// Initialize the riders and the extra state used by computer-controlled drivers.
#pragma optimize_for_size off

#include <mi.h>

#include "ov029/race.h"

void func_ov029_021729bc(RaceDriver *driver);

// Zero keeps the life supplied by the player's equipment.
#define RACE_COURSE1_START_LIFE 0
#define RACE_MAX_LIFE           170

#if RACE_COURSE1_START_LIFE < 0 || RACE_COURSE1_START_LIFE > RACE_MAX_LIFE
#error RACE_COURSE1_START_LIFE must be between 0 and 170
#endif

void Race_InitDrivers(void)
{
    s32 i;

    for (i = 0; i < gRaceState.context->driverCount; i++) {
        MI_CpuFill8(gRaceState.context->drivers[i], 0, sizeof(RaceDriver));
        gRaceState.context->drivers[i]->boostUses = gRaceState.context->settings->drivers[i].boostUses;
        gRaceState.context->drivers[i]->reduceSteeringOnBoost =
            gRaceState.context->settings->drivers[i].reduceSteeringOnBoost;
        gRaceState.context->drivers[i]->unk_550 = gRaceState.context->settings->drivers[i].effectEnabled;
        gRaceState.context->drivers[i]->maxEffectTimer = 100;
        gRaceState.context->drivers[i]->effectTimer = gRaceState.context->settings->drivers[i].effectTimer;
        gRaceState.context->drivers[i]->effectType = gRaceState.context->settings->drivers[i].effectType;
        gRaceState.context->drivers[i]->maxLife = RACE_MAX_LIFE;
        gRaceState.context->drivers[i]->life = gRaceState.context->settings->drivers[i].life;
#if RACE_COURSE1_START_LIFE
        if (i == 0 && gRaceState.context->driverCount == 1 && gRaceState.context->settings->course == 1
            && gRaceState.context->settings->mode == 0 && gRaceState.context->settings->lineup == 0) {
            gRaceState.context->drivers[i]->life = RACE_COURSE1_START_LIFE;
        }
#endif
        gRaceState.context->drivers[i]->boostTimer = 0;
        gRaceState.context->drivers[i]->impactCooldown = 0;
        gRaceState.context->drivers[i]->flags.raw = 0;
        gRaceState.context->drivers[i]->flags.bits.boostReady = gRaceState.context->drivers[i]->boostUses != 0;
        gRaceState.context->drivers[i]->flags.bits.active = gRaceState.context->drivers[i]->unk_550 != 0;
        if (gRaceState.context->drivers[i]->unk_550) {
            gRaceState.context->drivers[i]->unk_550 = 16;
            gRaceState.context->drivers[i]->unk_554 = 8;
        }
    }
}

void Race_InitOpponents(void)
{
    s32 i;

    for (i = 1; i < gRaceState.context->driverCount; i++) {
        gRaceState.context->drivers[i]->unk_574 = 0;
        gRaceState.context->drivers[i]->driverIndex = i;
        gRaceState.context->drivers[i]->unk_57C = 4;
        gRaceState.context->drivers[i]->unk_580 = gRaceState.context->settings->drivers[i].unk_14;
        gRaceState.context->drivers[i]->unk_584 = gRaceState.context->settings->drivers[i].unk_18;
        if (gRaceState.context->settings->drivers[i].effectType) {
            gRaceState.context->drivers[i]->effectType = gRaceState.context->settings->drivers[i].effectType;
        }
        gRaceState.context->drivers[i]->chosenBranches = 0;
        func_ov029_021729bc(gRaceState.context->drivers[i]);
    }
}
