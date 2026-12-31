// The story file stores positions and angles in separate arrays.
#pragma optimize_for_size off

#include "ov031/story_actor.h"
#include "save.h"
#include "variables.h"

void Story_SaveActorPositions(s32 restoreMode)
{
    s32 i;

    for (i = 0; i < SAVE_STORY_ACTOR_COUNT; i++) {
        SAVE_STORY->actorPositions[i].x = data_ov031_021bd348[i].position.x;
        SAVE_STORY->actorPositions[i].y = data_ov031_021bd348[i].position.y;
        SAVE_STORY->actorPositions[i].z = data_ov031_021bd348[i].position.z;
        SAVE_STORY->actorAngles[i] = data_ov031_021bd348[i].angle;
    }
    Save_SetVariable(1, restoreMode);
}

void Story_LoadActorPositions(void)
{
    s32 i;

    for (i = 0; i < SAVE_STORY_ACTOR_COUNT; i++) {
        data_ov031_021bd348[i].position.x = SAVE_STORY->actorPositions[i].x;
        data_ov031_021bd348[i].position.y = SAVE_STORY->actorPositions[i].y;
        data_ov031_021bd348[i].position.z = SAVE_STORY->actorPositions[i].z;
        data_ov031_021bd348[i].angle = SAVE_STORY->actorAngles[i];
    }
    Save_SetVariable(1, 0);
}
