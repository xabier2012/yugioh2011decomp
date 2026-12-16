#pragma thumb on

#include "array.h"
#include "mi.h"
#include "variables.h"

// The first probe runs before the bounds check. Callers must supply at least one record.
s32 Array_FindFirst(const void *key, const void *base, u16 count, u16 size, ArrayCompare compare) {
    const u8 *data = base;
    s32 low = 0;
    s32 high = count - 1;
    s32 index;
    const u8 *entry;
    s32 order;

    do {
        index = (high + low) / 2;
        entry = data + size * index;
        order = compare(key, entry);
        if (order == 0) {
            s32 previous = index - 1;
            while (entry > data && compare(key, data + size * previous) == 0) {
                entry = data + size * previous--;
            }
            gGameState.lastSearchMidpoint = previous + 1;
            return previous + 1;
        }
        if (order < 0) {
            high = index - 1;
        } else {
            low = index + 1;
        }
    } while (high >= low);
    gGameState.lastSearchMidpoint = index;
    return count;
}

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
