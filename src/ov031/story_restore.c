// Apply the saved transforms once, after the field has attached its models.
#pragma optimize_for_size off

#include <string.h>
#include "ov031/story_actor.h"
#include "functions.h"
#include "save.h"
#include "variables.h"

// Keep the saved direction (-1) or face a fixed quarter turn (0..3) on bik01 resume.
#define BIK01_RESUME_FACING -1
#if BIK01_RESUME_FACING < -1 || BIK01_RESUME_FACING > 3
#error BIK01_RESUME_FACING must be between -1 and 3
#endif

void func_ov028_0215162c(StoryActorModel *model, s32 angle);
void func_ov031_0216d45c(s32 slot);

void Story_RestoreActorModels(void)
{
    s32 restoreMode;
    s32 i;

    func_02051aac();
    restoreMode = Save_GetVariable(1);
    if (restoreMode == 0) {
        return;
    }

    Story_LoadActorPositions();
#if BIK01_RESUME_FACING >= 0
    // Loading clears variable 1. Use its earlier value to exclude activity returns.
    if (restoreMode == 1 && strcmp(SAVE_STORY->path, "data/bik01.ws") == 0) {
        data_ov031_021bd348[0].angle = BIK01_RESUME_FACING * 0x4000;
    }
#endif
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
