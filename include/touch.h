#ifndef TOUCH_H
#define TOUCH_H

// Touch positions, edge events and tap history.
#include "types.h"

#define SHARED_BUTTONS (*(vu16 *)0x02FFFFA8)
#define LID_CLOSED (1 << 15)
#define KEY_A (1 << 0)
#define KEY_B (1 << 1)
#define KEY_RIGHT (1 << 4)
#define KEY_LEFT (1 << 5)
#define KEY_UP (1 << 6)
#define KEY_DOWN (1 << 7)
#define KEY_R (1 << 8)
#define KEY_L (1 << 9)
#define KEY_X (1 << 10)
#define KEY_MASK 0x2FFF

typedef struct {
    /* 0x00 */ s32 x;
    /* 0x04 */ s32 y;
    /* 0x08 */ s32 previousX;
    /* 0x0C */ s32 previousY;
    /* 0x10 */ s32 pressX;
    /* 0x14 */ s32 pressY;
    /* 0x18 */ s32 releaseX;
    /* 0x1C */ s32 releaseY;
    /* 0x20 */ u32 presses;
    /* 0x24 */ BOOL contact;
    /* 0x28 */ BOOL held;
    /* 0x2C */ BOOL pressed;
    /* 0x30 */ BOOL released;
    /* 0x34 */ BOOL pending;
    /* 0x38 */ BOOL moving;
} TouchState;

extern TouchState gTouch;

void Touch_Init(void);
void Touch_Update(void);
void Touch_GetPosition(s32 *x, s32 *y);
void Touch_GetPressPosition(s32 *x, s32 *y);
void Touch_GetReleasePosition(s32 *x, s32 *y);
BOOL Touch_WasPressed(void);
BOOL Touch_WasReleased(void);
BOOL Touch_IsHeld(void);
BOOL Touch_HasContact(void);
s32 Touch_CountBits(u32 value);
BOOL Touch_IsDoubleTap(void);

#endif // TOUCH_H
