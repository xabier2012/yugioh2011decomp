// .pac index cache, part 3: initialization (see pac_block.c).
#pragma thumb on

#include "pac.h"

void Pac_Init(void) {
    s32 i;

    sPacCache.blocks = sPacBlocks;
    for (i = 0; i < PAC_BLOCK_COUNT; i++) {
        sPacBlockUsed[i] = FALSE;
    }
    for (i = 0; i < PAC_INDEX_COUNT; i++) {
        sPacIndexes[i].hash = -1;
    }
    sPacCache.useCounter = 0;
}
