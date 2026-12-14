#include "functions.h"
#include "mi.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x64];
} UnkStruct_ov001_0214c22c;

extern UnkStruct_ov001_0214c22c data_ov001_0214c22c;

BOOL func_ov001_02141708(void) {
    MIi_CpuClear32(0, &data_ov001_0214c22c, sizeof(UnkStruct_ov001_0214c22c));
    return TRUE;
}
