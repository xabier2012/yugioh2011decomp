#ifndef NTBG_H
#define NTBG_H

#include "types.h"

// Little-endian block tags read directly from the file.
#define NTBG_TAG_PALT 0x544C4150
#define NTBG_TAG_BGDT 0x54444742
#define NTBG_TAG_OBJD 0x444A424F

// Ntbg_FindBlock takes tags in reading order.
#define NTBG_PALT 0x50414C54
#define NTBG_BGDT 0x42474454
#define NTBG_OBJD 0x4F424A44

typedef struct {
    u32 signature;
    u16 byteOrder;
    u16 version;
    u32 fileSize;
    u16 headerSize;
    u16 blockCount;
} NtbgHeader;

typedef struct {
    u32 tag;
    u32 size;
} NtbgBlock;

typedef struct {
    NtbgBlock block;
    u32 colorCount;
} NtbgPalette;

typedef struct {
    NtbgBlock block;
    u8 mode;
    u8 unk_09;
    u8 stride;
    u8 unk_0B;
    u32 mapSize;
    u16 width;
    u16 height;
    u16 tileColumns;
    u16 tileRows;
    u32 tileSize;
} NtbgBackground;

typedef struct {
    NtbgBlock block;
    u8 mode;
    u8 shape;
    u8 stride;
    u8 unk_0B;
    u32 tableSize;
    u16 width;
    u16 height;
    u32 unk_14;
    u16 columns;
    u16 rows;
    u32 tileSize;
} NtbgObject;

typedef struct {
    /* 0x00 */ NtbgBlock block;
    /* 0x08 */ u8 format;
    /* 0x09 */ u8 widthShift;
    /* 0x0A */ u8 heightShift;
    /* 0x0B */ u8 unk_0B;
    /* 0x0C */ u16 width;
    /* 0x0E */ u16 height;
    /* 0x10 */ u32 dataSize;
} NttxImage;

// The file must contain the requested block for the pointer accessors below.
// FindBlock and GetPaletteSize return zero when the tag is absent.
NtbgBlock *Ntbg_FindBlock(void *file, u32 tag);
u32 Ntbg_GetPaletteSize(NtbgHeader *file);
u16 *Ntbg_GetMap(NtbgHeader *file);
u8 *Ntbg_GetBackgroundTiles(NtbgHeader *file);
u8 *Ntbg_GetObjectTiles(NtbgHeader *file);
u16 *Ntbg_GetPalette(NtbgHeader *file);

#endif // NTBG_H
