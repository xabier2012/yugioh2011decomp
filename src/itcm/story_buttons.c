// Field button edges and accelerating key repeat in overlay 31.
#pragma optimize_for_size off

#include "ov031/story_touch.h"

#define KEY_HORIZONTAL 0x30
#define KEY_VERTICAL   0xC0
#define KEY_DIRECTIONS (KEY_HORIZONTAL | KEY_VERTICAL)

#define BUTTON_FIRST_DELAY 24
#define BUTTON_NEXT_DELAY  16
#define BUTTON_MIN_DELAY   4

void StoryButtons_ApplySample(u16 keys, StoryButtonState *state)
{
    u16 old = state->held;
    s32 i;

    state->held = keys;
    if ((state->held & KEY_DIRECTIONS) == KEY_DIRECTIONS
        || (state->held & KEY_VERTICAL) == KEY_VERTICAL
        || (state->held & KEY_HORIZONTAL) == KEY_HORIZONTAL) {
        state->held = 0;
    }
    state->released = 0;
    state->repeat = 0;
    state->pressed = state->held & (state->held ^ old);
    for (i = 0; i < 12; i++) {
        if (state->held & (1 << i)) {
            if (state->delay[i] == 0) {
                state->repeat |= 1 << i;
                state->elapsed[i] = 0;
                state->delay[i] = BUTTON_FIRST_DELAY;
            } else if (++state->elapsed[i] >= state->delay[i]) {
                if (state->delay[i] == BUTTON_FIRST_DELAY) {
                    state->delay[i] = BUTTON_NEXT_DELAY;
                } else if (state->delay[i] > BUTTON_MIN_DELAY) {
                    state->delay[i]--;
                }
                state->repeat |= 1 << i;
                state->elapsed[i] = 0;
            }
        } else {
            if (state->delay[i]) {
                state->released |= 1 << i;
            }
            state->elapsed[i] = 0;
            state->delay[i] = 0;
        }
    }
}
