#ifndef ROM_FILE_H
#define ROM_FILE_H

// Files read straight from the cartridge ROM (src/main/rom_file.c): a file is a ROM offset,
// a size and a position.

#include "types.h"

typedef struct {
    /* 0x0 */ u32 romOffset;
    /* 0x4 */ u32 size;
    /* 0x8 */ u32 pos;
} RomFile;

enum {
    ROM_FILE_SEEK_SET,
    ROM_FILE_SEEK_CUR,
    ROM_FILE_SEEK_END
};

void RomFile_Init(RomFile *file);
BOOL RomFile_Open(RomFile *file, const char *path);
BOOL RomFile_Close(RomFile *file);
BOOL RomFile_Seek(RomFile *file, s32 offset, s32 whence);
u32 RomFile_GetSize(RomFile *file);
s32 RomFile_Read(RomFile *file, void *dest, u32 size);
s32 RomFile_ReadRange(const char *path, s32 offset, u32 size, void *dest);

BOOL RomFile_Exists(const char *path);

// Fills in the offset and size on a PAC hit. Leaves the position alone.
BOOL RomFile_Lookup(const char *path, RomFile *file);

#endif // ROM_FILE_H
