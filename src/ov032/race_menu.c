// Run the simulator menu stages, then queue one destination in priority order.
#pragma optimize_for_size off

#include "ov032/race_menu.h"

#include "game_startup.h"
#include "overlay.h"
#include "save.h"
#include "sound.h"
#include "variables.h"

#define RACE_MENU_START_FRAMES 30

typedef struct {
    /* 0x00 */ s32 stage;
    /* 0x04 */ s32 step;
} RaceMenuState;

typedef struct {
    /* 0x00 */ s32 unk_00;
    /* 0x04 */ BOOL startRace;
    /* 0x08 */ BOOL openEquipment;
    /* 0x0C */ u8 unk_0C[8];
    /* 0x14 */ BOOL openOverlay33;
} RaceMenuRequests;

extern RaceMenuState gRaceMenuState;
extern OverlayCallback gRaceMenuStages[];
extern RaceMenuRequests gRaceMenuRequests;

s32 func_ov029_0216a170(void);
s32 func_ov030_0215d730(void);
s32 func_ov033_02152320(void);

s32 RaceMenu_Update(void)
{
    OverlayCallback update = gRaceMenuStages[gRaceMenuState.stage];

    if (update != NULL) {
        if (update()) {
            gRaceMenuState.stage++;
            gRaceMenuState.step = 0;
            if (gRaceMenuState.stage == 2 && gRaceMenuRequests.startRace == TRUE) {
                Sound_ResetTimer();
                Sound_StartTimer(RACE_MENU_START_FRAMES);
            }
        }
        return FALSE;
    }

    if (gRaceMenuRequests.startRace == TRUE) {
        Overlay_RequestTransition(29, 28, func_ov029_0216a170);
        Save_SetVariable(1, 3);
        gGameState.showRaceResults = 1;
        return FALSE;
    }
    if (gRaceMenuRequests.openEquipment == TRUE) {
        data_020b908c.effects.returnToRaceMenu = 1;
        Overlay_RequestTransition(7, 30, func_ov030_0215d730);
        return FALSE;
    }
    if (gRaceMenuRequests.openOverlay33 == TRUE) {
        gGameState.showRaceResults = 1;
        Overlay_RequestTransition(33, 7, func_ov033_02152320);
        return FALSE;
    }
    if (data_020b908c.effects.alternateOverlay18) {
        Game_RequestPostDuelTransition();
    }
    return TRUE;
}
