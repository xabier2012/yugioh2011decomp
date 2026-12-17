// Block lookup and in-place access to NTBG maps, tiles and colors.
#pragma thumb on

#include "ntbg.h"

#define NTBG_PALT 0x50414C54
#define NTBG_BGDT 0x42474454
#define NTBG_OBJD 0x4F424A44

#define SWAP16(value) ((u16)((u8)((value) >> 8) | ((u8)(value) << 8)))
#define SWAP_TAG(tag) (SWAP16((u16)(((tag) >> 16) & 0xFFFF)) | ((u32)SWAP16((u16)(tag)) << 16))

// Callers spell tags in reading order. The file stores the four bytes verbatim.
NtbgBlock *Ntbg_FindBlock(void *file, u32 tag) {
    const NtbgHeader *header = file;
    s32 count = header->blockCount;
    s32 i;

    file = (u8 *)file + header->headerSize;

    for (i = 0; i < count; i++) {
        NtbgBlock *block = file;
        if (block->tag == SWAP_TAG(tag)) {
            return block;
        }
        file = (u8 *)file + block->size;
    }
    return NULL;
}

u32 Ntbg_GetPaletteSize(NtbgHeader *file) {
    NtbgPalette *palette = (NtbgPalette *)Ntbg_FindBlock(file, NTBG_PALT);
    if (palette != NULL) {
        return palette->colorCount * sizeof(u16);
    }
    return 0;
}

u16 *Ntbg_GetMap(NtbgHeader *file) {
    NtbgBackground *bg = (NtbgBackground *)Ntbg_FindBlock(file, NTBG_BGDT);
    return (u16 *)(bg + 1);
}

u8 *Ntbg_GetBackgroundTiles(NtbgHeader *file) {
    NtbgBackground *bg = (NtbgBackground *)Ntbg_FindBlock(file, NTBG_BGDT);
    return (u8 *)(bg + 1) + ((bg->mapSize + 3) & ~3);
}

u8 *Ntbg_GetObjectTiles(NtbgHeader *file) {
    NtbgObject *obj = (NtbgObject *)Ntbg_FindBlock(file, NTBG_OBJD);
    return (u8 *)(obj + 1) + ((obj->tableSize + 3) & ~3);
}

u16 *Ntbg_GetPalette(NtbgHeader *file) {
    NtbgPalette *palette = (NtbgPalette *)Ntbg_FindBlock(file, NTBG_PALT);
    return (u16 *)(palette + 1);
}
