#ifndef TWL_MI_H
#define TWL_MI_H

// TwlSDK memory functions, declared from what the binary shows (docs/arm9_main.md). Only the
// ones that decompiled code calls.

#include "types.h"

void MI_CpuFill8(void *dest, u8 data, u32 size);

#endif // TWL_MI_H
