#ifndef OV031_STORY_VM_H
#define OV031_STORY_VM_H

#include "types.h"

// View from the VM base. Interior symbols such as gStoryVmStatus remain separate.
typedef struct {
    /* 0x00 */ u8 unk_00[0x28];
    /* 0x28 */ u8 *data;
    /* 0x2C */ const u8 *code;
    /* 0x30 */ u8 unk_30[0x18];
    /* 0x48 */ u16 pc;
} StoryVm;

extern StoryVm gStoryVmBase;

void *StoryVm_ResolveData(s32 offset);
u16 StoryVm_ReadData16(s32 offset);
u8 StoryVm_FetchByte(void);
u16 StoryVm_FetchHalfword(void);
u16 StoryVm_ReadHalfword(const u8 *bytes);
void StoryVm_WriteHalfword(u8 *bytes, s32 value);

#endif // OV031_STORY_VM_H
