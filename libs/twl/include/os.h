#ifndef TWL_OS_H
#define TWL_OS_H

// TwlSDK OS functions, declared from what the binary shows (docs/arm9_main.md). Only the ones
// that decompiled code calls.

#include "types.h"

// Lock IDs 0x40-0x7F for the card and cartridge buses. OS_GetLockID returns -3 when none is
// free.
s32 OS_GetLockID(void);
void OS_ReleaseLockID(u16 lockId);

// sprintf. The formatter behind it is the game's own OS_VSNPrintf (0x02007690), not the SDK's.
s32 OS_SPrintf(char *dest, const char *format, ...);

// Data cache: writes back the lines that cover `size` bytes from `addr` (ARM code).
void DC_StoreRange(const void *addr, u32 size);

#endif // TWL_OS_H
