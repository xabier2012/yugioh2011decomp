#ifndef OV031_STORY_ACTOR_H
#define OV031_STORY_ACTOR_H

#include "fx.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ VecFx32 position;
} StoryActorModel;

typedef struct {
    /* 0x000 */ VecFx32 position;
    /* 0x00C */ u16 angle;
    /* 0x00E */ u8 unk_00E[0x98 - 0xE];
    /* 0x098 */ StoryActorModel *model;
    /* 0x09C */ u8 unk_09C[0x378 - 0x9C];
    /* 0x378 */ s32 waitRequested;
    /* 0x37C */ u8 unk_37C[0x3F4 - 0x37C];
} StoryActor;

void Story_SaveActorPositions(s32 restoreMode);
void Story_LoadActorPositions(void);
void Story_RestoreActorModels(void);

#endif // OV031_STORY_ACTOR_H
