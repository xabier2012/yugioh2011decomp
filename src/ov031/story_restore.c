// Apply the saved transforms once, after the field has attached its models.
#pragma optimize_for_size off

#include "ov031/story_actor.h"
#include "functions.h"
#include "save.h"
#include "variables.h"

void func_ov028_0215162c(StoryActorModel *model, s32 angle);
void func_ov031_0216d45c(s32 slot);

void Story_RestoreActorModels(void)
{
    s32 i;

    func_02051aac();
    if (Save_GetVariable(1) == 0) {
        return;
    }

    Story_LoadActorPositions();
    Save_SetVariable(1, 0);
    for (i = 0; i < SAVE_STORY_ACTOR_COUNT; i++) {
        StoryActor *actor = &data_ov031_021bd348[i];
        StoryActorModel *model = actor->model;
        if (model != NULL) {
            model->position.x = actor->position.x;
            model->position.y = actor->position.y;
            model->position.z = actor->position.z;
            func_ov028_0215162c(actor->model, (s16)actor->angle);
        }
    }
    func_ov031_0216d45c(0);
}
