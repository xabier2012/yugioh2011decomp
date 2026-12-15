// Consume a deferred overlay transition. Overlay_RequestTransition, immediately
// before this function, still uses its delinked object.
#pragma thumb on

#include "overlay.h"

#include "functions.h"
#include "variables.h"

void Overlay_LoadRequested(void);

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
