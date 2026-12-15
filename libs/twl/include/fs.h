#ifndef TWL_FS_H
#define TWL_FS_H

#include "types.h"

#define FS_PROCESSOR_ARM9 0
#define FS_DMA_NOT_USE (-1)

BOOL FS_UnloadOverlay(s32 processor, s32 id);
s32 FS_SetDefaultDMA(s32 channel);
u32 FS_LoadTable(void *buffer, u32 size);

#endif // TWL_FS_H
