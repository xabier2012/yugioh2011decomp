// Fetch an opcode or byte operand from the field script.
#pragma optimize_for_size off

#include "ov031/story_vm.h"

u8 StoryVm_FetchByte(void)
{
    return gStoryVmBase.code[gStoryVmBase.pc++];
}
