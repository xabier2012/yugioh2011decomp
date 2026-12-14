// .pac index cache, part 3: initialization (see pac_block.c).
#pragma thumb on

#include "pac.h"

void Pac_Init(void) {
    s32 i;

    data_02112488.blocks = data_0211279c;
    for (i = 0; i < PAC_BLOCK_COUNT; i++) {
        data_0211249c[i] = FALSE;
    }
    for (i = 0; i < PAC_INDEX_COUNT; i++) {
        data_0211259c[i].hash = -1;
    }
    data_02112488.useCounter = 0;
}
