// Localized cartridge paths, raw reads and whole-file or streaming LZ decompression.
#pragma thumb on

#include "file.h"

#include "functions.h"
#include "mi.h"
#include "os.h"
#include "rom_file.h"
#include "save.h"
#include "string.h"
#include "variables.h"

#define FILE_LANGUAGE_ENGLISH 1

char gFileLZMarker[] = ".LZ";

// Largest allocation available at the requested alignment.
s32 func_0207c488(void *heap, s32 align);

// Opaque state shared by the streaming decoder calls.
typedef struct {
    /* 0x00 */ u32 words[5];
} FileLZContext;
void func_0208a024(FileLZContext *context, void *dest, const u32 *header);
s32 func_0208a048(FileLZContext *context, const void *src, u32 size);

BOOL RomFile_Exists(const char *path) {
    RomFile file;
    BOOL opened;

    RomFile_Init(&file);
    opened = RomFile_Open(&file, path);
    if (opened) {
        RomFile_Close(&file);
    }
    return opened;
}

// Replace the first language marker in a copy and retry in English on failure.
const char *File_OpenLocalized(RomFile *file, const char *path, char *buffer) {
    s32 marker = Str_Find(path, gFileSettings.marker);
    BOOL opened;

    if (marker != -1) {
        strcpy(buffer, path);
        path = buffer;
        buffer[marker] = gFileSettings.languages[SAVE_PROFILE->language][0];
    }
    RomFile_Init(file);
    opened = RomFile_Open(file, path);
    if (!opened && marker != -1) {
        buffer[marker] = gFileSettings.languages[FILE_LANGUAGE_ENGLISH][0];
        opened = RomFile_Open(file, path);
    }
    if (!opened) {
        path = NULL;
    }
    return path;
}

// The allocating loader assumes the open succeeded, unlike File_LoadInto.
void *File_Load(const char *path, s32 align, s32 group) {
    char buffer[FILE_PATH_SIZE];
    RomFile file;
    void **heap;
    BOOL compressed;

    if (gOverlayState.secondaryHeapEnabled && gOverlayState.currentHeap && gOverlayState.secondaryHeap != NULL) {
        heap = &gOverlayState.secondaryHeap;
    } else {
        heap = &gOverlayState.heap;
    }
    path = File_OpenLocalized(&file, path, buffer);
    compressed = Str_Find(path, gFileLZMarker) != -1;
    if (compressed) {
        FileLZContext context;
        void *result;
        s32 size;
        u32 header;
        s32 available;
        void *src;
        s32 offset;

        size = RomFile_GetSize(&file);
        offset = sizeof(header);
        RomFile_Read(&file, &header, sizeof(header));
        DC_StoreRange(&header, sizeof(header));
        result = Heap_Alloc(header >> 8, align, group);
        available = func_0207c488(*heap, 4);
        if (available >= size) {
            src = Heap_Alloc(size, align, group);
            RomFile_Seek(&file, 0, ROM_FILE_SEEK_SET);
            RomFile_Read(&file, src, size);
            RomFile_Close(&file);
            MI_UncompressLZ8(src, result);
            Heap_Free(src);
        } else {
            s32 capacity = available > size - sizeof(header) ? size - sizeof(header) : available;

            src = Heap_Alloc(capacity, align, group);
            func_0208a024(&context, result, &header);
            while (offset < size) {
                s32 count = capacity > size - offset ? size - offset : capacity;

                RomFile_Seek(&file, offset, ROM_FILE_SEEK_SET);
                RomFile_Read(&file, src, count);
                DC_StoreRange(src, count);
                func_0208a048(&context, src, count);
                offset += count;
            }
            RomFile_Close(&file);
            Heap_Free(src);
        }
        DC_FlushRange(result, header >> 8);
        return result;
    } else {
        s32 size = RomFile_GetSize(&file);
        void *result;

        result = Heap_Alloc(size, align, group);
        RomFile_Read(&file, result, size);
        RomFile_Close(&file);
        DC_FlushRange(result, size);
        return result;
    }
}

void File_ReadPart(const char *path, void *dest, s32 offset, s32 size) {
    char buffer[FILE_PATH_SIZE];
    RomFile file;

    File_OpenLocalized(&file, path, buffer);
    RomFile_Seek(&file, offset, ROM_FILE_SEEK_SET);
    DC_FlushRange(dest, size);
    RomFile_Read(&file, dest, size);
    RomFile_Close(&file);
}

// Copy a range after expanding the entire file.
void File_CopyPart(const char *path, void *dest, s32 offset, s32 size) {
    u8 *data = File_Load(path, 4, 0);

    MI_CpuCopy8(data + offset, dest, size);
    Heap_Free(data);
}

void File_Free(void *ptr) {
    Heap_Free(ptr);
}

// Read into caller storage and return the expanded byte count, or zero on open failure.
// Both callers pass a byte count. The reader never checks it before writing.
s32 File_LoadInto(const char *path, void *result, s32 capacity) {
    char buffer[FILE_PATH_SIZE];
    RomFile file;
    void **heap;
    BOOL compressed;

    if (gOverlayState.secondaryHeapEnabled && gOverlayState.currentHeap && gOverlayState.secondaryHeap != NULL) {
        heap = &gOverlayState.secondaryHeap;
    } else {
        heap = &gOverlayState.heap;
    }
    path = File_OpenLocalized(&file, path, buffer);
    if (!path) {
        return 0;
    }
    compressed = Str_Find(path, gFileLZMarker) != -1;
    if (compressed) {
        FileLZContext context;
        s32 size;
        u32 header;
        s32 available;
        void *src;
        s32 offset;

        size = RomFile_GetSize(&file);
        offset = sizeof(header);
        RomFile_Read(&file, &header, sizeof(header));
        DC_StoreRange(&header, sizeof(header));
        available = func_0207c488(*heap, 4);
        if (available >= size) {
            src = Heap_Alloc(size, 4, 0);
            RomFile_Seek(&file, 0, ROM_FILE_SEEK_SET);
            RomFile_Read(&file, src, size);
            RomFile_Close(&file);
            MI_UncompressLZ8(src, result);
            Heap_Free(src);
        } else {
            s32 capacity = available > size - sizeof(header) ? size - sizeof(header) : available;

            src = Heap_Alloc(capacity, 4, 0);
            func_0208a024(&context, result, &header);
            while (offset < size) {
                s32 count = capacity > size - offset ? size - offset : capacity;

                RomFile_Seek(&file, offset, ROM_FILE_SEEK_SET);
                RomFile_Read(&file, src, count);
                DC_StoreRange(src, count);
                func_0208a048(&context, src, count);
                offset += count;
            }
            RomFile_Close(&file);
            Heap_Free(src);
        }
        DC_StoreRange(result, header >> 8);
        return header >> 8;
    } else {
        s32 size = RomFile_GetSize(&file);

        RomFile_Read(&file, result, size);
        RomFile_Close(&file);
        DC_StoreRange(result, size);
        return size;
    }
}

s32 File_GetStoredSize(const char *path) {
    RomFile file;

    RomFile_Init(&file);
    if (RomFile_Open(&file, path)) {
        s32 size = RomFile_GetSize(&file);
        RomFile_Close(&file);
        return size;
    }
    return 0;
}

// Only the LZ path reports a size here. Neither path closes the file.
s32 File_GetExpandedSize(const char *path) {
    char buffer[FILE_PATH_SIZE];
    RomFile file;
    u32 header;
    BOOL compressed;

    path = File_OpenLocalized(&file, path, buffer);
    compressed = Str_Find(path, gFileLZMarker) != -1;
    if (compressed) {
        RomFile_GetSize(&file);
        RomFile_Read(&file, &header, sizeof(header));
        DC_StoreRange(&header, sizeof(header));
        return header >> 8;
    }
    return -1;
}

s32 Str_Length(const char *str) {
    s32 length = 0;

    while (*str++) {
        length++;
    }
    return length;
}

// An empty substring matches only at the terminating zero.
s32 Str_Find(const char *str, const char *sub) {
    s32 length = Str_Length(sub);
    s32 count = Str_Length(str);
    s32 i, j;
    BOOL mismatch;

    for (i = 0; i < count - length + 1; i++) {
        if (*sub == str[i]) {
            mismatch = FALSE;
            for (j = 0; j < length; j++) {
                if (str[i + j] != sub[j]) {
                    mismatch = TRUE;
                    break;
                }
            }
            if (!mismatch) {
                return i;
            }
        }
    }
    return -1;
}
