#ifndef OV031_STORY_ACTOR_H
#define OV031_STORY_ACTOR_H

#include "ov028/story_model.h"

typedef struct {
    /* 0x000 */ VecFx32 position;
    /* 0x00C */ u16 angle;
    /* 0x00E */ u8 unk_00E[0x36 - 0xE];
    /* 0x036 */ u16 interactionEnabled;
    /* 0x038 */ u8 unk_038[0x68 - 0x38];
    /* 0x068 */ fx32 interactionRange;
    /* 0x06C */ u8 unk_06C[0x7C - 0x6C];
    /* 0x07C */ u16 angleCopy;
    /* 0x07E */ u8 unk_07E[0x98 - 0x7E];
    /* 0x098 */ StoryActorModel *model;
    /* 0x09C */ u8 unk_09C[0xB8 - 0x9C];
    /* 0x0B8 */ StoryActorModel *secondaryModel;
    /* 0x0BC */ u8 unk_0BC[0x100 - 0xBC];
    /* 0x100 */ VecFx32 destination;
    /* 0x10C */ u8 unk_10C[0x378 - 0x10C];
    /* 0x378 */ s32 waitRequested;
    /* 0x37C */ u8 unk_37C[0x3E8 - 0x37C];
    /* 0x3E8 */ fx32 markerY;
    /* 0x3EC */ fx32 markerX;
    /* 0x3F0 */ fx32 markerZ;
} StoryActor;

void StoryActor_SetPosition(s32 slot, fx32 x, fx32 y, fx32 z);
VecFx32 *StoryActor_GetPosition(s32 slot, VecFx32 *position);
void StoryActor_SetDestination(s32 slot, VecFx32 *destination);
void StoryActor_ResetDestination(s32 slot);
void StoryActor_SetAngle(s32 slot, s32 angle);
u16 StoryActor_GetAngle(s32 slot);

void StoryActor_ShowMarker(s32 slot, BOOL show);
void StoryActor_SetMarkerHeight(s32 slot, fx32 height);
void StoryActor_SetMarkerOffset(s32 slot, fx32 x, fx32 y, fx32 z);
void StoryActor_SetInteractionRange(s32 slot, fx32 range);

void Story_SaveActorPositions(s32 restoreMode);
void Story_LoadActorPositions(void);
void Story_RestoreActorModels(void);

#endif // OV031_STORY_ACTOR_H
