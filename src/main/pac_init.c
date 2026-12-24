// .pac index cache, part 3: initialization and file lookup (see pac_block.c).
#pragma thumb on

#include "pac.h"
#include "rom_file.h"
#include "string.h"

PacCache sPacCache;
BOOL sPacBlockUsed[PAC_BLOCK_COUNT];
PacIndex sPacIndexes[PAC_INDEX_COUNT];
PacBlock sPacBlocks[PAC_BLOCK_COUNT];

// A free slot is identified by its hash. The other fields and block contents survive a reset.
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

#pragma always_inline on

// The checksum covers the entire query, but the comparison stops at the stored length.
static inline BOOL HasNamePrefix(const char *name, const char *prefix, s32 length)
{
    s32 i;

    for (i = 0; i < length; i++) {
        if (name[i] == 0) {
            return FALSE;
        }
        if (prefix[i] != name[i]) {
            return FALSE;
        }
    }
    return TRUE;
}

static inline PacEntry *FindEntry(PacIndex *index, const char *name)
{
    PacNameBlock *block = index->names;
    BOOL found = FALSE;
    s32 position = 0;
    s32 length = strlen(name);
    u8 check = 0;
    PacEntry *entry;
    s32 i;

    for (i = 0; i < length; i++) {
        check = name[i] ^ check;
    }

    for (; block != NULL; block = Pac_NextNameBlock(block)) {
        const u8 *cursor;

        for (cursor = block->names; *cursor != 0; position++) {
            const PacNameRecord *record = (const PacNameRecord *)cursor;

            if (record->check == check && HasNamePrefix(name, record->name, record->length)) {
                found = TRUE;
                break;
            }
            cursor = (const u8 *)record->name + record->length;
        }
        if (found) {
            break;
        }
    }

    if (!found) {
        entry = NULL;
    } else {
        PacTableBlock *table = index->table;
        s32 skip = position / PAC_TABLE_CAPACITY;
        s32 slot = position % PAC_TABLE_CAPACITY;

        for (i = 0; i < skip; i++) {
            table = Pac_NextTableBlock(table);
        }
        entry = &table->entries[slot];
        index->lastUse = ++sPacCache.useCounter;
    }

    return entry;
}

#pragma always_inline reset

// Finds the ROM offset and size of the file at path.
BOOL RomFile_Lookup(const char *path, RomFile *file)
{
    char buf[PAC_PATH_SIZE];
    s32 length;
    s32 i;
    const char *name;
    const char *dir;
    u32 hash;
    PacIndex *index;
    PacEntry *entry;

    name = buf;
    length = Pac_NormalizePath(path, buf);
    dir = NULL;
    for (i = length - 1; i >= 0; i--) {
        if (buf[i] == '/') {
            name = &buf[i + 1];
            buf[i] = 0;
            dir = buf;
            break;
        }
    }

    hash = Pac_HashDir(dir);
    if (hash == -1) {
        return FALSE;
    }

    index = Pac_GetIndex(dir, hash);
    entry = FindEntry(index, name);
    if (entry != NULL) {
        file->romOffset = entry->offset;
        file->size = entry->size;
        return TRUE;
    }
    return FALSE;
}
