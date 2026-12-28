#ifndef OV031_STORY_TOUCH_H
#define OV031_STORY_TOUCH_H

#include <tp.h>

#define STORY_TOUCH_DEFAULT (-1)

enum {
    STORY_TOUCH_CURRENT,
    STORY_TOUCH_START,
    STORY_TOUCH_PREVIOUS
};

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
