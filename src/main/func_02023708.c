#pragma thumb on

#include "types.h"

typedef struct {
    /* 0x0 */ s16 unk_0;
    /* 0x2 */ s16 unk_2;
} UnkStruct_0209c2f4;

extern const UnkStruct_0209c2f4 data_0209c2f4[];

BOOL func_02023d48(s32 arg0);

s32 func_02023708(s32 arg0) {
    s32 i;

    if (func_02023d48(arg0) == FALSE) {
        for (i = 0; i < 0x9E; i++) {
            if (arg0 == data_0209c2f4[i].unk_2) {
                return i + 0xDAD - ((i + 0xDAD > 0xDAD + 0x63) ? 200 : 0);
            }
        }
    }
    return 0;
}
