// The menu reuses its phase timer for the question and the waiting animation.
#pragma optimize_for_size off

#include "ov007/duel_messages.h"

#include "duel_setup.h"
#include "registers.h"

#include <gx.h>

extern BOOL func_ov007_0215330c(DuelMenu *menu);

void DuelMenu_ResetExitMode(DuelMenu *menu)
{
    // Phase 23 uses mode 5 for its timed exit.
    menu->exitMode = 5;
}

void DuelMenu_PulseBrightness(DuelMenu *menu, BOOL advance, s32 layer)
{
    s32 tick;
    s32 level;

    if (advance) {
        menu->timer++;
    }
    // BYYP calculates the level inside each BG1 or BG2 branch.
    tick = menu->timer % 64;
    if (tick < 32) {
        switch (layer) {
        case 1:
            level = tick >> 2;
            G2x_SetBlendBrightness_(&REG_BLDCNT, 2, level);
            G2x_SetBlendBrightness_(&REG_DB_BLDCNT, 2, level);
            break;
        case 2:
            level = tick >> 2;
            G2x_SetBlendBrightness_(&REG_BLDCNT, 4, level);
            G2x_SetBlendBrightness_(&REG_DB_BLDCNT, 4, level);
            break;
        }
    } else {
        switch (layer) {
        case 1:
            level = 8 - ((tick - 32) >> 2);
            G2x_SetBlendBrightness_(&REG_BLDCNT, 2, level);
            G2x_SetBlendBrightness_(&REG_DB_BLDCNT, 2, level);
            break;
        case 2:
            level = 8 - ((tick - 32) >> 2);
            G2x_SetBlendBrightness_(&REG_BLDCNT, 4, level);
            G2x_SetBlendBrightness_(&REG_DB_BLDCNT, 4, level);
            break;
        }
    }
}

void DuelMenu_PulseWait(DuelMenu *menu, BOOL advance)
{
    if (!func_ov007_0215330c(menu)) {
        DuelMenu_PulseBrightness(menu, advance, 2);
    }
}

void DuelMenu_ResetBrightness(DuelMenu *menu)
{
    G2x_SetBlendBrightness_(&REG_BLDCNT, 4, 0);
    G2x_SetBlendBrightness_(&REG_DB_BLDCNT, 4, 0);
}
