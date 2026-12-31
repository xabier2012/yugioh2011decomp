// Commands 0x326 through 0x328 use the signed low byte of the actor slot.
#pragma optimize_for_size off

#include "ov031/story_actor.h"
#include "ov031/story_commands.h"

void StoryCmd_SetInteractionRange(const s32 *args)
{
    StoryActor_SetInteractionRange((s8)args[0], args[1]);
}

void StoryCmd_SetMarkerHeight(const s32 *args)
{
    StoryActor_SetMarkerHeight((s8)args[0], args[1]);
}

void StoryCmd_SetMarkerOffset(const s32 *args)
{
    StoryActor_SetMarkerOffset((s8)args[0], args[1], args[2], args[3]);
}
