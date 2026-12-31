#ifndef OV028_STORY_MODEL_H
#define OV028_STORY_MODEL_H

#include "fx.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ VecFx32 position;
    /* 0x30 */ MtxFx33 rotation;
} StoryActorModel;

void StoryModel_SetRotationY(StoryActorModel *model, fx32 sine, fx32 cosine);
void StoryModel_SetAngle(StoryActorModel *model, s32 angle);

#endif // OV028_STORY_MODEL_H
