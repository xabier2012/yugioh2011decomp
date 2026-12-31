// Set the Y rotation of a field model from a sine/cosine pair or an angle.
#pragma optimize_for_size off

#include "ov028/story_model.h"
#include "variables.h"

void StoryModel_SetRotationY(StoryActorModel *model, fx32 sine, fx32 cosine)
{
    MTX_RotY33_(&model->rotation, sine, cosine);
}

void StoryModel_SetAngle(StoryActorModel *model, s32 angle)
{
    s32 index = ((u16)angle >> 4) * 2;

    StoryModel_SetRotationY(model, data_0209d568[index], data_0209d568[index + 1]);
}
