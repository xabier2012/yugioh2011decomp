#pragma thumb on

#include "types.h"

typedef struct {
    /* 0x0 */ s16 key;
    /* 0x2 */ s16 next;
} UnkStruct_0209bf8c;

extern const UnkStruct_0209bf8c data_0209bf8c[];

UnkStruct_0209bf8c *func_02022e44(s32 key, const UnkStruct_0209bf8c *table, s32 count, s32 size);

// Follows the chain of 'next' links starting at arg0 and reports whether it reaches arg1.
BOOL func_02022e98(s32 arg0, s32 arg1) {
    UnkStruct_0209bf8c *entry;

    if (arg0 == arg1) {
        return TRUE;
    }
    entry = func_02022e44(arg0, data_0209bf8c, 0x2E, sizeof(UnkStruct_0209bf8c));
    while (entry != NULL && entry->next != arg0) {
        if (entry->next == arg1) {
            return TRUE;
        }
        entry = func_02022e44(entry->next, data_0209bf8c, 0x2E, sizeof(UnkStruct_0209bf8c));
    }
    return FALSE;
}
