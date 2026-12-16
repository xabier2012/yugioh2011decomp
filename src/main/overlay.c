// Queue and consume deferred overlay transitions.
#pragma thumb on

#include "overlay.h"

#include "functions.h"
#include "variables.h"

// A new request replaces any pending pair, even before the loader runs.
void Overlay_RequestTransition(s32 firstIndex, s32 secondIndex, OverlayCallback callback) {
    OverlayState *state = &gOverlayState;

    gOverlayContext->previousIndex = state->firstIndex;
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
