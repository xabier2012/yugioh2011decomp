// Queue and consume deferred overlay transitions.
#pragma thumb on

#include "overlay.h"

#include "functions.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ void *heap;
    /* 0x04 */ s32 previousIndex;
} OverlayContext;

// Shared with heap setup and the menu overlays. Only the first record is known.
extern OverlayContext data_020b9924[];

// A new request replaces any pending pair, even before the loader runs.
void Overlay_RequestTransition(s32 firstIndex, s32 secondIndex, OverlayCallback callback) {
    OverlayState *state = &gOverlayState;

    data_020b9924->previousIndex = state->firstIndex;
    state->firstIndex = firstIndex;
    state->secondIndex = secondIndex;
    state->pending = TRUE;
    state->callback = callback;
}

void Overlay_ApplyTransition(void) {
    OverlayState *state = &gOverlayState;

    if (state->pending) {
        Heap_FreeTransitionGroups();
        Overlay_ClearVBlankCallback();
        Overlay_LoadRequested();
        if (state->callback != NULL) {
            Overlay_SetCallback(state->callback);
        }
        state->pending = FALSE;
        state->callback = NULL;
    }
}
