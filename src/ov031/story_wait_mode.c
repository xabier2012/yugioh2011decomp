// The field passes command 0x502's value to both wait handlers.
#include "ov031/story_field.h"

typedef struct {
    /* 0x00 */ u8 unk_00[12];
    /* 0x0C */ s32 waitMode;
} StoryWaitState;

extern StoryWaitState data_ov031_02198108;

void Story_SetWaitMode(s32 mode)
{
    data_ov031_02198108.waitMode = mode;
}

s32 Story_GetWaitMode(void)
{
    return data_ov031_02198108.waitMode;
}
