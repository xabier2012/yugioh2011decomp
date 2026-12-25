#ifndef FILE_H
#define FILE_H

#include "rom_file.h"

#define FILE_PATH_SIZE 256

typedef struct {
    /* 0x00 */ const char *marker;
    /* 0x04 */ s32 heapMode;
    /* 0x08 */ const char *unk_08;
    /* 0x0C */ const char *languages[8];
} FileSettings;

extern FileSettings gFileSettings;

const char *File_OpenLocalized(RomFile *file, const char *path, char *buffer);
void *File_Load(const char *path, s32 align, s32 group);
void File_ReadPart(const char *path, void *dest, s32 offset, s32 size);
void File_CopyPart(const char *path, void *dest, s32 offset, s32 size);
void File_Free(void *ptr);
s32 File_LoadInto(const char *path, void *result, s32 capacity);
s32 File_GetStoredSize(const char *path);
s32 File_GetExpandedSize(const char *path);
s32 Str_Length(const char *str);
s32 Str_Find(const char *str, const char *sub);

#endif // FILE_H
