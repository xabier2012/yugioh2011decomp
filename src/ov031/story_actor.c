// Field actor positions, movement targets and facing.
#pragma optimize_for_size off

#include "ov031/story_actor.h"
#include "variables.h"

void func_ov031_02168d9c(void);

void StoryActor_SetPosition(s32 slot, fx32 x, fx32 y, fx32 z)
{
    StoryActor *actor = &data_ov031_021bd348[slot];
    StoryActorModel *model;

    actor->position.x = x;
    actor->position.y = y;
    actor->position.z = z;
    model = actor->model;
    if (model != NULL) {
        model->position.x = x;
        model->position.y = y;
        model->position.z = z;
        model = actor->secondaryModel;
        if (model != NULL) {
            model->position.x = x;
            model->position.y = y;
            model->position.z = z;
        }
        if (slot == 0) {
            func_ov031_02168d9c();
        }
    }
}

VecFx32 *StoryActor_GetPosition(s32 slot, VecFx32 *position)
{
    VecFx32 *source = &data_ov031_021bd348[slot].position;

    if (position != NULL) {
        position->x = source->x;
        position->y = source->y;
        position->z = source->z;
    }
    return source;
}

void StoryActor_SetDestination(s32 slot, VecFx32 *destination)
{
    StoryActor *actor = &data_ov031_021bd348[slot];

    actor->destination.x = destination->x;
    actor->destination.y = destination->y;
    actor->destination.z = destination->z;
}

void StoryActor_ResetDestination(s32 slot)
{
    StoryActor *actor = &data_ov031_021bd348[slot];

    actor->destination.x = actor->position.x;
    actor->destination.y = actor->position.y;
    actor->destination.z = actor->position.z;
}

void StoryActor_SetAngle(s32 slot, s32 angle)
{
    StoryActor *actor = &data_ov031_021bd348[slot];

    actor->angle = angle;
    if (actor->model != NULL) {
        StoryModel_SetAngle(actor->model, (s16)angle);
        if (actor->secondaryModel != NULL) {
            StoryModel_SetAngle(actor->secondaryModel, (s16)angle);
        }
    }
    actor->angleCopy = angle;
}

u16 StoryActor_GetAngle(s32 slot)
{
    StoryActor *actor = &data_ov031_021bd348[slot];

    return actor->angle;
}
