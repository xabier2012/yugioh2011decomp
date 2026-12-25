// Output helpers for the game's OS_VSNPrintf. The parser still links from the ROM.
#pragma thumb on

#include "format.h"

void Format_WriteByte(FormatBuffer *out, char value)
{
    if (out->remaining != 0) {
        *(char *)out->cursor = value;
        out->remaining--;
    }
    out->cursor++;
}

// Both loops test the length before entry and return with bx lr.
#pragma optimize_for_size off

void Format_Pad(FormatBuffer *out, char value, s32 count)
{
    u32 i;
    u32 length;

    if (count > 0) {
        length = out->remaining;
        if (length > (u32)count) {
            length = count;
        }
        for (i = 0; i < length; i++) {
            ((char *)out->cursor)[i] = value;
        }
        out->remaining -= length;
        out->cursor += count;
    }
}

void Format_WriteString(FormatBuffer *out, const char *text, s32 count)
{
    u32 i;
    u32 length;

    if (count > 0) {
        length = out->remaining;
        if (length > (u32)count) {
            length = count;
        }
        for (i = 0; i < length; i++) {
            ((char *)out->cursor)[i] = text[i];
        }
        out->remaining -= length;
        out->cursor += count;
    }
}

#pragma optimize_for_size reset
