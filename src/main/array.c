#pragma thumb on

#include "mi.h"
#include "types.h"

typedef s32 (*ArrayCompare)(const void *, const void *);

u16 Array_RemoveAdjacentDuplicates(void *base, u16 count, u16 size, ArrayCompare compare) {
    u8 *data = base;
    s32 j;
    s32 i = 0;

    while (i < count - 1) {
        if (compare(data + size * i, data + size * (i + 1)) == 0) {
            for (j = i + 1; j < count - 1; j++) {
                MI_CpuCopy8(data + size * (j + 1), data + size * j, size);
            }
            count--;
        } else {
            i++;
        }
    }
    return count;
}

u32 Bits_CountSet(u32 value) {
    value = ((value & 0xAAAAAAAA) >> 1) + (value & 0x55555555);
    value = ((value & 0xCCCCCCCC) >> 2) + (value & 0x33333333);
    value = ((value & 0xF0F0F0F0) >> 4) + (value & 0x0F0F0F0F);
    value = ((value & 0xFF00FF00) >> 8) + (value & 0x00FF00FF);
    return ((value & 0xFFFF0000) >> 16) + (value & 0x0000FFFF);
}
