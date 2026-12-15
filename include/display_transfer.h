#ifndef DISPLAY_TRANSFER_H
#define DISPLAY_TRANSFER_H

#include "types.h"

void Display_ReleaseTransfer(s32 i);
void Display_ClearTransfers(void);
s32 Display_FindFreeTransfer(void);
void Display_QueueObjExtPalette(void *source, u32 offset, u32 size);
void Display_QueueOwnedObjExtPalette(void *source, u32 offset, u32 size, void *allocation);
void Display_QueueOwnedBgExtPalette(void *source, u32 offset, u32 size, void *allocation);
BOOL Display_RunNextTransfer(s32 *index, s32 *textureCount);

#endif // DISPLAY_TRANSFER_H
