// Final stage and dispatcher for the startup logos in overlay 2.
// The first three stages and the logo file loader are still delinked.
#include "ov002/startup.h"

#include "functions.h"
#include "ov016/transition.h"
#include "overlay.h"
#include "variables.h"

enum {
    DISPLAY_MAIN = 1,
    DISPLAY_SUB = 2,
    OVERLAY_16 = 16
};

void Display_FreeBuffer(s32 display);
BOOL Startup_InitDisplays(void);
BOOL Startup_ShowLogos(void);
BOOL Startup_UpdateLogos(void);

static BOOL Startup_FreeDisplays(void) {
    Display_FreeBuffer(DISPLAY_MAIN);
    Display_FreeBuffer(DISPLAY_SUB);
    Heap_FreeTransitionGroups();
    return TRUE;
}

static OverlayCallback sStartupStages[] = {
    Startup_InitDisplays,
    Startup_ShowLogos,
    Startup_UpdateLogos,
    Startup_FreeDisplays,
    NULL
};

// A nonzero stage result advances the table. The terminator hands control to overlay 16.
s32 Startup_RunStages(void) {
    OverlayCallback stage;

    gGameState.unk_18 = 0;
    stage = sStartupStages[gGameState.duelSetup.overlayStage];
    if (stage != NULL) {
        if (stage()) {
            gGameState.duelSetup.overlayStage++;
        }
        return 0;
    }

    Overlay_RequestTransition(OVERLAY_16, OVERLAY_NO_SECOND, Overlay16_RequestOverlay31);
    return 0;
}
