#pragma optimize_for_size off

#include <mi.h>

#include "ov031/story_caption.h"

void Story_Clear16(s32 channel, void *dest, u16 fill, u32 size)
{
    MIi_CpuClear16(fill, dest, size);
}
