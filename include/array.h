#ifndef ARRAY_H
#define ARRAY_H

#include "types.h"

typedef s32 (*ArrayCompare)(const void *, const void *);

s32 Array_FindFirst(const void *key, const void *base, u16 count, u16 size, ArrayCompare compare);
u16 Array_RemoveAdjacentDuplicates(void *base, u16 count, u16 size, ArrayCompare compare);
u32 Bits_CountSet(u32 value);

#endif // ARRAY_H
