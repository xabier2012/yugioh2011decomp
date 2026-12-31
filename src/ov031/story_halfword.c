// Unaligned little-endian accesses used by the field script interpreter.
#pragma optimize_for_size off

#include "ov031/story_vm.h"

u16 StoryVm_ReadHalfword(const u8 *bytes)
{
    return bytes[0] | (bytes[1] << 8);
}

void StoryVm_WriteHalfword(u8 *bytes, s32 value)
{
    bytes[0] = value;
    bytes[1] = value >> 8;
}
