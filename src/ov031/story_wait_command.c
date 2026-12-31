// Command 0x502 ignores mode changes while the wait is held.
#pragma optimize_for_size off

#include "ov031/story_commands.h"
#include "ov031/story_field.h"

void StoryCmd_SetWaitMode(const s32 *args)
{
    if (data_ov031_021bcb24.waitHold <= 0) {
        Story_SetWaitMode(args[0]);
    }
}
