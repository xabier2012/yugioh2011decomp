// Process calibrated samples for overlay 31. Bounds always come from the shared record.
#pragma optimize_for_size off

#include <mi.h>

#include "ov031/story_touch.h"

#define TOUCH_FIRST_DELAY 24
#define TOUCH_NEXT_DELAY  16
#define TOUCH_MAX_DX      128
#define TOUCH_MAX_DY      96

static inline s32 Distance(s32 delta)
{
    return delta < 0 ? -delta : delta;
}

void StoryTouch_ApplySample(const TPData *point, StoryTouchState *state)
{
    TPData old;

    MIi_CpuCopy16(&state->current, &old, sizeof(old));
    MIi_CpuCopy16(point, &state->current, sizeof(*point));
    if (state->current.touch && state->current.validity == TP_VALID
        && state->current.x >= gStoryTouch.left && state->current.y >= gStoryTouch.top
        && state->current.x <= gStoryTouch.right && state->current.y <= gStoryTouch.bottom
        && (!state->frames || (Distance(state->previous.x - state->current.x) <= TOUCH_MAX_DX
                               && Distance(state->previous.y - state->current.y) <= TOUCH_MAX_DY))) {
        if (state->frames < 0xFFFF) {
            state->frames++;
        }
        if (state->current.touch & (state->current.touch ^ old.touch)) {
            state->pressed = TRUE;
            state->start.x = state->current.x;
            state->start.y = state->current.y;
            state->previous.x = state->current.x;
            state->previous.y = state->current.y;
        } else {
            state->pressed = FALSE;
            state->previous.x = old.x;
            state->previous.y = old.y;
        }
        // A delay of N skips N samples before the next pulse.
        if (state->delay-- == 0) {
            if (state->repeating) {
                state->delay = TOUCH_NEXT_DELAY;
                state->repeat = TRUE;
            } else {
                state->repeating = TRUE;
                state->delay = TOUCH_FIRST_DELAY;
                state->repeat = TRUE;
            }
        } else {
            state->repeat = FALSE;
        }
    } else {
        state->frames = 0;
        state->pressed = FALSE;
        state->repeat = FALSE;
        // Only this path updates released, even on a new press after a release.
        if (old.touch) {
            state->released = TRUE;
        } else {
            state->released = FALSE;
        }
        state->delay = 0;
        state->repeating = FALSE;
    }
}
