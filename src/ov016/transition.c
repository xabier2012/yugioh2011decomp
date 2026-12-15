// Overlay 16 queues the transition to the callback in overlay 31.
#include "ov016/transition.h"

#include "overlay.h"

enum {
    OVERLAY_28 = 28,
    OVERLAY_31 = 31
};

s32 Overlay31_RunThreeStages(void);

s32 Overlay16_RequestOverlay31(void) {
    Overlay_RequestTransition(OVERLAY_31, OVERLAY_28, Overlay31_RunThreeStages);
    return 0;
}
