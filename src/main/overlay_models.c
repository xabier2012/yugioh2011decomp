// Swap the second duel overlay for the model workspace and manage its temporary heap.
#pragma thumb on

#include "overlay.h"

#include "fnd.h"
#include "fs.h"
#include "functions.h"
#include "os.h"
#include "variables.h"

#define MODEL_OVERLAY_ID 49

// Both callers inline this sequence, including the unused overlay info query.
#define UNLOAD_DUEL_SECOND()                                                                \
    do {                                                                                    \
        FSOverlayInfo info;                                                                 \
                                                                                            \
        if (gOverlayState.secondId != OVERLAY_NO_SECOND) {                                  \
            FS_LoadOverlayInfo(&info, FS_PROCESSOR_ARM9, (s32)OVERLAY_5_ID);                \
            FS_UnloadOverlay(FS_PROCESSOR_ARM9, gOverlayEntries[OVERLAY_DUEL_SECOND].id);   \
            DC_StoreAll();                                                                  \
            gOverlayState.secondId = OVERLAY_NO_SECOND;                                     \
        }                                                                                   \
    } while (0)

void Overlay_UnloadDuelSecond(void) {
    UNLOAD_DUEL_SECOND();
}

void Overlay_RestoreDuelSecond(void) {
    OverlayState *state = &gOverlayState;

    if (state->secondId == OVERLAY_NO_SECOND && !Link_GetMode() &&
        gDuelSetup.mode != 10 && gDuelSetup.mode != 11 && gDuelSetup.mode != 12) {
        Overlay_LoadByIndex(OVERLAY_DUEL_SECOND);
        DC_StoreAll();
        state->secondId = gOverlayEntries[OVERLAY_DUEL_SECOND].id;
    }
}

s32 Overlay_GetModelState(void) {
    return gOverlayState.modelState;
}

void Overlay_SetModelState2(void) {
    if (gOverlayState.modelState) {
        gOverlayState.modelState = 2;
    }
}

void Overlay_SetModelState1(void) {
    if (gOverlayState.modelState) {
        gOverlayState.modelState = 1;
    }
}

void Overlay_LoadModels(void) {
    OverlayState *state;

    UNLOAD_DUEL_SECOND();
    func_02036d28(MODEL_OVERLAY_ID);
    state = &gOverlayState;
    state->modelState = 1;
    if (!state->reserveOverlays) {
        if (!state->secondaryHeapEnabled && !state->secondaryHeapDepth) {
            FSOverlayInfo duel, models;
            u32 start;

            FS_LoadOverlayInfo(&duel, FS_PROCESSOR_ARM9, (s32)OVERLAY_5_ID);
            FS_LoadOverlayInfo(&models, FS_PROCESSOR_ARM9, (s32)OVERLAY_49_ID);
            // The upper bound excludes overlay 5's BSS. The lower bound includes overlay 49's.
            start = models.address + (models.size + models.bss);
            state->secondaryHeap = NNS_FndCreateExpHeapEx((void *)start, duel.address + duel.size - start, 0);
            state->secondaryHeapEnabled = TRUE;
        } else {
            gOverlayState.secondaryHeapDepth++;
        }
    }
}

void Overlay_UnloadModels(void) {
    OverlayState *state;

    FS_UnloadOverlay(FS_PROCESSOR_ARM9, MODEL_OVERLAY_ID);
    state = &gOverlayState;
    if (state->secondaryHeapEnabled && !state->secondaryHeapDepth) {
        if (state->secondaryHeap != NULL) {
            NNS_FndDestroyExpHeap(state->secondaryHeap);
        }
        state->secondaryHeap = NULL;
        state->secondaryHeapEnabled = FALSE;
    } else if (state->secondaryHeapDepth) {
        state->secondaryHeapDepth--;
    }
    if (state->secondId == OVERLAY_NO_SECOND && !state->reserveOverlays) {
        Overlay_LoadByIndex(OVERLAY_DUEL_SECOND);
        DC_StoreAll();
        state->secondId = gOverlayEntries[OVERLAY_DUEL_SECOND].id;
    }
    state->modelState = 0;
}
