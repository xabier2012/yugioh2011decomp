#ifndef OV031_STORY_FIELD_H
#define OV031_STORY_FIELD_H

#include "ov028/story_model.h"
#include "types.h"

enum {
    FIELD_WAIT_ACTOR = 0,
    FIELD_RUNNING = 1,
    FIELD_CHOICE = 2,
    FIELD_WAIT = 5,
    FIELD_CAPTION = 14
};

typedef struct {
    /* 0x000 */ u8 unk_000[0x18];
    /* 0x018 */ StoryActorModel *interactionMarker;
    /* 0x01C */ u8 unk_01C[0xC8 - 0x1C];
    /* 0x0C8 */ s32 mode;
    /* 0x0CC */ u8 unk_0CC[0xE4 - 0xCC];
    /* 0x0E4 */ s32 waitTicks;
    /* 0x0E8 */ u8 unk_0E8[0x58C - 0xE8];
    /* 0x58C */ s32 unk_58C;
    /* 0x590 */ u8 unk_590[0x108];
    /* 0x698 */ s32 choiceCount;
    /* 0x69C */ s32 choiceCursor;
    /* 0x6A0 */ u8 unk_6A0[0x6C0 - 0x6A0];
    /* 0x6C0 */ s8 waitHold;
    /* 0x6C1 */ u8 unk_6C1[0x768 - 0x6C1];
    /* 0x768 */ s32 track;
    /* 0x76C */ u8 unk_76C[0x7BC - 0x76C];
    /* 0x7BC */ u16 speakerColumns[5][3];
} StoryFieldState;

extern StoryFieldState data_ov031_021bcb24;

void Story_SetWaitMode(s32 mode);
s32 Story_GetWaitMode(void);
void Story_UpdateWait(void);

void StoryChoice_Open(const s32 *args);
void StoryChoice_OpenWithStars(const s32 *args);

#endif // OV031_STORY_FIELD_H
