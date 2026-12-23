#ifndef TWL_MI_H
#define TWL_MI_H

// TwlSDK memory functions, declared from what the binary shows (docs/arm9_main.md). Only the
// ones that decompiled code calls.

#include "types.h"

// Fill `size` bytes at `dest` with `data`, one 16-bit or 32-bit unit at a time. The Fast one
// writes 32 bytes per step and then single words.
void MIi_CpuClear16(u16 data, void *dest, u32 size);
void MIi_CpuClear32(u32 data, void *dest, u32 size);
void MIi_CpuClearFast(u32 data, void *dest, u32 size);
void MIi_CpuCopy16(const void *src, void *dest, u32 size);
void MIi_CpuCopy32(const void *src, void *dest, u32 size);
void MIi_CpuCopyFast(const void *src, void *dest, u32 size);

// Byte fill and byte copy for any alignment. They never write a single byte: an odd first or
// last byte is merged into a 16-bit write.
void MI_CpuFill8(void *dest, u8 data, u32 size);
void MI_CpuCopy8(const void *src, void *dest, u32 size);

// Expand an LZ stream with byte writes.
void MI_UncompressLZ8(const void *src, void *dest);

#endif // TWL_MI_H
