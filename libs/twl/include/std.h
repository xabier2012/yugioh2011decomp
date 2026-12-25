#ifndef TWL_STD_H
#define TWL_STD_H

// TwlSDK string functions (STD), declared from what the binary shows (docs/arm9_main.md).
// Only the ones that decompiled code calls. The game also uses the C library's own
// (libs/msl/include/string.h).

#include "types.h"

// strcpy, strcmp and strlen.
char *STD_CopyString(char *dest, const char *src);
s32 STD_CompareString(const char *a, const char *b);
s32 STD_GetStringLength(const char *text);

#endif // TWL_STD_H
