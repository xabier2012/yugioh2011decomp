#ifndef FUNCTIONS_H
#define FUNCTIONS_H

// Functions that no decompiled file defines yet and that more than one source file calls.
// They are declared once, here, so that every caller is compiled against the same signature:
// the build uses `-w off`, and two local prototypes that disagree would go unnoticed.
// A prototype moves to its own file's header when that file is decompiled.
// Sorted by address.

#include "types.h"

// Game code
void *func_02016468(s32 size, s32 align, s32 arg2);
void func_020164dc(void *ptr);
void *func_020168e8(const char *path, s32 arg1, s32 arg2);
void func_02016aa8(void *ptr);
s32 func_02016c98(const char *str, const char *sub);
void func_020189b8(s32 arg0, s32 arg1, s32 arg2);
s32 func_0201a428(s32 arg0);
BOOL func_0201b36c(s32 flag);
const char *func_0202b64c(s32 id);

// Library code, not identified yet
s32 func_020508f0(char *dst, const char *fmt, ...); // sprintf-like
void func_02082cf8(u16 color, s32 alpha, s32 depth, s32 polygonId, BOOL fog);
void func_020894c8(u32 value, void *dest, u32 size);
void func_02094b14(char *dst, const char *src);

#endif // FUNCTIONS_H
