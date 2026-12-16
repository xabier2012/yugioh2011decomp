#ifndef NNSYS_FND_H
#define NNSYS_FND_H

// NitroSystem foundation library (NNS_Fnd): archives and allocators, declared from what the
// binary shows (docs/arm9_main.md). Only what decompiled code uses.

#include "types.h"

// A NARC file in memory, mounted as an archive of the file system.
typedef struct {
    /* 0x00 */ u8 fsArchive[0x5C]; // the archive the file system registers
    /* 0x5C */ void *narc;         // the file
    /* 0x60 */ void *fatBlock;     // its "BTAF" block
    /* 0x64 */ void *fileImage;    // the contents of its "GMIF" block
} NNSFndArchive; // size 0x68

// Mounts the NARC file at `narc` under `name`, so that its files open as "<name>:/<path>".
BOOL NNS_FndMountArchive(NNSFndArchive *archive, const char *name, void *narc);
BOOL NNS_FndUnmountArchive(NNSFndArchive *archive);
// The address in memory of a file of a mounted archive, or NULL.
void *NNS_FndGetArchiveFileByName(const char *path);

// An allocator: a table of an alloc and a free function, the heap they work on and two
// parameters for them.
typedef struct {
    /* 0x0 */ const void *funcs;
    /* 0x4 */ void *heap;
    /* 0x8 */ u32 param1; // expanded heap: the alignment
    /* 0xC */ u32 param2;
} NNSFndAllocator; // size 0x10

void NNS_FndInitAllocatorForExpHeap(NNSFndAllocator *allocator, void *heap, s32 alignment);

// Only the upper bound is needed to route a block to its owning heap.
typedef struct {
    /* 0x00 */ u8 unk_00[0x1C];
    /* 0x1C */ void *end;
} NNSFndHeapHeader;

typedef void (*NNSFndHeapVisitor)(void *block, void *heap, u32 userData);

void *NNS_FndCreateExpHeapEx(void *start, u32 size, u16 flags);
void NNS_FndDestroyExpHeap(void *heap);
void *NNS_FndAllocFromExpHeapEx(void *heap, u32 size, s32 alignment);
void NNS_FndFreeToExpHeap(void *heap, void *block);
u16 NNS_FndSetGroupIDForExpHeap(void *heap, u16 group);
void NNS_FndVisitAllocatedForExpHeap(void *heap, NNSFndHeapVisitor visitor, u32 userData);
u16 NNS_FndGetGroupIDForMBlockExpHeap(const void *block);

#endif // NNSYS_FND_H
