#pragma thumb on

#include "functions.h"

typedef struct {
    /* 0x00 */ u16 count;
} UnkStruct_0201d974;

typedef struct {
    /* 0x00 */ u8 unk_00[0x58];
} UnkStruct_0201d974_Elem;

void *func_0203e328(UnkStruct_0201d974 *arg0, u16 index);
void func_02040350(UnkStruct_0201d974_Elem *dst, void *src, s32 arg2);

void func_0201d974(UnkStruct_0201d974 *arg0, s32 arg1, UnkStruct_0201d974_Elem **out) {
    UnkStruct_0201d974_Elem *elem;
    s32 i;

    elem = func_02016468(arg0->count * sizeof(UnkStruct_0201d974_Elem), 4, 0);
    *out = elem;
    i = 0;
    // A for loop matches too unless the file is built with -ipa file, which adds a count > 0
    // guard before it.
    while (i < arg0->count) {
        func_02040350(elem, func_0203e328(arg0, i), arg1);
        i++;
        elem++;
    }
}
