// Field touch input. The ITCM sampler updates only X and Y in the history records.
#pragma optimize_for_size off

#include <mi.h>

#include "ov031/story_touch.h"

typedef struct {
    /* 0x00 */ TPData current;
    /* 0x08 */ TPData start;
    /* 0x10 */ TPData previous;
    /* 0x18 */ u8 left;
    /* 0x19 */ u8 top;
    /* 0x1A */ u8 right;
    /* 0x1B */ u8 bottom;
    /* 0x1C */ u8 enabled : 1;
    /* 0x1C */ u8 pressed : 1;
    /* 0x1C */ u8 released : 1;
    /* 0x1C */ u8 repeat : 1;
    /* 0x1C */ u8 repeating : 1;
    /* 0x1D */ u8 delay;
    /* 0x1E */ u16 frames;
} StoryTouchState;

extern StoryTouchState gStoryTouch;
extern StoryTouchState gStoryTouchSlots[4];

// Each indexed load has its own symbol at the field offset in slot zero.
typedef struct {
    u16 value;
    u8 padding[sizeof(StoryTouchState) - sizeof(u16)];
} SlotField;

extern SlotField gStoryTouchSlotCurrentY[];
extern SlotField gStoryTouchSlotCurrentContact[];
extern SlotField gStoryTouchSlotCurrentValidity[];
extern SlotField gStoryTouchSlotStartX[];
extern SlotField gStoryTouchSlotStartY[];
extern SlotField gStoryTouchSlotStartContact[];
extern SlotField gStoryTouchSlotStartValidity[];
extern SlotField gStoryTouchSlotPreviousX[];
extern SlotField gStoryTouchSlotPreviousY[];
extern SlotField gStoryTouchSlotPreviousContact[];
extern SlotField gStoryTouchSlotPreviousValidity[];

void StoryTouch_Init(void)
{
    TPCalibrateParam params;

    TP_Init();
    TP_GetUserInfo(&params);
    TP_SetCalibrateParam(&params);
    MIi_CpuClear32(0, &gStoryTouch, sizeof(gStoryTouch));
    MIi_CpuClear32(0, gStoryTouchSlots, sizeof(gStoryTouchSlots));
    StoryTouch_ResetBounds();
}

void StoryTouch_Enable(void)
{
    if (gStoryTouch.enabled) {
        return;
    }
    gStoryTouch.repeating = FALSE;
    gStoryTouch.repeat = FALSE;
    gStoryTouch.pressed = FALSE;
    gStoryTouch.delay = 0;
    gStoryTouch.enabled = TRUE;
}

void StoryTouch_ResetBounds(void)
{
    StoryTouch_SetBounds(4, 4, 251, 187);
}

void StoryTouch_SetBounds(u8 left, u8 top, u8 right, u8 bottom)
{
    gStoryTouch.left = left;
    gStoryTouch.top = top;
    gStoryTouch.right = right;
    gStoryTouch.bottom = bottom;
}

BOOL StoryTouch_WasPressed(s32 index)
{
    if (StoryTouch_UsesSlots()) {
        return gStoryTouchSlots[index].pressed;
    }
    return gStoryTouch.pressed;
}

s32 StoryTouch_GetValidity(s32 index, s32 sample)
{
    if (!StoryTouch_UsesSlots()) {
        if (sample != STORY_TOUCH_CURRENT) {
            if (sample != STORY_TOUCH_START) {
                return sample == STORY_TOUCH_PREVIOUS ? gStoryTouch.previous.validity : 0;
            }
            return gStoryTouch.start.validity;
        }
        return gStoryTouch.current.validity;
    }
    if (sample != STORY_TOUCH_CURRENT) {
        if (sample != STORY_TOUCH_START) {
            return sample == STORY_TOUCH_PREVIOUS ? gStoryTouchSlotPreviousValidity[index].value : 0;
        }
        return gStoryTouchSlotStartValidity[index].value;
    }
    return gStoryTouchSlotCurrentValidity[index].value;
}

s32 StoryTouch_GetContact(s32 index, s32 sample)
{
    if (!StoryTouch_UsesSlots()) {
        if (sample != STORY_TOUCH_CURRENT) {
            if (sample != STORY_TOUCH_START) {
                return sample == STORY_TOUCH_PREVIOUS ? gStoryTouch.previous.touch : 0;
            }
            return gStoryTouch.start.touch;
        }
        return gStoryTouch.current.touch;
    }
    if (sample != STORY_TOUCH_CURRENT) {
        if (sample != STORY_TOUCH_START) {
            return sample == STORY_TOUCH_PREVIOUS ? gStoryTouchSlotPreviousContact[index].value : 0;
        }
        return gStoryTouchSlotStartContact[index].value;
    }
    return gStoryTouchSlotCurrentContact[index].value;
}

s32 StoryTouch_GetX(s32 index, s32 sample)
{
    if (!StoryTouch_UsesSlots()) {
        if (sample != STORY_TOUCH_CURRENT) {
            if (sample != STORY_TOUCH_START) {
                return sample == STORY_TOUCH_PREVIOUS ? gStoryTouch.previous.x : 0;
            }
            return gStoryTouch.start.x;
        }
        return gStoryTouch.current.x;
    }
    if (sample != STORY_TOUCH_CURRENT) {
        if (sample != STORY_TOUCH_START) {
            return sample == STORY_TOUCH_PREVIOUS ? gStoryTouchSlotPreviousX[index].value : 0;
        }
        return gStoryTouchSlotStartX[index].value;
    }
    return gStoryTouchSlots[index].current.x;
}

s32 StoryTouch_GetY(s32 index, s32 sample)
{
    if (!StoryTouch_UsesSlots()) {
        if (sample != STORY_TOUCH_CURRENT) {
            if (sample != STORY_TOUCH_START) {
                return sample == STORY_TOUCH_PREVIOUS ? gStoryTouch.previous.y : 0;
            }
            return gStoryTouch.start.y;
        }
        return gStoryTouch.current.y;
    }
    if (sample != STORY_TOUCH_CURRENT) {
        if (sample != STORY_TOUCH_START) {
            return sample == STORY_TOUCH_PREVIOUS ? gStoryTouchSlotPreviousY[index].value : 0;
        }
        return gStoryTouchSlotStartY[index].value;
    }
    return gStoryTouchSlotCurrentY[index].value;
}
