// Script commands 0x309 through 0x30D query actor coordinates and control facing.
#pragma optimize_for_size off

#include <string.h>
#include "ov031/story_actor.h"
#include "ov031/story_commands.h"
#include "save.h"

// Turn actor 3 in bik01 from a quarter turn to a half turn.
#define BIK01_TURN_ACTOR_3 0

void StoryCmd_GetActorX(const s32 *args)
{
    Story_SetCommandResult(StoryActor_GetPosition(args[0], NULL)->x);
}

void StoryCmd_GetActorY(const s32 *args)
{
    Story_SetCommandResult(StoryActor_GetPosition(args[0], NULL)->y);
}

void StoryCmd_GetActorZ(const s32 *args)
{
    Story_SetCommandResult(StoryActor_GetPosition(args[0], NULL)->z);
}

void StoryCmd_SetActorAngle(const s32 *args)
{
    u16 angle = (u16)args[2];

#if BIK01_TURN_ACTOR_3
    if (args[0] == 3 && angle == 0x4000 && strcmp(SAVE_STORY->path, "data/bik01.ws") == 0) {
        angle = 0x8000;
    }
#endif
    StoryActor_SetAngle(args[0], angle);
}

void StoryCmd_GetActorDegrees(const s32 *args)
{
    Story_SetCommandResult((u16)(StoryActor_GetAngle(args[0]) * 360 / 0x10000));
}
