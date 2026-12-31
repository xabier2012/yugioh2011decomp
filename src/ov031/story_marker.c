// Interaction range and map marker offsets for field actors.
#pragma optimize_for_size off

#include "ov031/story_actor.h"
#include "variables.h"

void StoryActor_SetMarkerHeight(s32 slot, fx32 height)
{
    StoryActor *actor = &data_ov031_021bd348[slot];

    actor->markerY = height;
}

void StoryActor_SetMarkerOffset(s32 slot, fx32 x, fx32 y, fx32 z)
{
    StoryActor *actor = &data_ov031_021bd348[slot];

    actor->markerX = x;
    actor->markerY = y;
    actor->markerZ = z;
}

void StoryActor_SetInteractionRange(s32 slot, fx32 range)
{
    StoryActor *actor = &data_ov031_021bd348[slot];

    actor->interactionRange = range;
}
