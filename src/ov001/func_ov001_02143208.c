#include "types.h"

void func_ov001_02144acc(void *arg0, s32 index);

BOOL func_ov001_02143208(void *arg0) {
    s32 i;

    for (i = 0; i < 5; i++) {
        func_ov001_02144acc(arg0, i);
    }
    return TRUE;
}
