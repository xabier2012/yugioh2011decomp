#pragma optimize_for_size off

#include "ov029/race.h"
#include "ov029/race_finish.h"
#include "sound.h"

// Set either value to zero to include the crash effect in that result fade.
#define RACE_KEEP_CRASH_CUE 1
#define RACE_KEEP_ALT_CRASH_CUE 1

enum {
    CRASH_CUE_MASK = 1u << 6,
    LOSS_KEEP_MASK = (1u << 3) | CRASH_CUE_MASK,
};

// Player first, followed by the three rival slots. Pitch updates use this same table.
s32 gRaceDriverCues[4] = {319, 345, 346, 347};

BOOL func_020359d4(s32 cue);

void Race_StartDriverCues(RaceState *state)
{
    s32 i;

    for (i = 0; i < gRaceState.context->driverCount; i++) {
        func_02034b80(gRaceDriverCues[i], -1, 15, 1);
    }
}

void Race_StopSceneCue(s32 fade)
{
    func_02033b5c(gRaceState.context->sceneCue, fade);
}

void Race_StopSceneCueDefault(RaceState *state)
{
    Race_StopSceneCue(15);
}

void Race_StopEffects(u32 keepCommon, u32 keepPlayer, s32 fade)
{
    s32 i, j;

#if !RACE_KEEP_CRASH_CUE || !RACE_KEEP_ALT_CRASH_CUE
    // Timeouts and both crash paths share the incoming masks and fade.
    if (keepCommon == 0 && keepPlayer == LOSS_KEEP_MASK && fade == 180
        && gRaceState.context->result == RACE_CRASH) {
        BOOL alternate = gRaceState.context->settings->unk_08 & 1;

        if (!(alternate ? RACE_KEEP_ALT_CRASH_CUE : RACE_KEEP_CRASH_CUE)) {
            keepPlayer &= ~CRASH_CUE_MASK;
        }
    }
#endif

    for (i = 0; i < gRaceState.context->driverCount; i++) {
        func_02033b5c(gRaceDriverCues[i], fade);
        if (i == 0) {
            for (j = 0; j < 30; j++) {
                if (!(keepPlayer & (1u << j)) && func_020359d4(gRaceEventCues[j])) {
                    func_02033b5c(gRaceEventCues[j], fade);
                }
            }
        }
    }
    for (i = 0; i < 8; i++) {
        if (!(keepCommon & (1u << i)) && func_020359d4(gRaceCommonCues[i])) {
            func_02033b5c(gRaceCommonCues[i], fade);
        }
    }
    // The last group has no keep mask and also runs with no drivers.
    for (i = 0; i < 7; i++) {
        if (func_020359d4(gRaceSpatialCues[i])) {
            func_02033b5c(gRaceSpatialCues[i], fade);
        }
    }
}

void Race_StopEffectsDefault(RaceState *state, u32 keepCommon, u32 keepPlayer)
{
    Race_StopEffects(keepCommon, keepPlayer, 15);
}
