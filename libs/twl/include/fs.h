#ifndef TWL_FS_H
#define TWL_FS_H

#include "types.h"

#define FS_PROCESSOR_ARM9 0
#define FS_DMA_NOT_USE (-1)

typedef struct {
    /* 0x00 */ u32 id;
    /* 0x04 */ u32 address;
    /* 0x08 */ u32 size;
    /* 0x0C */ u32 bss;
    /* 0x10 */ u8 unk_10[0x2C - 0x10];
} FSOverlayInfo;

BOOL FS_LoadOverlayInfo(FSOverlayInfo *info, s32 processor, s32 id);
BOOL FS_UnloadOverlay(s32 processor, s32 id);
s32 FS_SetDefaultDMA(s32 channel);
u32 FS_LoadTable(void *buffer, u32 size);

#endif // TWL_FS_H
