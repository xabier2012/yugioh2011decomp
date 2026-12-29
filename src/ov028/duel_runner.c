// The seven part IDs are followed by three color bytes in the profile.
#pragma optimize_for_size off

#include "save.h"
#include "ov028/duel_runner.h"

typedef struct {
    u8 frame;
    u8 engine;
    u8 controller;
    u8 unk_03;
    u8 side;
    u8 booster;
    u8 unk_06;
    u8 color[3];
} DuelRunnerEquipment;

s32 DuelRunner_GetEquippedPart(s32 slot)
{
    DuelRunnerEquipment parts = *(DuelRunnerEquipment *)SAVE_PROFILE->options;

    switch (slot) {
    case 0:
        return parts.frame;
    case 1:
        return parts.engine;
    case 2:
        return parts.controller;
    case 3:
        return parts.unk_03;
    case 4:
        return parts.side;
    case 5:
        return parts.booster;
    case 6:
        return parts.unk_06;
    default:
        return 0;
    }
}
