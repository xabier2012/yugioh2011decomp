// .pac index cache, part 1: bounded string helpers and the block pool.
// pac_block.c, pac_path.c and pac_init.c were one source file; Pac_TakeBlock,
// Pac_GetIndex and RomFile_Lookup, which sit between them, do not match yet.
#pragma thumb on

#include "pac.h"

// Copies src into dest (size bytes, terminator included); -1 if it did not fit.
s32 Pac_StrCopy(char *dest, s32 size, const char *src) {
    s32 n = 0;
    char c;

    while ((c = *src) != 0) {
        n++;
        *dest++ = c;
        src++;
        if (n >= size) {
            *--dest = 0;
            return -1;
        }
    }
    *dest = 0;
    return n;
}

// Appends src to dest (size bytes in all); -1 if it did not fit.
s32 Pac_StrAppend(char *dest, s32 size, const char *src) {
    s32 n = 0;
    char c;

    while (*dest != 0) {
        n++;
        dest++;
        if (n >= size) {
            return -1;
        }
    }
    while ((c = *src) != 0) {
        n++;
        *dest++ = c;
        src++;
        if (n >= size) {
            *--dest = 0;
            return -1;
        }
    }
    *dest = 0;
    return n;
}

void *Pac_AllocBlock(void) {
    u8 index = Pac_TakeBlock();

    return data_02112488.blocks + index * PAC_BLOCK_SIZE;
}

void Pac_FreeNameBlock(PacNameBlock *block) {
    data_0211249c[((u8 *)block - data_02112488.blocks) / PAC_BLOCK_SIZE] = FALSE;
}

void Pac_FreeTableBlock(PacTableBlock *block) {
    data_0211249c[((u8 *)block - data_02112488.blocks) / PAC_BLOCK_SIZE] = FALSE;
}

PacNameBlock *Pac_NextNameBlock(PacNameBlock *block) {
    if (block->next == PAC_BLOCK_NONE) {
        return NULL;
    }
    return (PacNameBlock *)(data_02112488.blocks + block->next * PAC_BLOCK_SIZE);
}

PacTableBlock *Pac_NextTableBlock(PacTableBlock *block) {
    if (block->next == PAC_BLOCK_NONE) {
        return NULL;
    }
    return (PacTableBlock *)(data_02112488.blocks + block->next * PAC_BLOCK_SIZE);
}
