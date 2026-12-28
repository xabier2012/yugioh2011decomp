#ifndef OV031_STORY_TOUCH_H
#define OV031_STORY_TOUCH_H

#include <tp.h>

#define STORY_TOUCH_DEFAULT (-1)

enum {
    STORY_TOUCH_CURRENT,
    STORY_TOUCH_START,
    STORY_TOUCH_PREVIOUS
};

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

typedef struct {
    /* 0x00 */ u16 held;
    /* 0x02 */ u16 pressed;
    /* 0x04 */ u16 released;
    /* 0x06 */ u16 repeat;
    /* 0x08 */ u16 delay[12];
    /* 0x20 */ u16 elapsed[12];
} StoryButtonState;

extern StoryButtonState gStoryButtons;

void StoryButtons_ApplySample(u16 keys, StoryButtonState *state);
BOOL StoryInput_Update(void);
void StoryTouch_ApplySample(const TPData *point, StoryTouchState *state);
BOOL StoryTouch_UsesSlots(void);
void StoryTouch_Init(void);
void StoryTouch_Enable(void);
void StoryTouch_ResetBounds(void);
void StoryTouch_SetBounds(u8 left, u8 top, u8 right, u8 bottom);
BOOL StoryTouch_WasPressed(s32 index);
s32 StoryTouch_GetValidity(s32 index, s32 sample);
s32 StoryTouch_GetContact(s32 index, s32 sample);
s32 StoryTouch_GetX(s32 index, s32 sample);
s32 StoryTouch_GetY(s32 index, s32 sample);

#endif // OV031_STORY_TOUCH_H
