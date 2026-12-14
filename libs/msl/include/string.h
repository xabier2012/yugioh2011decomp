#ifndef MSL_STRING_H
#define MSL_STRING_H

// C library (MSL) string functions, declared from what the binary shows (docs/arm9_main.md).
// Only the ones that decompiled code calls.

#include "types.h"

void *memcpy(void *dest, const void *src, u32 size);
void *memset(void *dest, s32 value, u32 size);
u32 strlen(const char *str);
char *strcpy(char *dest, const char *src);
char *strncpy(char *dest, const char *src, u32 n);
s32 strcmp(const char *a, const char *b);

#endif // MSL_STRING_H
