// Field script commands 0x557 and 0x558.
#pragma optimize_for_size off

#include "ov031/story_commands.h"

void StoryCmd_GrantCard(const s32 *args)
{
    Story_GrantCard(args[0], args[1]);
}

void StoryCmd_GetCardCount(const s32 *args)
{
    Story_SetCommandResult(Story_GetCardCount(args[0]));
}
