#ifndef FORMAT_H
#define FORMAT_H

#include "types.h"

// OS_VSNPrintf tracks the logical address even after the output buffer fills.
typedef struct FormatBuffer {
    /* 0x00 */ u32 remaining;
    /* 0x04 */ u32 cursor;
} FormatBuffer;

s32 OS_VSNPrintf(char *dest, u32 capacity, const char *format, char *args);

void Format_WriteByte(FormatBuffer *out, char value);
void Format_Pad(FormatBuffer *out, char value, s32 count);
void Format_WriteString(FormatBuffer *out, const char *text, s32 count);

#endif // FORMAT_H
