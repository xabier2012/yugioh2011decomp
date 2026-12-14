#include "mi.h"
#include "types.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x20];
} UnkStruct_ov001_0214c29c;

extern UnkStruct_ov001_0214c29c data_ov001_0214c29c;

BOOL func_ov001_02142098(void) {
    MIi_CpuClearFast(0, &data_ov001_0214c29c, sizeof(UnkStruct_ov001_0214c29c));
    return TRUE;
}
