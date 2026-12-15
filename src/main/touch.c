// Sample the touch panel and track movement, press and release events.
#pragma thumb on

#include "touch.h"
#include "mi.h"
#include "os.h"
#include "tp.h"

#define SHARED_BUTTONS (*(vu16 *)0x02FFFFA8)
#define LID_CLOSED (1 << 15)
#define TOUCH_HISTORY_MASK ((1u << 30) - 1)

TouchState gTouch;

void Touch_Init(void) {
    TPCalibrateParam params;

    MIi_CpuClearFast(0, &gTouch, sizeof(gTouch));
    TP_Init();
    if (TP_GetUserInfo(&params)) {
        TP_SetCalibrateParam(&params);
    } else {
        OS_Terminate();
    }
}

void Touch_Update(void) {
    TouchState *state = &gTouch;
    TPData raw;
    TPData point;
    s32 threshold;

    do {
        TP_RequestSamplingAsync();
    } while (TP_WaitRawResult(&raw));
    TP_GetCalibratedPoint(&point, &raw);
    if ((SHARED_BUTTONS & LID_CLOSED) >> 15) {
        point.touch = FALSE;
    }

    state->pressed = state->released = FALSE;
    state->presses <<= 1;
    state->contact = point.touch;
    if (point.touch) {
        switch (point.validity) {
        case TP_VALID:
            threshold = 1;
            if (state->moving) {
                if (state->previousX == point.x && state->previousY == point.y) {
                    state->moving = FALSE;
                } else {
                    threshold = 0;
                }
            }

            // Compare against the previous accepted coordinate on each axis.
            if (state->previousX - point.x > threshold || state->previousX - point.x < -threshold ||
                state->previousX == point.x) {
                state->previousX = state->x;
                state->x = point.x;
                if (state->previousX != state->x) {
                    state->moving = TRUE;
                }
            }
            if (state->previousY - point.y > threshold || state->previousY - point.y < -threshold ||
                state->previousY == point.y) {
                state->previousY = state->y;
                state->y = point.y;
                if (state->previousY != state->y) {
                    state->moving = TRUE;
                }
            }
            break;
        case TP_INVALID_X:
        case TP_INVALID_Y:
        case TP_INVALID_BOTH:
            return;
        }
    }

    // Defer the edge once if either coordinate matches the last release.
    if (state->held != point.touch) {
        if ((state->releaseX != state->x && state->releaseY != state->y) || state->pending) {
            switch (point.touch) {
            case FALSE:
                state->released = TRUE;
                state->releaseX = state->x;
                state->releaseY = state->y;
                break;
            case TRUE:
                state->pressed = TRUE;
                state->presses |= 1;
                state->pressX = state->x;
                state->pressY = state->y;
                break;
            }
            state->held = point.touch;
            state->pending = FALSE;
        } else {
            state->pending = TRUE;
        }
    }
}

void Touch_GetPosition(s32 *x, s32 *y) {
    *x = gTouch.x;
    *y = gTouch.y;
}

void Touch_GetPressPosition(s32 *x, s32 *y) {
    *x = gTouch.pressX;
    *y = gTouch.pressY;
}

void Touch_GetReleasePosition(s32 *x, s32 *y) {
    *x = gTouch.releaseX;
    *y = gTouch.releaseY;
}

BOOL Touch_WasPressed(void) {
    return gTouch.pressed;
}

BOOL Touch_WasReleased(void) {
    return gTouch.released;
}

BOOL Touch_IsHeld(void) {
    return gTouch.held;
}

BOOL Touch_HasContact(void) {
    return gTouch.contact;
}

// This copy of the population count returns a signed result.
s32 Touch_CountBits(u32 value) {
    value = ((value & 0xAAAAAAAA) >> 1) + (value & 0x55555555);
    value = ((value & 0xCCCCCCCC) >> 2) + (value & 0x33333333);
    value = ((value & 0xF0F0F0F0) >> 4) + (value & 0x0F0F0F0F);
    value = ((value & 0xFF00FF00) >> 8) + (value & 0x00FF00FF);
    return ((value & 0xFFFF0000) >> 16) + (value & 0x0000FFFF);
}

BOOL Touch_IsDoubleTap(void) {
    if (gTouch.pressed && Touch_CountBits(gTouch.presses & TOUCH_HISTORY_MASK) >= 2) {
        return TRUE;
    }
    return FALSE;
}
