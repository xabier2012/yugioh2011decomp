// Files read straight from the cartridge ROM: a file is a ROM offset, a size and a position.
// RomFile_Lookup (not decompiled yet) fills in the offset and size from the game's own file
// table, using the path.
#pragma thumb on

#include "rom_file.h"

// SDK (identified from the binary, see docs/arm9_main.md).
#define OS_LOCK_ID_ERROR (-3)
void MI_CpuFill8(void *dest, u8 data, u32 size);
s32 OS_GetLockID(void);
void OS_ReleaseLockID(u16 lockId);
void CARD_LockRom(u16 lockId);
void CARD_UnlockRom(u16 lockId);
void CARDi_ReadRom(u32 dma, u32 src, void *dest, u32 size, void *callback, void *arg, BOOL async);

void RomFile_Init(RomFile *file) {
    MI_CpuFill8(file, 0, sizeof(RomFile));
}

BOOL RomFile_Open(RomFile *file, const char *path) {
    return RomFile_Lookup(path, file);
}

BOOL RomFile_Close(RomFile *file) {
    return TRUE;
}

// Moves the position like fseek; FALSE if it ends up past the end of the file.
BOOL RomFile_Seek(RomFile *file, s32 offset, s32 whence) {
    switch (whence) {
    case ROM_FILE_SEEK_SET:
        file->pos = 0;
        break;
    case ROM_FILE_SEEK_CUR:
        break;
    case ROM_FILE_SEEK_END:
        file->pos = file->size;
        break;
    }
    file->pos += offset;
    if (file->pos > file->size) {
        return FALSE;
    }
    return TRUE;
}

u32 RomFile_GetSize(RomFile *file) {
    return file->size;
}

// Reads size bytes at the current position (without moving it); returns size, or -1.
s32 RomFile_Read(RomFile *file, void *dest, u32 size) {
    u32 pos = file->pos;
    BOOL result;
    s32 lockId = OS_GetLockID();

    if (lockId == OS_LOCK_ID_ERROR) {
        result = FALSE;
    } else {
        CARD_LockRom(lockId);
        CARDi_ReadRom(2, file->romOffset + pos, dest, size, NULL, NULL, FALSE);
        CARD_UnlockRom(lockId);
        OS_ReleaseLockID(lockId);
        result = TRUE;
    }
    if (result == TRUE) {
        return size;
    }
    return -1;
}
