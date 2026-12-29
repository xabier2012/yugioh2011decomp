#pragma optimize_for_size off

#include "ov029/race.h"
#include "sound.h"

// Player first, followed by the three rival slots. Pitch updates use this same table.
s32 gRaceDriverCues[4] = {319, 345, 346, 347};

extern s32 data_ov029_0217a274[30];
extern s32 data_ov029_021794dc[8];
extern s32 data_ov029_02179484[7];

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

    for (i = 0; i < gRaceState.context->driverCount; i++) {
        func_02033b5c(gRaceDriverCues[i], fade);
        if (i == 0) {
            for (j = 0; j < 30; j++) {
                if (!(keepPlayer & (1u << j)) && func_020359d4(data_ov029_0217a274[j])) {
                    func_02033b5c(data_ov029_0217a274[j], fade);
                }
            }
        }
    }
    for (i = 0; i < 8; i++) {
        if (!(keepCommon & (1u << i)) && func_020359d4(data_ov029_021794dc[i])) {
            func_02033b5c(data_ov029_021794dc[i], fade);
        }
    }
    // The last group has no keep mask and also runs with no drivers.
    for (i = 0; i < 7; i++) {
        if (func_020359d4(data_ov029_02179484[i])) {
            func_02033b5c(data_ov029_02179484[i], fade);
        }
    }
}

void Race_StopEffectsDefault(RaceState *state, u32 keepCommon, u32 keepPlayer)
{
    Race_StopEffects(keepCommon, keepPlayer, 15);
}
