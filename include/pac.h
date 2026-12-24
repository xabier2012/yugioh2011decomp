#ifndef PAC_H
#define PAC_H

// The game's cache of .pac archive indexes (Data_arc_pac/<dir>.pac, see docs/formats/pac.md).
// The name and table areas of each archive are kept in a pool of 0x200-byte blocks; the
// blocks of one archive are chained through their first field.

#include "types.h"

#define PAC_BLOCK_SIZE 0x200
#define PAC_BLOCK_COUNT 0x40
#define PAC_BLOCK_NONE 0xFF
#define PAC_INDEX_COUNT 0x20
#define PAC_PATH_SIZE 0x80

// Each sequence of variable-length name records ends with a zero length byte.
typedef struct {
    /* 0x0 */ u8 length;
    /* 0x1 */ u8 check;
    /* 0x2 */ char name[];
} PacNameRecord;

// The archive's name area. In memory, the first field links the blocks of one archive.
typedef struct {
    /* 0x0 */ u16 next; // file: table offset if names and table share a block, else 0
    /* 0x2 */ u8 blockCount; // file: number of separate name blocks, 0 for a shared block
    /* 0x3 */ u8 names[PAC_BLOCK_SIZE - 3]; // PacNameRecord sequence
} PacNameBlock;

typedef struct {
    /* 0x0 */ u32 offset; // in memory: from the start of the ROM
    /* 0x4 */ u32 size;
} PacEntry;

enum {
    PAC_TABLE_CAPACITY = (PAC_BLOCK_SIZE - 8) / sizeof(PacEntry)
};

typedef struct {
    /* 0x0 */ u8 next; // in memory: next block of the same archive
    /* 0x1 */ u8 unk_01;
    /* 0x2 */ u16 count; // 0xFFFF: full, another block follows
    /* 0x4 */ u32 unk_04;
    /* 0x8 */ PacEntry entries[PAC_TABLE_CAPACITY];
} PacTableBlock;

typedef struct {
    /* 0x0 */ u32 hash; // of the directory; -1 when the slot is free
    /* 0x4 */ u32 lastUse;
    /* 0x8 */ PacNameBlock *names;
    /* 0xC */ PacTableBlock *table;
} PacIndex;

// Each pool slot holds either a name block or an offset table.
typedef union {
    /* 0x0 */ PacNameBlock names;
    /* 0x0 */ PacTableBlock table;
} PacBlock;

typedef struct {
    /* 0x0 */ u32 useCounter; // bumped on every use of an index, for the LRU
    /* 0x4 */ u32 unk_04;
    /* 0x8 */ PacBlock *blocks; // sPacBlocks
    /* 0xC */ u8 unk_0C[8]; // End of the cache symbol, untouched by Pac_Init.
} PacCache;

extern PacCache sPacCache;
extern BOOL sPacBlockUsed[PAC_BLOCK_COUNT]; // block in use
extern PacIndex sPacIndexes[PAC_INDEX_COUNT];
extern PacBlock sPacBlocks[PAC_BLOCK_COUNT];

s32 Pac_StrCopy(char *dest, s32 size, const char *src);
s32 Pac_StrAppend(char *dest, s32 size, const char *src);
void *Pac_AllocBlock(void);
void Pac_FreeNameBlock(PacNameBlock *block);
void Pac_FreeTableBlock(PacTableBlock *block);
PacNameBlock *Pac_NextNameBlock(PacNameBlock *block);
PacTableBlock *Pac_NextTableBlock(PacTableBlock *block);
u8 Pac_TakeBlock(void);
s32 Pac_NormalizePath(const char *path, char *dest);
u32 Pac_HashDir(const char *dir);
PacIndex *Pac_GetIndex(const char *dir, u32 hash);
void Pac_Init(void);

#endif // PAC_H
