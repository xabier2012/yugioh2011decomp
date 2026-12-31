// Cartridge backup. A FAT_ directory selects one of two copies for each fixed
// section. Files use a shared pool of 0x80-byte blocks with per-file checksums.
#pragma thumb on

#include "card.h"
#include "card_lists.h"
#include "duel_records.h"
#include "functions.h"
#include "mi.h"
#include "os.h"
#include "rtc.h"
#include "save.h"
#include "save_deck.h"
#include "save_download.h"
#include "save_events.h"
#include "save_lists.h"
#include "save_notice.h"
#include "save_stats.h"
#include "string.h"
#include "variables.h"

extern u32 sSaveDirectoryTag; // "FAT_"
extern u32 sSaveProfileTag; // "SYS_"
extern u32 sSaveStoryTag; // "RPG_"

// CodeWarrior pools these globals together. The list pointers in the save
// descriptors refer to the halfword counters below.
u16 gSaveProfileCopy;
u16 gSaveDirectoryGeneration;
u16 gSaveRecordACopy;
u16 gSaveLastSlot;
u16 gSaveList4;
u16 gSaveBlockCount;
u16 gSaveLastBlock;
u16 gSaveList3;
u16 gSaveCount1;
u16 gSaveCount5;
u16 gSaveList5;
u16 gSaveList1;
u16 gSaveStoryCopy;
u16 gSaveCount3;
u16 gSaveHasProfile;
u16 gSaveRecordBCopy;
u16 gSaveCount4;
BOOL gSaveWriting;
SaveEntry *gSaveLastEntry;
u32 gSaveProfileMode;
s32 gSaveLoadState;
u32 gSaveSignatureError;
s32 gSavePendingCount;
BOOL gSaveReadError;
BOOL gSaveRetry;
s32 gSaveLockId;
BOOL gSaveIoError;
BOOL gSaveLockError;
BOOL gSaveChecksumError;
BOOL gSaveBusy;
u32 gSaveDirtyBlocks[1];
u32 data_02122980;
s32 gSaveMode;

extern SaveEntry *sSavePendingEntries[];
extern u16 sSaveBlockChain[];

extern u8 data_020b98ec[];
#define PROFILE_BYTES_20 ((u8 *)(gSaveProfile + 0x20))

BOOL func_0207fce8(u32 src, u32 dest, u32 size, s32 unk3, s32 unk4, s32 unk5, s32 command, s32 retries, s32 mode);
BOOL func_0207f3f4(void);
void CARD_LockBackup(u16 lockId);
void CARD_UnlockBackup(u16 lockId);
void func_02010134(void);
void MATH_InitCRC32TableRev(u32 *table, u32 polynomial);
u32 MATH_CalcCRC32(u32 *table, const void *buf, u32 size);
u16 GetCRC16(u32 seed, const void *buf, u32 size);

// Initial balance on profile creation or reset. Valid saves supply their own DP.
#define SAVE_INITIAL_DP 1500
#if SAVE_INITIAL_DP < 0 || SAVE_INITIAL_DP > 9999999
#error SAVE_INITIAL_DP must be between 0 and 9999999
#endif

// Only the first replacement profile after the startup corruption notice.
#define SAVE_RECOVERY_DP SAVE_INITIAL_DP
#if SAVE_RECOVERY_DP < 0 || SAVE_RECOVERY_DP > 9999999
#error SAVE_RECOVERY_DP must be between 0 and 9999999
#endif
#if SAVE_RECOVERY_DP != SAVE_INITIAL_DP
static BOOL sReplacingCorruptProfile;
#endif

#define EVENT_UNSET 0x3FF
#define SAVE_TRANSFER_READ 6
#define SAVE_TRANSFER_WRITE 8
#define SAVE_CRC_POLY 0xEDB88320
#define SAVE_CRC_SEED 0x01020304
#define SAVE_LINK_BYTES (SAVE_BLOCK_COUNT * 2 + 2)
#define SAVE_ENTRIES_BYTES (8 + SAVE_BLOCK_COUNT * 4)
// Extract the kind from the same raw word used to test for an empty slot.
#define SAVE_ENTRY_KIND(raw) ((u32)(s32)((u32)(raw) << 26) >> 26)
#define SAVE_OFFSET(base, bytes) ((u32)((u8 *)(base) + (bytes)) - (u32)(base))

static inline u32 Save_CalcCRC32(const void *src, u32 size) {
    u32 table[256];

    MATH_InitCRC32TableRev(table, SAVE_CRC_POLY);
    return MATH_CalcCRC32(table, src, size);
}

extern const char sSaveInitialStoryPath[]; // "data/crs01.ws"
#define PROFILE_WORDS_C0 ((u16 *)(gSaveProfile + 0xC0))

typedef struct {
    /* 0x00 */ char gameId[7];
    /* 0x07 */ char version[5];
    /* 0x0C */ u32 crc;
} SaveSignature; // size 0x10

extern s32 data_020a930c;
void func_0207fd30(u32 id);

// A section's tag is the first word, except for the HIST payloads which
// precede both their checksum and their tag.
typedef struct {
    /* 0x00 */ u32 tag;
} SaveTag;

typedef struct {
    /* 0x000 */ u8 bytes[0x3EC];
    /* 0x3EC */ u32 tag;
} SaveRecordA;

typedef struct {
    /* 0x000 */ u8 bytes[0x194];
    /* 0x194 */ u32 tag;
} SaveRecordB;

#define PROFILE_WORDS_40 ((u16 *)(gSaveProfile + 0x40))
extern u8 data_020b8f4c[];
// Profile +0x2880 is loaded separately when initializing the two halfwords at +0x28AC.
extern u16 data_021268ec[];

void func_02089690(void *dest, s32 value, u32 size);

typedef struct {
    /* 0x00 */ char version[8];
    /* 0x08 */ char gameId[8];
    /* 0x10 */ char genrePath[0x24];
} SaveStrings;

static SaveStrings sSaveStrings = {
    "00002",
    "wcs2011",
    "/DataRoom/DUELWORD_Tree_Genre.bin",
};

static s32 sSaveActiveLock = SAVE_NO_LOCK;
static u32 sSaveGeneration = 1000000000;
static const char *sSaveGenrePath = sSaveStrings.genrePath;
static const char *sSaveExpectedVersion = sSaveStrings.version;
static const char *sSaveExpectedGameId = sSaveStrings.gameId;
static const char *sSaveGameId = sSaveStrings.gameId;
static const char *sSaveVersion = sSaveStrings.version;
static u32 sSaveCrc32Mask = 0x3F;

static s32 sSaveRecoverKinds[] = { SAVE_KIND_3, -1 };
static s32 sSaveDiscardKinds[] = { SAVE_LIMIT_LIST, SAVE_KIND_4, SAVE_KIND_5, -1 };
static s32 sSaveListKinds[] = { SAVE_LIMIT_LIST, SAVE_KIND_4, SAVE_KIND_5, SAVE_KIND_3, -1 };
static s32 sSaveListBlockCounts[SAVE_LIST_COUNT] = { 0, 3, 4, 2, 4, 4 };
static SaveCopy sSaveCopies[2] = {
    { 0x80, 0x480, 0x8500, 0xEB70, 0xF350, 0xF680 },
    { 0x680, 0xA80, 0xB838, 0xEF60, 0xF4E8, 0xFB2C },
};

extern u8 sLimitListSlots[];
extern u8 sRecord3Slots[];
extern u8 sRecord4Slots[];
extern u8 sRecord5Slots[];

static SaveList sSaveLists[SAVE_LIST_COUNT] = {
    { NULL, NULL, NULL, 0 },
    { sLimitListSlots, &gSaveList1, &gSaveCount1, 0x17C },
    { NULL, NULL, NULL, 0 },
    { sRecord3Slots, &gSaveList3, &gSaveCount3, 0xFC },
    { sRecord4Slots, &gSaveList4, &gSaveCount4, 0x1FC },
    { sRecord5Slots, &gSaveList5, &gSaveCount5, 0x1FC },
};

BOOL Save_WriteBackup(u32 address, const void *src, u32 size) {
    OS_GetTick();
    if (gSaveIoError != 0) {
        return FALSE;
    }
    return func_0207fce8((u32)src, address, size, 0, 0, 0, SAVE_TRANSFER_WRITE, 10, 2);
}

BOOL Save_ReadBackup(u32 address, void *dest, u32 size) {
    if (gSaveIoError != 0) {
        return FALSE;
    }
    return func_0207fce8(address, (u32)dest, size, 0, 0, 0, SAVE_TRANSFER_READ, 1, 0);
}

void Save_SetDirectoryDirty(s32 copy, BOOL marked) {
    u32 address;

    for (address = sSaveCopies[copy].directory; address < sSaveCopies[copy].directory + SAVE_DIR_SIZE;
         address += SAVE_BLOCK_SIZE) {
        if (marked) {
            Save_MarkBlockDirty(address);
        } else {
            Save_ClearBlockDirty(address);
        }
    }
}

void Save_MarkBlockDirty(u32 address) {
    u32 blockIndex = address >> 7;

    gSaveDirtyBlocks[blockIndex >> 5] |= 1 << (blockIndex & 0x1F);
}

void Save_ClearBlockDirty(u32 address) {
    u32 blockIndex = address >> 7;

    gSaveDirtyBlocks[blockIndex >> 5] &= ~(1 << (blockIndex & 0x1F));
}

// Alternate directory copies. Only dirty runs and the two checksum blocks need writing.
BOOL Save_WriteDirectory(void) {
    u32 revision = gSaveDirectoryGeneration;

    revision++;
    SaveHeader *directory = (SaveHeader *)gSaveDirectory;
    u8 *dir = (u8 *)directory;
    u32 base = sSaveCopies[revision & 1].directory;
    gSaveDirectoryGeneration = revision;
    u32 length = 0;
    u8 *links = dir + 0x400;
    u32 address = base;

    directory->tag = sSaveDirectoryTag;
    directory->generation = gSaveDirectoryGeneration;
    directory->profile = gSaveProfileCopy;
    directory->hasProfile = gSaveHasProfile;
    directory->recordA = gSaveRecordACopy;
    directory->recordB = gSaveRecordBCopy;
    directory->story = gSaveStoryCopy;
    directory->lastBlock = gSaveLastBlock;
    directory->lastSlot = gSaveLastSlot;
    *(u32 *)(dir + SAVE_ENTRIES_BYTES) = Save_CalcCRC32(dir, SAVE_OFFSET(dir, SAVE_ENTRIES_BYTES));
    *(u32 *)(links + SAVE_LINK_BYTES) = Save_CalcCRC32(links, SAVE_OFFSET(links, SAVE_LINK_BYTES));
    Save_MarkBlockDirty(base + ((u32)dir - (u32)gSaveDirectory));
    Save_MarkBlockDirty(base + ((u32)(dir + SAVE_ENTRIES_BYTES) - (u32)directory));
    Save_MarkBlockDirty(base + ((u32)(links + SAVE_LINK_BYTES) - (u32)dir));

    // Coalesce consecutive dirty blocks into a single transfer.
    while (length + address < base + SAVE_DIR_SIZE) {
        u32 block = (length + (u32)address) >> 7;
        if (gSaveDirtyBlocks[block >> 5] & (1 << (block & 31))) {
            Save_ClearBlockDirty(length + address);
            length += SAVE_BLOCK_SIZE;
        } else {
            if (length) {
                gSaveIoError |= !Save_WriteBackup(address, dir, length);
                address += length;
                dir += length;
                length = 0;
            }
            address += SAVE_BLOCK_SIZE;
            dir += SAVE_BLOCK_SIZE;
        }
    }
    if (length) {
        gSaveIoError |= !Save_WriteBackup(address, dir, length);
    }
#if SAVE_RECOVERY_DP != SAVE_INITIAL_DP
    if (!gSaveIoError && directory->hasProfile) {
        sReplacingCorruptProfile = FALSE;
    }
#endif
    return gSaveIoError;
}

SaveEntry *Save_FindEntry(SaveEntry *entry, u32 kind, u32 id, BOOL matchId) {
    SaveEntry *end = SAVE_ENTRIES + SAVE_BLOCK_COUNT;

    while (entry < end) {
        if (entry->kind == kind && (!matchId || entry->id == id) && Save_GetEntrySize(entry) != 0) {
            return entry;
        }
        entry++;
    }
    return NULL;
}

void Save_FreeEntry(SaveEntry *entry) {
    // Discard a malformed chain without following its links.
    if (!Save_GetEntrySize(entry)) {
        entry->raw = -1;
        return;
    }
    if (entry->raw != -1) {
        u16 *links = SAVE_LINKS;
        u16 link = ((u32)entry->raw << 8) >> 23; // firstBlock
        u32 offset = (u32)entry - (u32)gSaveDirectory;

        Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
        Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
        do {
            s32 block = link & SAVE_LINK_MASK;
            offset = (u32)&links[block] - (u32)gSaveDirectory;
            Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
            Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
            link = links[block];
            links[block] = SAVE_LINK_FREE;
        } while (link != SAVE_LINK_END);
        entry->raw = -1;
    }
}

s32 Save_GetEntrySize(SaveEntry *entry) {
    u16 *links = SAVE_LINKS;
    s32 count = 0;
    u16 link = entry->firstBlock;

    if (link >= SAVE_BLOCK_COUNT) {
        return 0;
    }
    while (!((link = links[link]) & SAVE_LINK_LAST)) {
        if (++count >= SAVE_MAX_BLOCKS || (link & SAVE_LINK_MASK) >= SAVE_BLOCK_COUNT) {
            return 0;
        }
    }
    return entry->tailSize + count * SAVE_BLOCK_SIZE;
}

BOOL Save_ReadEntryData(SaveEntry *entry, void *dest) {
    u16 *links = SAVE_LINKS;
    u16 link = entry->firstBlock;
    BOOL crc32 = entry->crc32;
    u8 *ptr = dest;
    s32 length = 0;
    s32 checkSize = 2 * crc32 + 2;
    u8 last[SAVE_BLOCK_SIZE];
    s32 tail;
    u32 crc;
    u32 stored;

    gSaveReadError = FALSE;
    gSaveChecksumError = FALSE;
    if (Save_GetEntrySize(entry) == 0) {
        return gSaveChecksumError = TRUE;
    }
    while (!(links[link] & SAVE_LINK_LAST)) {
        gSaveIoError |= !Save_ReadBackup(SAVE_DATA_START + link * SAVE_BLOCK_SIZE, ptr, SAVE_BLOCK_SIZE);
        link = links[link];
        ptr += SAVE_BLOCK_SIZE;
        length += SAVE_BLOCK_SIZE;
    }
    gSaveIoError |= !Save_ReadBackup(SAVE_DATA_START + link * SAVE_BLOCK_SIZE, ptr, entry->tailSize);
    tail = entry->tailSize;
    // The checksum may occupy a separate block after the last payload byte.
    if (links[link] != SAVE_LINK_END) {
        link = links[link] & SAVE_LINK_MASK;
    }
    gSaveIoError |= !Save_ReadBackup(SAVE_DATA_START + link * SAVE_BLOCK_SIZE, last, SAVE_BLOCK_SIZE);
    crc = crc32 ? Save_CalcCRC32(dest, length + tail) : GetCRC16(SAVE_CRC_SEED, dest, length + tail);
    stored = crc32 ? *(u32 *)((u32)last + SAVE_BLOCK_SIZE - checkSize)
                   : *(u16 *)((u32)last + SAVE_BLOCK_SIZE - checkSize);
    if (stored != crc) {
        gSaveChecksumError = TRUE;
    }
    return gSaveIoError | gSaveChecksumError;
}

BOOL Save_WriteSection(void *buf, u32 address, u32 size, u32 tag, void *header, u32 payloadSize, BOOL crc32) {
    u32 crc;

    // A section either starts with a tag or carries a separate checksum/tag pair.
    if (header == buf) {
        *(u32 *)header = tag;
        crc = crc32 ? Save_CalcCRC32(buf, payloadSize) : GetCRC16(SAVE_CRC_SEED, buf, payloadSize);
        Save_StoreChecksum(header, payloadSize, crc, crc32);
        return gSaveIoError |= !Save_WriteBackup(address, buf, size);
    } else {
        BOOL failed;
        crc = crc32 ? Save_CalcCRC32(buf, payloadSize) : GetCRC16(SAVE_CRC_SEED, buf, payloadSize);
        Save_StoreChecksum(header, 0, crc, crc32);
        failed = FALSE;
        if (!Save_WriteBackup(address, buf, payloadSize)) {
            failed = TRUE;
        }
        gSaveIoError |= failed;
        ((u32 *)header)[1] = tag;
        return gSaveIoError |= !Save_WriteBackup(address + payloadSize, header, 8);
    }
}

void Save_StoreChecksum(u8 *base, s32 offset, u32 value, BOOL wide) {
    if (wide) {
        *(u32 *)(base + offset) = value;
    } else {
        *(u16 *)(base + offset) = value;
    }
}

BOOL Save_CheckSection(void *buf, u32 tag, void *header, u32 size, BOOL crc32) {
    u32 crc;
    u32 stored;

    gSaveReadError = FALSE;
    gSaveChecksumError = FALSE;
    if (buf == header) {
        if (*(u32 *)header != tag) {
            return gSaveReadError = TRUE;
        }
        crc = crc32 ? Save_CalcCRC32(buf, size) : GetCRC16(SAVE_CRC_SEED, buf, size);
        stored = crc32 ? *(u32 *)((u8 *)buf + size) : *(u16 *)((u8 *)buf + size);
        if (stored != crc) {
            return gSaveChecksumError = TRUE;
        }
    } else {
        if (((u32 *)header)[1] != tag) {
            return gSaveReadError = TRUE;
        }
        crc = crc32 ? Save_CalcCRC32(buf, size) : GetCRC16(SAVE_CRC_SEED, buf, size);
        stored = crc32 ? *(u32 *)header : *(u16 *)header;
        if (stored != crc) {
            return gSaveChecksumError = TRUE;
        }
    }
    return FALSE;
}

void Save_WriteProfile(void) {
    s32 copy;
    u32 tag = sSaveProfileTag;
    SaveProfile *value = SAVE_PROFILE;
    SaveHeader *header = SAVE_HEADER;

    gSaveProfileCopy ^= 1;
    copy = gSaveProfileCopy;
    header->profile = copy;
    gSaveHasProfile = TRUE;
    header->hasProfile = TRUE;
    Save_WriteSection(SAVE_PROFILE, sSaveCopies[copy].profile, SAVE_PROFILE_SIZE,
                  tag, value, (u32)&value->checksum - (u32)SAVE_PROFILE, TRUE);
}

BOOL Save_ReadSection(u32 address, void *dest, s32 size, s32 split, void *suffix) {
    if (suffix == NULL) {
        gSaveIoError |= !Save_ReadBackup(address, dest, size);
    } else {
        gSaveIoError |= !Save_ReadBackup(address, dest, split);
        gSaveIoError |= !Save_ReadBackup(address + split, suffix, 8);
    }
    return gSaveIoError;
}

BOOL Save_CheckProfile(u8 *profile) {
    u32 tag = sSaveProfileTag;
    u32 size = SAVE_OFFSET(profile, SAVE_PROFILE_SIZE - 4);

    return Save_CheckSection(profile, tag, profile, size, TRUE);
}

BOOL Save_WriteSignature(void) {
    SaveSignature header;
    s32 size = (u32)&header.crc - (u32)&header;
    u32 probe;

    gSaveIoError = TRUE;

    // The signature pointers share a data block with this otherwise unused path.
    (void)sSaveGenrePath;

    char *gameId = header.gameId;
    while (*sSaveGameId) {
        *gameId++ = *sSaveGameId;
        sSaveGameId++;
    }
    char *version = header.version;
    while (*sSaveVersion) {
        *version++ = *sSaveVersion;
        sSaveVersion++;
    }
    header.crc = Save_CalcCRC32(&header, size);
    if (func_0207f3f4()) {
        sSaveActiveLock = gSaveLockId;
        if (gSaveLockId != SAVE_NO_LOCK) {
            BOOL failed = FALSE;

            gSaveIoError = FALSE;
            CARD_LockBackup(gSaveLockId);
            if (!Save_ReadBackup(0, &probe, sizeof(probe))) {
                failed = TRUE;
            }
            gSaveIoError |= failed;
            failed = FALSE;
            if (!Save_WriteBackup(0, &header, sizeof(header))) {
                failed = TRUE;
            }
            gSaveIoError |= failed;
            CARD_UnlockBackup(sSaveActiveLock);
        }
        sSaveActiveLock = SAVE_NO_LOCK;
    }
    return gSaveIoError;
}

BOOL Save_ReadDirectory(u8 *buf, s32 copy) {
    u32 address = sSaveCopies[copy].directory;

    if (func_0207f3f4()) {
        sSaveActiveLock = gSaveLockId;
        if (gSaveLockId != SAVE_NO_LOCK) {
            BOOL failed;
            CARD_LockBackup(gSaveLockId);
            gSaveIoError = FALSE;
            failed = FALSE;
            if (!Save_ReadBackup(address, buf, SAVE_DIR_SIZE)) {
                failed = TRUE;
            }
            gSaveIoError |= failed;
            CARD_UnlockBackup(sSaveActiveLock);
        }
        sSaveActiveLock = SAVE_NO_LOCK;
    }
    return gSaveIoError;
}

BOOL Save_CheckDirectory(u8 *buf) {
    u8 *links = buf + 0x400;
    u32 dirSize = SAVE_OFFSET(buf, SAVE_ENTRIES_BYTES);
    u32 linkSize = SAVE_OFFSET(links, SAVE_LINK_BYTES);

    gSaveReadError = FALSE;
    gSaveChecksumError = FALSE;
    if (*(u32 *)buf != sSaveDirectoryTag) {
        return gSaveReadError = TRUE;
    }
    if (Save_CalcCRC32(buf, dirSize) != *(u32 *)(buf + dirSize)) {
        return gSaveChecksumError = TRUE;
    }
    if (Save_CalcCRC32(links, linkSize) != *(u32 *)(links + linkSize)) {
        return gSaveChecksumError = TRUE;
    }
    return FALSE;
}

void Save_ResetList(s32 index) {
    MI_CpuFill8(sSaveLists[index].list, 0, sSaveLists[index].size);
    *sSaveLists[index].unk_04 = 0;
    *sSaveLists[index].count = 0;
}

void Save_ResetDirectory(void) {
    s32 index;

    Save_SetDirectoryDirty(0, TRUE);
    Save_SetDirectoryDirty(1, TRUE);
    gSaveDirectoryGeneration = 0;
    gSaveProfileCopy = 0;
    gSaveRecordACopy = 0;
    gSaveRecordBCopy = 0;
    gSaveStoryCopy = 0;
    gSaveLastBlock = 0;
    gSaveLastSlot = 0;
    gSaveHasProfile = 0;
    MI_CpuFill8(gSaveDirectory, 0xFF, SAVE_DIR_SIZE);
    for (index = 0; sSaveListKinds[index] != -1; index++) {
        Save_ResetList(sSaveListKinds[index]);
    }
}

void Save_ReportIoError(void) {
    if (gSaveIoError != 0) {
        if (gSaveWriting != 0) {
            SaveNotice_HaltOnWriteError();
            return;
        }
        SaveNotice_HaltOnReadError();
    }
}

void Save_LockForWrite(void) {
    u32 probe;
    s32 handle;
    s32 result;

    if (gSaveBusy != 0) {
        OS_Terminate();
    }
    gSaveBusy = TRUE;
    gSaveWriting = TRUE;
    gSaveIoError = TRUE;
    if (func_0207f3f4() != 0) {
        handle = gSaveLockId;
        sSaveActiveLock = handle;
        if (handle != SAVE_NO_LOCK) {
            gSaveIoError = FALSE;
            CARD_LockBackup(handle);
            result = Save_ReadBackup(0, &probe, sizeof(probe));
            gSaveIoError |= (result == 0);
        }
    }
}

void Save_BeginWrite(void) {
    switch (gSaveMode) {
    case 0:
        Save_LockForWrite();
        gSavePendingCount = 0;
        break;
    case 1:
        break;
    case 2:
        Save_LockForWrite();
        if (gSavePendingCount) {
            Save_WriteProfile();
            SaveEntry *entries = SAVE_ENTRIES;
            u32 kind;
            for (kind = 0; kind < SAVE_LIST_COUNT && !gSaveIoError; kind++) {
                if (Save_FindEntry(entries, kind + SAVE_LIST_KIND(0), 0, TRUE)) {
                    Save_WriteFile(sSaveLists[kind].list, SAVE_LIST_KIND(kind), 0,
                                  sSaveLists[kind].size, TRUE, FALSE);
                }
            }
            Save_WriteDirectory();
        }
        gSavePendingCount = 0;
        gSaveMode = 0;
        break;
    }
}

BOOL Save_EndWrite(void) {
    s32 index;

    if (gSaveMode == 1) {
        return FALSE;
    }
    gSaveBusy = FALSE;
    for (index = 0; index < gSavePendingCount; index++) {
        Save_FreeEntry(sSavePendingEntries[index]);
    }
    Save_WriteDirectory();
    if (sSaveActiveLock != SAVE_NO_LOCK) {
        CARD_UnlockBackup(sSaveActiveLock);
    }
    sSaveActiveLock = SAVE_NO_LOCK;
    Save_ReportIoError();
    gSavePendingCount = 0;
    return gSaveIoError;
}

void Save_BeginRead(void) {
    gSaveWriting = FALSE;
    gSaveIoError = TRUE;
    gSaveLockError = TRUE;
    if (gSaveBusy != 0) {
        OS_Terminate();
    }
    gSaveBusy = TRUE;
    if (func_0207f3f4() != 0) {
        sSaveActiveLock = gSaveLockId;
        if (gSaveLockId != SAVE_NO_LOCK) {
            gSaveIoError = FALSE;
            gSaveLockError = FALSE;
            CARD_LockBackup(gSaveLockId);
        }
    }
}

BOOL Save_EndRead(void) {
    gSaveBusy = FALSE;
    if (sSaveActiveLock != SAVE_NO_LOCK) {
        CARD_UnlockBackup(sSaveActiveLock);
    }
    sSaveActiveLock = SAVE_NO_LOCK;
    Save_ReportIoError();
    return gSaveIoError;
}

BOOL Save_FlushProfile(void) {
    if (gSaveMode == 1) {
        return FALSE;
    }
    Save_WriteProfile();
    return gSaveIoError;
}

BOOL Save_ReadProfile(u8 *profile, s32 copy) {
    u32 size = SAVE_PROFILE_SIZE;

    Save_ReadSection(sSaveCopies[copy].profile, profile, size, SAVE_OFFSET(profile, SAVE_PROFILE_SIZE - 4), NULL);
    return gSaveIoError;
}

// Both searches wrap around. Leave any old chain intact until the new one is ready.
// The two exits skip the failure sentinel assigned after each search.
SaveEntry *Save_AllocateEntry(u32 kind, u32 id, s32 size, BOOL crc32) {
    SaveEntry *old = Save_FindEntry(SAVE_ENTRIES, kind, id, TRUE);
    SaveEntry *entries = SAVE_ENTRIES;
    SaveEntry *entry;
    u16 *links;
    s32 i;

    for (i = 0; i < SAVE_BLOCK_COUNT; i++) {
        if (++gSaveLastSlot >= SAVE_BLOCK_COUNT) {
            gSaveLastSlot = 0;
        }
        entry = &entries[gSaveLastSlot];
        if (entry->raw == -1) {
            goto foundEntry;
        }
    }
    entry = NULL;
foundEntry:
    if (!entry) {
        OS_Terminate();
        return NULL;
    }
    entry->kind = kind;
    entry->id = id;
    links = (u16 *)((u32)gSaveDirectory + 0x400);
    i = 0;
    gSaveBlockCount = 0;
    for (; i < SAVE_BLOCK_COUNT; i++) {
        if (++gSaveLastBlock >= SAVE_BLOCK_COUNT) {
            gSaveLastBlock = 0;
        }
        if (links[gSaveLastBlock] == SAVE_LINK_FREE) {
            sSaveBlockChain[gSaveBlockCount] = gSaveLastBlock;
            gSaveBlockCount++;
            if (size <= SAVE_BLOCK_SIZE) {
                if (size == SAVE_BLOCK_SIZE) {
                    size = 0;
                }
                goto foundBlocks;
            }
            size -= SAVE_BLOCK_SIZE;
        }
    }
    size = -1;
foundBlocks:
    if (size == -1) {
        return NULL;
    }
    if (entry) {
        u32 checkSize = crc32 * 2 + 2;
        u32 offset;

        entry->crc32 = crc32;
        // The size includes the checksum. Only count payload bytes in tailSize.
        if (size < checkSize) {
            if (size != 0) {
                sSaveBlockChain[gSaveBlockCount - 2] |= SAVE_LINK_LAST;
            }
            size = SAVE_BLOCK_SIZE - (checkSize - size);
        } else {
            size -= checkSize;
        }
        entry->tailSize = size;
        i = 0;
        offset = (u32)entry - (u32)gSaveDirectory;
        Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
        Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
        entry->firstBlock = sSaveBlockChain[0];
        for (; i < gSaveBlockCount; i++) {
            u32 offset;
            u16 *link;
            u16 block = sSaveBlockChain[i];
            link = &links[block & SAVE_LINK_MASK];
            offset = (u32)link - (u32)gSaveDirectory;
            Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
            Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
            if (i + 1 == gSaveBlockCount) {
                *link = SAVE_LINK_END;
            } else {
                *link = (block & SAVE_LINK_LAST) | (sSaveBlockChain[i + 1] & SAVE_LINK_MASK);
            }
        }
    }
    // Retire the previous chain when the write transaction ends.
    if (old) {
        sSavePendingEntries[gSavePendingCount] = old;
        gSavePendingCount++;
    }
    return entry;
}

BOOL Save_WriteFile(const void *src, u32 kind, u32 id, s32 size, BOOL crc32, BOOL standalone) {
    const u8 *ptr = src;
    s32 checkSize;
    s32 i;

    if (gSaveMode == 1) {
        return FALSE;
    }
    if (ptr == NULL) {
        return FALSE;
    }
    if (standalone) {
        Save_BeginWrite();
    }
    checkSize = crc32 * 2 + 2;
    gSaveLastEntry = Save_AllocateEntry(kind, id, size + checkSize, crc32);
    if (gSaveLastEntry) {
        u32 crc = 0;
        crc = crc32 ? Save_CalcCRC32(ptr, size) : GetCRC16(SAVE_CRC_SEED, ptr, size);
        for (i = 0; i < gSaveBlockCount; i++) {
            u32 offset = (sSaveBlockChain[i] & SAVE_LINK_MASK) * SAVE_BLOCK_SIZE;
            gSaveIoError |= !Save_WriteBackup(SAVE_DATA_START + offset, ptr, SAVE_BLOCK_SIZE);
            if (i == gSaveBlockCount - 1) {
                s32 address = SAVE_DATA_START + offset;
                gSaveIoError |= !Save_WriteBackup(address + SAVE_BLOCK_SIZE - checkSize, &crc, checkSize);
            }
            ptr += SAVE_BLOCK_SIZE;
        }
    } else {
        OS_Terminate();
    }
    if (standalone) {
        Save_EndWrite();
    }
    return gSaveIoError;
}

BOOL Save_ReadEntry(SaveEntry *entry, void *dest, BOOL standalone) {
    if (standalone != FALSE) {
        Save_BeginRead();
    }
    Save_ReadEntryData(entry, dest);
    if (standalone != FALSE) {
        Save_EndRead();
    }
    return gSaveIoError | gSaveChecksumError;
}

BOOL Save_ReadFile(u32 kind, u32 id, void *dest, BOOL standalone) {
    SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, kind, id, TRUE);
    BOOL result = TRUE;

    if (entry != NULL) {
        result = Save_ReadEntry(entry, dest, standalone);
        result = gSaveChecksumError | (result | gSaveReadError);
    }
    return gSaveIoError | result;
}

BOOL Save_DeleteEntry(SaveEntry *entry, BOOL standalone) {
    if (standalone) {
        Save_BeginWrite();
    }
    Save_FreeEntry(entry);
    if (standalone) {
        Save_EndWrite();
    }
    return gSaveIoError;
}

BOOL Save_DeleteFile(u32 kind, u32 id, BOOL standalone) {
    SaveEntry *slot = Save_FindEntry(SAVE_ENTRIES, kind, id, TRUE);

    if (slot != NULL) {
        Save_DeleteEntry(slot, standalone);
    }
    return gSaveIoError;
}

BOOL Save_HasIoError(void) {
    u32 value = OS_GetConsoleType();

    // Suppress the error unless the platform code has this high byte.
    if ((value & 0xFF000000) == 0x80000000) {
        return gSaveIoError;
    }
    return FALSE;
}

u32 Save_GetEntryIndex(SaveEntry *slot) {
    u32 index = 0xFFFFFFFF;

    if (slot != NULL) {
        index = ((u32)slot - (u32)SAVE_ENTRIES) >> 2;
    }
    return index;
}

s32 Save_FindListPosition(s32 kind, u32 index) {
    SaveList *entry;
    s32 i;
    s32 end;

    if (index != -1) {
        i = 1;
        entry = sSaveLists + kind;
        end = *entry->count + 1;
        for (; i < end; i++) {
            if (index == entry->list[i]) {
                return i;
            }
        }
    }
    return -1;
}

void Save_RemoveListIndex(s32 kind, s32 pos) {
    s32 count = *sSaveLists[kind].count;

    if (pos < count) {
        MI_CpuCopy8(sSaveLists[kind].list + (pos + 1), sSaveLists[kind].list + pos, count - pos);
    }
    sSaveLists[kind].list[0]--;
    *sSaveLists[kind].count = *sSaveLists[kind].list;
}

void Save_RemoveListEntry(s32 kind, s32 pos) {
    u8 *dir = gSaveDirectory;

    if (pos >= 1) {
        SaveEntry *slots = (SaveEntry *)(dir + 8);
        SaveEntry *slot = &slots[sSaveLists[kind].list[pos]];

        if (slot->raw != -1) {
            Save_FreeEntry(slot);
        }
        Save_RemoveListIndex(kind, pos);
    }
}

BOOL Save_DeleteListEntry(s32 kind, s32 pos) {
    Save_BeginWrite();
    Save_RemoveListEntry(kind, pos);
    Save_WriteFile(sSaveLists[kind].list, SAVE_LIST_KIND(kind), 0,
                                  sSaveLists[kind].size, TRUE, FALSE);
    Save_EndWrite();
    return gSaveIoError;
}

BOOL Save_AppendListEntry(s32 kind, u32 id, const void *src, s32 size, BOOL standalone) {
    u16 count = *sSaveLists[kind].count;

    if (standalone) {
        Save_BeginWrite();
    }
    if (!Save_WriteFile(src, kind, id, size, (sSaveCrc32Mask & (1 << kind)) != 0, FALSE)) {
        u8 *list = sSaveLists[kind].list;
        list[count + 1] = ((u32)gSaveLastEntry - (u32)SAVE_ENTRIES) >> 2;
        count++;
        list[0] = count;
        *sSaveLists[kind].count = count;
        Save_WriteFile(sSaveLists[kind].list, SAVE_LIST_KIND(kind), 0,
                                  sSaveLists[kind].size, TRUE, FALSE);
    }
    if (standalone) {
        Save_EndWrite();
    }
    return gSaveIoError;
}

BOOL Save_ReplaceListEntry(s32 kind, s32 index, const void *src, s32 size, BOOL standalone) {
    u8 *list = sSaveLists[kind].list;
    s32 pos = index + 1;
    SaveEntry *entry = &SAVE_ENTRIES[list[pos]];
    BOOL crc32 = (sSaveCrc32Mask & (1 << kind)) != 0;

    if (standalone) {
        Save_BeginWrite();
    }
    if (!Save_WriteFile(src, kind, entry->id, size, crc32, FALSE)) {
        list[pos] = ((u32)gSaveLastEntry - (u32)SAVE_ENTRIES) >> 2;
        Save_WriteFile(sSaveLists[kind].list, SAVE_LIST_KIND(kind), 0,
                                  sSaveLists[kind].size, TRUE, FALSE);
    }
    if (standalone) {
        Save_EndWrite();
    }
    return gSaveIoError;
}

s32 Save_GetListEntrySize(s32 kind, s32 index) {
    u8 entryIndex = sSaveLists[kind].list[index + 1];
    SaveEntry *entries = SAVE_ENTRIES;

    if (entries[entryIndex].raw == -1) {
        return 0;
    }
    return Save_GetEntrySize(&entries[entryIndex]);
}

s32 Save_CountFreeBlocks(void) {
    u16 *link = SAVE_LINKS;
    s32 freeCount = 0;
    s32 i;

    for (i = 0; i < SAVE_BLOCK_COUNT; i++) {
        if (*link == SAVE_LINK_FREE) {
            freeCount++;
        }
        link++;
    }
    return freeCount;
}

s32 Save_CountAvailableBlocks(void) {
    s32 freeCount = Save_CountFreeBlocks();
    s32 reserve = 0x33;
    SaveEntry *entries;
    s32 i;
    s32 result;

    i = 0;
    entries = SAVE_ENTRIES;
    for (; i <= SAVE_LIST_COUNT - 1; i++) {
        if (Save_FindEntry(entries, SAVE_LIST_KIND(i), 0, FALSE) != NULL) {
            reserve -= sSaveListBlockCounts[i];
        }
    }
    result = freeCount - reserve;
    if (result > 0) {
        return result;
    }
    return 0;
}

s32 Save_CountEntries(s32 kind, s32 *countOut, s32 *blocksOut) {
    s32 count;
    s32 blocks;
    SaveEntry *entry;
    BOOL valid;
    u16 *links;

    count = 0;
    blocks = 0;
    entry = SAVE_ENTRIES;
    links = SAVE_LINKS;

    while (entry != NULL) {
        entry = Save_FindEntry(entry, kind, 0, FALSE);
        if (entry != NULL) {
            valid = FALSE;
            if (Save_GetEntrySize(entry)) {
                valid = TRUE;
            }
            if (valid) {
                s32 length;
                u16 link;

                count++;
                length = 0;
                link = entry->firstBlock;
                while ((link = links[link]) != SAVE_LINK_END) {
                    length++;
                    link = (u16)(link & SAVE_LINK_MASK);
                }
                blocks += length + 1;
            }
            entry++;
        }
    }
    if (countOut != NULL) {
        *countOut = count;
    }
    if (blocksOut != NULL) {
        *blocksOut = blocks;
    }
    return count;
}

s32 Save_CountType3(void) {
    return Save_CountEntries(SAVE_KIND_3, NULL, NULL);
}

s32 Save_CountDownloadEntries(void) {
    return Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);
}

s32 Save_CountType4(void) {
    return Save_CountEntries(SAVE_KIND_4, NULL, NULL);
}

s32 Save_CountType5(void) {
    return Save_CountEntries(SAVE_KIND_5, NULL, NULL);
}

s32 Save_GetDeckUsage(s32 *countOut, s32 *blocksOut) {
    return Save_CountEntries(SAVE_DECK, countOut, blocksOut);
}

s32 Save_GetType3Usage(s32 *countOut, s32 *blocksOut) {
    return Save_CountEntries(SAVE_KIND_3, countOut, blocksOut);
}

s32 Save_GetLimitListUsage(s32 *countOut, s32 *blocksOut) {
    return Save_CountEntries(SAVE_LIMIT_LIST, countOut, blocksOut);
}

s32 Save_GetDownloadUsage(s32 *countOut, s32 *blocksOut) {
    return Save_CountEntries(SAVE_DOWNLOAD, countOut, blocksOut);
}

s32 Save_GetType4Usage(s32 *countOut, s32 *blocksOut) {
    return Save_CountEntries(SAVE_KIND_4, countOut, blocksOut);
}

s32 Save_GetType5Usage(s32 *countOut, s32 *blocksOut) {
    return Save_CountEntries(SAVE_KIND_5, countOut, blocksOut);
}

static inline BOOL Save_CheckSignature(SaveSignature *signature) {
    char *gameId = signature->gameId;
    u32 size = (u32)&signature->crc - (u32)signature;
    u32 *crc = (u32 *)((u8 *)signature + size);
    gSaveReadError = FALSE;
    gSaveChecksumError = FALSE;

    while (*sSaveExpectedGameId) {
        if (*gameId != *sSaveExpectedGameId) {
            return gSaveReadError = TRUE;
        }
        gameId++;
        sSaveExpectedGameId++;
    }
    char *version = signature->version;

    while (*sSaveExpectedVersion) {
        if (*version != *sSaveExpectedVersion) {
            return gSaveReadError = TRUE;
        }
        version++;
        sSaveExpectedVersion++;
    }
    if (*crc != Save_CalcCRC32(signature, size)) {
        return gSaveChecksumError = TRUE;
    }
    return FALSE;
}

BOOL Save_InitBackup(void) {
    SaveSignature signature;

    gSaveLoadState = -1;
    gSaveSignatureError = 0;
    gSaveIoError = TRUE;
    if (func_0207f3f4()) {
        sSaveActiveLock = gSaveLockId;
        if (gSaveLockId != SAVE_NO_LOCK) {
            CARD_LockBackup(gSaveLockId);
            func_0207fd30(0x1001);
            gSaveIoError = FALSE;
            gSaveIoError = !Save_ReadBackup(0, &signature, sizeof(signature));
            CARD_UnlockBackup(sSaveActiveLock);
        }
        sSaveActiveLock = SAVE_NO_LOCK;
    }
    if (gSaveIoError) {
        SaveNotice_HaltOnReadError();
    } else if (Save_CheckSignature(&signature)) {
        if (gSaveChecksumError || gSaveReadError) {
            if (gSaveReadError) {
                if (Save_WriteSignature()) {
                    SaveNotice_HaltOnWriteError();
                }
                Save_InvalidateBackup();
            } else {
                gSaveSignatureError = 1;
                gSaveLoadState = -1;
            }
        }
    } else {
        gSaveLoadState = 0;
    }
    return gSaveIoError;
}

BOOL Save_IsProfileCorrupt(void) {
    BOOL hasProfile = FALSE;
    BOOL failed = FALSE;
    u8 *dirs[2];
    s32 i;

    dirs[0] = Heap_Alloc(SAVE_DIR_SIZE, 4, 0);
    dirs[1] = Heap_Alloc(SAVE_DIR_SIZE, 4, 0);
    gSaveIoError = TRUE;
    for (i = 0; i < 2; i++) {
        u8 *dir = dirs[i];
        if (Save_ReadDirectory(dir, i)) {
            break;
        }
        if (!Save_CheckDirectory(dir)) {
            hasProfile |= ((SaveHeader *)dir)->hasProfile;
        }
    }
    Heap_Free(dirs[0]);
    Heap_Free(dirs[1]);
    if (hasProfile) {
        u8 *profile = Heap_Alloc(SAVE_PROFILE_SIZE, 4, 0);
        for (i = 0; i < 2; i++) {
            Save_BeginRead();
            Save_ReadProfile(profile, i);
            Save_EndRead();
            if (!gSaveIoError && !Save_CheckProfile(profile)) {
                break;
            }
        }
        if (i >= 2) {
            failed = TRUE;
        }
        Heap_Free(profile);
    }
    Save_ReportIoError();
#if SAVE_RECOVERY_DP != SAVE_INITIAL_DP
    // The notice clears the directory tags before Save_Load can inspect them.
    sReplacingCorruptProfile = failed;
#endif
    return failed;
}

void Save_InvalidateBackup(void) {
    u32 tag;
    SaveTag *section = NULL;
    SaveRecordA *recordA;
    SaveRecordB *recordB;

    Save_ResetDirectory();
    gSaveWriting = TRUE;
    gSaveIoError = TRUE;
    if (func_0207f3f4()) {
        sSaveActiveLock = gSaveLockId;
        if (gSaveLockId != SAVE_NO_LOCK) {
            gSaveIoError = FALSE;
            CARD_LockBackup(gSaveLockId);
            // Clear just the tag in each copy, leaving the payloads in place.
            tag = 0;
            gSaveIoError |= !Save_WriteBackup((u32)&section->tag + 0x80, &tag, sizeof(tag));
            gSaveIoError |= !Save_WriteBackup((u32)&section->tag + 0x680, &tag, sizeof(tag));
            gSaveIoError |= !Save_WriteBackup((u32)&section->tag + 0x8500, &tag, sizeof(tag));
            gSaveIoError |= !Save_WriteBackup((u32)&section->tag + 0xB838, &tag, sizeof(tag));
            recordA = NULL;
            gSaveIoError |= !Save_WriteBackup((u32)&recordA->tag + 0xEB70, &tag, sizeof(tag));
            gSaveIoError |= !Save_WriteBackup((u32)&recordA->tag + 0xEF60, &tag, sizeof(tag));
            recordB = NULL;
            gSaveIoError |= !Save_WriteBackup((u32)&recordB->tag + 0xF350, &tag, sizeof(tag));
            gSaveIoError |= !Save_WriteBackup((u32)&recordB->tag + 0xF4E8, &tag, sizeof(tag));
            gSaveIoError |= !Save_WriteBackup((u32)&section->tag + 0xF680, &tag, sizeof(tag));
            gSaveIoError |= !Save_WriteBackup((u32)&section->tag + 0xFB2C, &tag, sizeof(tag));
        }
        if (sSaveActiveLock != SAVE_NO_LOCK) {
            CARD_UnlockBackup(sSaveActiveLock);
        }
        sSaveActiveLock = SAVE_NO_LOCK;
    }
    Save_ReportIoError();
}

void Save_ProbeBackup(void) {
    s32 buffer;
    s32 result;

    Save_BeginRead();
    result = 0;
    if (Save_ReadBackup(0, &buffer, 4) == 0) {
        result = 1;
    }
    gSaveIoError |= result;
    Save_EndRead();
}

// Map the firmware language to the region-specific set. Two switches share the English case.
void Save_InitLanguage(void) {
    OSOwnerInfo info;
    s32 language;

    OS_GetOwnerInfo(&info);
    if (gGameState.region == 3) {
        switch (info.language) {
        case 7:
            language = 6;
            break;
        case 0:
            language = 0;
            break;
        case 1:
            language = 1;
            break;
        default:
            language = 6;
            break;
        }
    } else if (gGameState.region == 2) {
        switch (info.language) {
        case 2:
            language = 3;
            break;
        case 3:
            language = 2;
            break;
        case 4:
            language = 4;
            break;
        case 5:
            language = 5;
            break;
        case 0:
            language = 0;
            break;
        case 1:
        default:
            goto english;
        }
    } else if (gGameState.region == 1) {
        switch (info.language) {
        case 2:
            language = 3;
            break;
        case 3:
            language = 2;
            break;
        case 4:
            language = 4;
            break;
        case 5:
            language = 5;
            break;
        case 0:
            language = 0;
            break;
        case 1:
        default:
            goto english;
        }
    } else {
        switch (info.language) {
        case 2:
            language = 3;
            break;
        case 3:
            language = 2;
            break;
        case 4:
            language = 4;
            break;
        case 5:
            language = 5;
            break;
        case 0:
            language = 0;
            break;
        case 1:
        default:
        english:
            language = 1;
            break;
        }
    }
    {
        u8 *profile = gSaveProfile;
        ((SaveProfile *)profile)->language = language;
    }
    Save_InitBackup();
    Save_InitProfile();
    if (data_020a930c == 3) {
        SaveNotice_WaitForWifiButton();
        data_020a930c = 0;
    }
}

// Reconcile block chains, directory entries and the lists that refer to them.
void Save_RepairDirectory(void) {
    s32 kind;
    u32 used[8];
    void *buf;
    s32 listIndex;
    SaveEntry *end;
    SaveEntry *entries;
    SaveEntry *entry;
    s32 i;
    u16 *links;
    u16 *link;

    if (gSaveMode != 0) {
        return;
    }
    // Trace chains only for entries that pass size and checksum validation.
    func_02089690(used, 0, sizeof(used));
    Save_BeginRead();
    entry = SAVE_ENTRIES;
    links = SAVE_LINKS;
    entries = entry;
    end = entry + SAVE_BLOCK_COUNT;
    for (; entry < end; entry++) {
        s32 raw = entry->raw;
        if (raw != -1) {
            s32 size;
            if ((SAVE_ENTRY_KIND(raw) & ~0x20) <= 11 && (size = Save_GetEntrySize(entry)) != 0) {
                BOOL invalid = TRUE;
                buf = Heap_Alloc(size, 4, 0);
                if (!Save_ReadEntryData(entry, buf)) {
                    u16 block = entry->firstBlock;
                    do {
                        used[(block & SAVE_LINK_MASK) / 32] |= 1 << (block & 31);
                        block = links[block & SAVE_LINK_MASK];
                    } while (block != SAVE_LINK_END);
                    invalid = FALSE;
                }
                Heap_Free(buf);
                if (!invalid) {
                    continue;
                }
            }
            entry->raw = -1;
            u32 offset = (u32)entry - (u32)gSaveDirectory;
            Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
            Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
        }
    }

    // Free blocks unreachable from the surviving entries.
    link = links;
    for (i = 0; i < SAVE_BLOCK_COUNT; i++, link++) {
        if (*link != SAVE_LINK_FREE && !(used[(i & SAVE_LINK_MASK) / 32] & (1 << (i & 31)))) {
            *link = SAVE_LINK_FREE;
            u32 offset = (u32)link - (u32)gSaveDirectory;
            Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
            Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
        }
    }

    // Prune stale list indices and duplicates.
    for (listIndex = 0; sSaveListKinds[listIndex] != -1; listIndex++) {
        BOOL valid = FALSE;
        s32 j;
        s32 k;
        SaveEntry *items;
        kind = sSaveListKinds[listIndex];

        entry = Save_FindEntry(SAVE_ENTRIES, kind + SAVE_LIST_KIND(0), 0, TRUE);
        if (entry != NULL && !Save_ReadEntryData(entry, sSaveLists[kind].list)) {
            valid = TRUE;
        }
        if (!valid) {
            Save_ResetList(kind);
        } else {
            items = SAVE_ENTRIES;

            *sSaveLists[kind].unk_04 = 0;
            *sSaveLists[kind].count = sSaveLists[kind].list[0];
            j = 0;
            while (j < *sSaveLists[kind].count) {
                s32 index = sSaveLists[kind].list[j + 1];
                SaveEntry *slot = &items[index];
                s32 raw;
                if (index < 0 || ((u32)slot - (u32)entries) / sizeof(*slot) >= SAVE_BLOCK_COUNT ||
                    (raw = slot->raw) == -1 || SAVE_ENTRY_KIND(raw) != kind) {
                    Save_RemoveListIndex(kind, j + 1);
                } else {
                    j++;
                }
            }
            for (j = 0; j < *sSaveLists[kind].count; j++) {
                k = j + 1;
                while (k < *sSaveLists[kind].count) {
                    if (sSaveLists[kind].list[j + 1] == sSaveLists[kind].list[k + 1]) {
                        Save_RemoveListIndex(kind, k + 1);
                    } else {
                        k++;
                    }
                }
            }
        }
    }

    // Reattach orphaned kind-3 entries to their list.
    for (i = 0; sSaveRecoverKinds[i] != -1; i++) {
        entry = SAVE_ENTRIES;
        while (entry != NULL) {
            s32 kind = sSaveRecoverKinds[i];
            entry = Save_FindEntry(entry, kind, 0, FALSE);
            if (entry != NULL) {
                s32 count;
                s32 pos = 1;
                SaveList *list = &sSaveLists[kind];
                count = *list->count;
                for (; pos < count + 1; pos++) {
                    if (entry == &SAVE_ENTRIES[list->list[pos]]) {
                        break;
                    }
                }
                if (pos >= count + 1) {
                    u32 next = count + 1;
                    list->list[pos] = ((u32)entry - (u32)entries) >> 2;
                    list->list[0] = next;
                    *list->count = next;
                    u32 offset = (u32)entry - (u32)gSaveDirectory;
                    Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
                    Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
                }
                entry++;
            }
        }
    }

    // Discard unlisted entries of the remaining list kinds.
    s32 removeIndex;
    for (removeIndex = 0; sSaveDiscardKinds[removeIndex] != -1; removeIndex++) {
        entry = SAVE_ENTRIES;
        while (entry != NULL) {
            s32 kind = sSaveDiscardKinds[removeIndex];
            entry = Save_FindEntry(entry, kind, 0, FALSE);
            if (entry != NULL) {
                SaveList *list = &sSaveLists[kind];
                s32 count = *list->count;
                s32 pos;
                for (pos = 1; pos < count + 1; pos++) {
                    if (entry == &SAVE_ENTRIES[list->list[pos]]) {
                        break;
                    }
                }
                if (pos >= count + 1) {
                    Save_FreeEntry(entry);
                    u32 offset = (u32)entry - (u32)gSaveDirectory;
                    Save_MarkBlockDirty(sSaveCopies[0].directory + offset);
                    Save_MarkBlockDirty(sSaveCopies[1].directory + offset);
                }
                entry++;
            }
        }
    }
    Save_EndRead();
}

// Check both directories, then try the profile and story copies they select.
BOOL Save_Load(void) {
    s32 size;
    u32 language;
    u32 points;
    u16 saved;
    BOOL found = FALSE;
    u8 *dirs[2];
    s32 i;

    language = SAVE_PROFILE->language;
    dirs[0] = Heap_Alloc(SAVE_DIR_SIZE, 4, 0);
    dirs[1] = Heap_Alloc(SAVE_DIR_SIZE, 4, 0);
    {
        BOOL valid[2] = { FALSE, FALSE };

        gSaveIoError = TRUE;
        for (i = 0; i < 2; i++) {
            u8 *dir = dirs[i];
            if (Save_ReadDirectory(dir, i)) {
                break;
            }
            if (!Save_CheckDirectory(dir)) {
                valid[i] = TRUE;
            }
        }
        Save_SetDirectoryDirty(0, TRUE);
        Save_SetDirectoryDirty(1, TRUE);
        BOOL firstValid;
        if (!gSaveIoError && ((firstValid = valid[0]) || valid[1])) {
            s32 copy = !firstValid;

            // Prefer copy 1 only when it is exactly one generation ahead.
            if (firstValid && valid[1]) {
                u32 a = ((SaveHeader *)dirs[0])->generation;
                u32 b = ((SaveHeader *)dirs[1])->generation;
                if (a < b && b - a == 1) {
                    copy = 1;
                }
            }
            points = SAVE_PROFILE->duelPoints;
            saved = PROFILE_WORDS_C0[11];
            // Fall back to the profile referenced by the other directory.
            for (i = 0; i < 2; i++, copy ^= 1) {
                if (valid[copy]) {
                    s32 profile;
                    found = TRUE;
                    profile = ((SaveHeader *)dirs[copy])->profile;
                    Save_BeginRead();
                    Save_ReadProfile(gSaveProfile, profile);
                    Save_EndRead();
                    if (!gSaveIoError && !Save_CheckProfile(gSaveProfile)) {
                        gSaveLoadState = 1;
                        break;
                    }
                }
            }
            if (gSaveRetry && gSaveLoadState == 1) {
                SAVE_PROFILE->duelPoints = points;
                PROFILE_WORDS_C0[11] = saved;
            }
            if (found) {
                BOOL storyLoaded = FALSE;

                Save_SetDirectoryDirty(copy, FALSE);
                Save_SetDirectoryDirty(1 ^ copy, TRUE);
                MIi_CpuCopyFast(dirs[copy], gSaveDirectory, SAVE_DIR_SIZE);
                gSaveDirectoryGeneration = SAVE_HEADER->generation;
                gSaveProfileCopy = SAVE_HEADER->profile;
                gSaveRecordACopy = SAVE_HEADER->recordA;
                gSaveRecordBCopy = SAVE_HEADER->recordB;
                gSaveLastBlock = SAVE_HEADER->lastBlock;
                gSaveLastSlot = SAVE_HEADER->lastSlot;
                Save_BeginRead();
                if (gSaveMode == 0 && !gSaveRetry) {
                    gSaveStoryCopy = SAVE_HEADER->story;

                    for (i = 0; i < 2; i++) {
                        SaveStory *story = SAVE_STORY;

                        // Computing the split here keeps the same live values across the two calls.
                        if (!Save_ReadSection(sSaveCopies[gSaveStoryCopy].story, gStorySave,
                                            SAVE_STORY_SIZE, size = (u32)&story->checksum - (u32)SAVE_STORY, NULL) &&
                            !Save_CheckSection(gStorySave, sSaveStoryTag, story, size, TRUE)) {
                            storyLoaded = TRUE;
                            break;
                        }
                        gSaveStoryCopy ^= 1;
                    }
                    // A corrupt story can be reset independently of the profile.
                    if (!storyLoaded) {
                        MI_CpuFill8(gStorySave, 0, SAVE_STORY_SIZE);
                        strcpy((char *)gStorySave + 4, sSaveInitialStoryPath);
                        Save_SetVariable(10200, 1);
                    }
                }
                Save_EndRead();
                Save_RepairDirectory();
            }
        }
    }
    Heap_Free(dirs[0]);
    Heap_Free(dirs[1]);
    if (found) {
        if (gSaveLoadState == 1) {
            BOOL hadProps = Card_ArePropsLoaded();
            BOOL hadInternalIds;
            if (!hadProps) {
                Card_ReloadProps();
            }
            hadInternalIds = Card_AreInternalIdsLoaded();
            if (!hadInternalIds) {
                Card_ReloadInternalIds();
            }
            Save_RefreshDeckBits();
            Save_CheckLimitLists();
            if (!hadProps) {
                Card_FreeProps();
            }
            if (!hadInternalIds) {
                Card_FreeInternalIds();
            }
        } else {
            Save_InitProfile();
            func_02010134();
        }
    } else {
        gSaveLoadState = -1;
        Save_Reset();
        return TRUE;
    }
    SAVE_PROFILE->language = language;
    if (!gSaveIoError) {
        return TRUE;
    }
    return FALSE;
}

BOOL Save_Reload(void) {
    s32 result;

    data_020b988c.unk_6C &= 0xFFFEFFFF;
    if (gSaveMode == 0) {
        return 0;
    }
    gSaveMode = 0;
    gSaveRetry = TRUE;
    result = Save_Load();
    gSaveRetry = FALSE;
    return result;
}

void Save_UpdateMilestones(void) {
    s32 count;
    s32 total;
    s32 i;
    s32 percent;
    BOOL hadProps;
    BOOL hadInternalIds;

    // The play timer counts frames at 60 Hz. Each event stores a 10-bit sequence number.
    if (SAVE_PROFILE->frames / 60 / 60 / 60 >= 50 && SaveEvent_GetOrder(SAVE_PROFILE->stamps[110]) == EVENT_UNSET) {
        SaveEvent_TryAppend(110);
    }
    if (SAVE_PROFILE->frames / 60 / 60 / 60 >= 100 && SaveEvent_GetOrder(SAVE_PROFILE->stamps[111]) == EVENT_UNSET) {
        SaveEvent_TryAppend(111);
        SAVE_PROFILE->rewards[0] |= 0x80;
        SaveEvent_TryAppend(325);
    }
    if (SAVE_PROFILE->frames / 60 / 60 / 60 >= 150 && SaveEvent_GetOrder(SAVE_PROFILE->stamps[112]) == EVENT_UNSET) {
        SaveEvent_TryAppend(112);
    }
    if (SAVE_PROFILE->frames / 60 / 60 / 60 >= 200 && SaveEvent_GetOrder(SAVE_PROFILE->stamps[113]) == EVENT_UNSET) {
        SaveEvent_TryAppend(113);
    }
    if (SAVE_PROFILE->frames / 60 / 60 / 60 >= 250 && SaveEvent_GetOrder(SAVE_PROFILE->stamps[114]) == EVENT_UNSET) {
        SaveEvent_TryAppend(114);
    }
    if (SAVE_PROFILE->frames / 60 / 60 / 60 >= 300 && SaveEvent_GetOrder(SAVE_PROFILE->stamps[115]) == EVENT_UNSET) {
        SaveEvent_TryAppend(115);
        u8 *rewards = SAVE_PROFILE->rewards;
        rewards[1] |= 1;
        SaveEvent_TryAppend(326);
    }

    // The total excludes the dummy card, tokens, the Egyptian Gods, the two Speed Worlds,
    // seven entries from the alternate-art range and Shiba-Warrior Taro.
    i = 0;
    total = 0;
    count = 0;
    hadProps = Card_ArePropsLoaded();
    if (!hadProps) {
        Card_ReloadProps();
    }
    hadInternalIds = Card_AreInternalIdsLoaded();
    if (!hadInternalIds) {
        Card_ReloadInternalIds();
    }
    do {
        s32 cid = Card_GetCid(i + 1);
        if (!Card_IsToken(cid) && cid != CID_OBELISK_THE_TORMENTOR && cid != CID_SLIFER_THE_SKY_DRAGON &&
            cid != CID_THE_WINGED_DRAGON_OF_RA && cid != 0x0D48 && cid != 0x0DAC && cid != 0x0F09 &&
            cid != 0x0F0A && cid != 0x0F0B && cid != 0x0F0D && cid != 0x0F11 && cid != 0x0F12 &&
            cid != 0x0F13 && cid != CID_SHIBA_WARRIOR_TARO) {
            if (Card_WasAcquired(cid)) {
                count++;
            }
            total++;
        }
        i++;
    } while (i < CARD_RECORD_COUNT - 1);
    if (!hadProps) {
        Card_FreeProps();
    }
    if (!hadInternalIds) {
        Card_FreeInternalIds();
    }
    percent = total == 0 ? 0 : count * 100 / total;
    if (percent >= 50) {
        SaveEvent_TryAppend(116);
    }
    if (percent >= 55) {
        SaveEvent_TryAppend(117);
    }
    if (percent >= 60) {
        SaveEvent_TryAppend(118);
    }
    if (percent >= 65) {
        SaveEvent_TryAppend(119);
    }
    if (percent >= 70) {
        SaveEvent_TryAppend(120);
        u8 *rewards = SAVE_PROFILE->rewards;
        rewards[1] |= 2;
        SaveEvent_TryAppend(327);
    }
    if (percent >= 75) {
        SaveEvent_TryAppend(121);
    }
    if (percent >= 80) {
        SaveEvent_TryAppend(122);
    }
    if (percent >= 85) {
        SaveEvent_TryAppend(123);
    }
    if (percent >= 90) {
        SaveEvent_TryAppend(124);
    }
    if (percent >= 95) {
        SaveEvent_TryAppend(125);
    }
    if (percent >= 100) {
        SaveEvent_TryAppend(126);
        u8 *rewards = SAVE_PROFILE->rewards;
        rewards[1] |= 4;
        SaveEvent_TryAppend(328);
    }
}

BOOL Save_CommitProfile(void) {
    Save_UpdateMilestones();
    Save_BeginWrite();
    Save_FlushProfile();
    Save_EndWrite();
    if (gSaveIoError == 0) {
        return TRUE;
    }
    return FALSE;
}

BOOL Save_CommitStory(void) {
    s32 copy;
    u32 tag;

    Save_UpdateMilestones();
    Save_BeginWrite();
    Save_WriteProfile();
    tag = sSaveStoryTag;
    SaveStory *value = SAVE_STORY;
    gSaveStoryCopy ^= 1;
    copy = gSaveStoryCopy;
    SAVE_HEADER->story = copy;
    Save_WriteSection(SAVE_STORY, sSaveCopies[copy].story, SAVE_STORY_SIZE,
                  tag, value, (u32)&value->checksum - (u32)SAVE_STORY, TRUE);
    Save_EndWrite();
    return gSaveIoError;
}

BOOL Save_Reset(void) {
    Save_InitProfile();
    func_02010134();
    Save_ResetLists();
    gSaveLoadState = -1;
    data_020b98ec[0x1C] = 0;
    return TRUE;
}

void Save_ResetLists(void) {
    u16 saved20 = gSaveDirectoryGeneration;
    u16 saved1e = gSaveProfileCopy;
    u16 saved18 = gSaveRecordACopy;
    u16 saved08 = gSaveRecordBCopy;
    u16 saved14 = gSaveStoryCopy;
    u16 saved12 = gSaveHasProfile;

    Save_ResetDirectory();
    gSaveDirectoryGeneration = saved20;
    gSaveProfileCopy = saved1e;
    gSaveRecordACopy = saved18;
    gSaveRecordBCopy = saved08;
    gSaveStoryCopy = saved14;
    gSaveHasProfile = saved12;
    gSaveLoadState = -1;
}

u32 Save_NextGeneration(void) {
    return ++sSaveGeneration;
}

// Initialize ten profile bytes and enable the first bit in each of four masks.
void func_0202df98(void) {
    PROFILE_BYTES_20[0xE + 0] = 1;
    PROFILE_BYTES_20[0xE + 1] = 1;
    PROFILE_BYTES_20[0xE + 2] = 1;
    PROFILE_BYTES_20[0xE + 3] = 0;
    PROFILE_BYTES_20[0xE + 4] = 0;
    PROFILE_BYTES_20[0xE + 5] = 0;
    PROFILE_BYTES_20[0xE + 6] = 0;
    PROFILE_BYTES_20[0xE + 7] = 0;
    PROFILE_BYTES_20[0xE + 8] = 3;
    PROFILE_BYTES_20[0xE + 9] = 0x1F;
    ((u32 *)gSaveProfile)[0x44 / 4 + 0] |= 1;
    ((u32 *)gSaveProfile)[0x44 / 4 + 1] |= 1;
    ((u32 *)gSaveProfile)[0x44 / 4 + 2] |= 1;
    ((u32 *)gSaveProfile)[0x44 / 4 + 3] |= 1;
}

// Likely appearance settings. Two packed choices also set bits in separate unlock masks.
void Save_InitAppearance(void) {
    SaveProfile *profile = SAVE_PROFILE;
    s32 i;

    profile->appearance = 0;
    profile->appearance |= 1 << 0;
    profile->appearance |= 1 << 5;
    profile->appearance |= 1 << 10;
    profile->appearance |= 13 << 15;
    profile->appearance |= 1 << 28;
    PROFILE_WORDS_40[12] = 0x4210;
    for (i = 0; i < PROFILE_WEIGHT_COUNT; i++) {
        profile->evaluationWeights[i] = 20;
    }
    profile->partsC |= 1 << (((SAVE_PROFILE->appearance & 0x7C00) >> 10) - 1);
    Save_SetVariable(10878, 1);
    profile->partsD |= 1 << (((SAVE_PROFILE->appearance & 0xF8000) >> 15) - 1);
    data_020b8f4c[12] = 1;
    data_020b8f4c[13] = 0;
    data_020b8f4c[14] = 0;
    data_020b8f4c[15] = 1;
    data_020b8f4c[16] = 0;
    data_020b8f4c[17] = 0;
    Save_InitProfileBytes((SAVE_PROFILE->appearance & 0x100000) >> 20);
}

void Save_InitProfile(void) {
    u32 language = SAVE_PROFILE->language;
    s32 i;

    MI_CpuFill8((u8 *)SAVE_PROFILE + 4, 0, SAVE_PROFILE_SIZE - 8);
    if (!gSaveMode) {
        MI_CpuFill8(gStorySave, 0, SAVE_STORY_SIZE);
        strcpy((char *)gStorySave + 4, sSaveInitialStoryPath);
        Save_SetVariable(10200, 1);
    }
    SAVE_PROFILE->unk_3330 = 0xBF9ACA0;
    SAVE_PROFILE->signature[0] = 'W';
    SAVE_PROFILE->signature[1] = 'C';
    SAVE_PROFILE->signature[2] = 'S';
    SAVE_PROFILE->signature[3] = '9';
    for (i = 0; i < 8; i++) {
        SAVE_PROFILE->unk_3327[i] = 0;
    }
#if SAVE_RECOVERY_DP != SAVE_INITIAL_DP
    SAVE_PROFILE->duelPoints = sReplacingCorruptProfile ? SAVE_RECOVERY_DP : SAVE_INITIAL_DP;
#else
    SAVE_PROFILE->duelPoints = SAVE_INITIAL_DP;
#endif
    SAVE_PROFILE->language = language;
    SAVE_PROFILE->playerName[0] = 0;
    SaveProfile *profile = SAVE_PROFILE;
    profile->textLanguage = (u8)SAVE_PROFILE->language;
    if (SAVE_PROFILE->textLanguage == 6) {
        profile->textLanguage = 1;
    }
    Save_InitStarterDecks();
    i = 0;
    Save_SetListFlag(0, 0, TRUE);
    Save_SetListFlag(0, 1, TRUE);
    LimitList_Select(0, 0);
    SAVE_PROFILE->flags[0] |= 1 << 17;
    SAVE_PROFILE->flags[0] |= 1 << 18;
    SAVE_PROFILE->flags[0] |= 1 << 19;
    SAVE_PROFILE->flags[0] |= 1 << 20;
    SAVE_PROFILE->flags[0] |= 1 << 21;
    SAVE_PROFILE->flags[0] |= 1 << 22;
    // Look up each pair of ids before setting the corresponding flag.
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(173, 174) / 32] |= 1 << (DuelRecords_FindPair(173, 174) % 32);
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(175, 176) / 32] |= 1 << (DuelRecords_FindPair(175, 176) % 32);
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(177, 178) / 32] |= 1 << (DuelRecords_FindPair(177, 178) % 32);
    SAVE_PROFILE->flags[3] |= 1 << 21;
    SAVE_PROFILE->flags[3] |= 1 << 22;
    SAVE_PROFILE->flags[3] |= 1 << 23;
    SAVE_PROFILE->flags[3] |= 1 << 24;
    SAVE_PROFILE->flags[3] |= 1 << 25;
    SAVE_PROFILE->flags[3] |= 1 << 26;
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(233, 234) / 32] |= 1 << (DuelRecords_FindPair(233, 234) % 32);
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(235, 236) / 32] |= 1 << (DuelRecords_FindPair(235, 236) % 32);
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(237, 238) / 32] |= 1 << (DuelRecords_FindPair(237, 238) % 32);
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(239, 240) / 32] |= 1 << (DuelRecords_FindPair(239, 240) % 32);
    SAVE_PROFILE->pairFlags[DuelRecords_FindPair(241, 242) / 32] |= 1 << (DuelRecords_FindPair(241, 242) % 32);
    SAVE_PROFILE->flags_331C |= 1;
    SAVE_PROFILE->flags_331C |= 2;
    SAVE_PROFILE->flags_331C |= 4;
    SAVE_PROFILE->flags_331C |= 8;
    SAVE_PROFILE->selected = 64;
    SAVE_PROFILE->selectionFlags[SAVE_PROFILE->selected / 32] |= 1 << (SAVE_PROFILE->selected % 32);
    Save_InitVariables();
    Save_InitAppearance();
    func_0202df98();
    for (; i < EVENT_COUNT; i++) {
        SAVE_PROFILE->stamps[i] = SaveEvent_OnDay(EVENT_UNSET, -1);
    }
    SAVE_PROFILE->flag0 = 1;
    SAVE_PROFILE->flag1 = 0;
    SAVE_PROFILE->ruby = 0;
    data_021268ec[22] = 0x1C18;
    data_021268ec[23] = 8;
}

u8 *Save_GetStoryData(void) {
    u8 *ptr = (u8 *)gStorySave + 4;
    return ptr;
}

BOOL Save_HasProfile(void) {
    if (gSaveLoadState > 0) {
        return TRUE;
    }
    return FALSE;
}

u32 Save_HasSignatureError(void) {
    return gSaveSignatureError;
}

// The meaning of this word at the end of the save globals is still unknown.
u32 func_0202e50c(void) {
    return data_02122980;
}

BOOL Save_SetEventFlag(s32 id, BOOL enabled) {
    if (enabled) {
        *(u32 *)(gSaveProfile + (id / 32) * 4 + 0x23A8) |= 1 << (id % 32);
        SaveEvent_TryAppend(id + 207);
    } else {
        *(u32 *)(gSaveProfile + (id / 32) * 4 + 0x23A8) &= ~(1 << (id % 32));
    }
    return TRUE;
}

u32 Save_TestEventFlag(s32 id) {
    return *(u32 *)(gSaveProfile + (id / 32) * 4 + 0x23A8) & (1 << (id % 32));
}

void Save_RefreshDeckBits(void) {
    NamedDeck deck;
    s32 id;
    u32 *bitmap = (u32 *)((u8 *)&gSaveProfile + 0x820);

    memset(bitmap, 0, 0x30);
    id = 0;
    do {
        if (Save_ReadDeck(id, &deck)) {
            bitmap[id / 32] |= 1 << (id % 32);
        }
        id++;
    } while (id < 0x100);
}

BOOL Save_HasDeck(s32 unused, s32 id) {
    return (PROFILE_DECK_FLAGS[id / 32] >> (id % 32)) & 1;
}

// Deck records on the cartridge. The name precedes a delta-coded list of sorted
// property indices. A trailing bitmap marks cards belonging to the side deck.

#define SIDE_FLAG 0x8000
#define INDEX_MASK 0x7FFF
#define INDEX_MAX 0x3FFF
#define MAX_CARDS 90
#define SIDE_BYTES 12

void Save_SetDeckFlag(s32 mode, s32 index, BOOL value) {
    s32 bit = index % 32;
    u32 *words = (u32 *)gSaveProfile;

    words += 0x208;
    words[index / 32] = (words[index / 32] & ~(1u << bit)) | ((u32)value << bit);
}

s32 Save_PackDeck(PackedDeck *buffer, const NamedDeck *src) {
    s32 indices[MAX_CARDS];
    u8 deltas[150];
    s32 i, j, n;
    s32 count;
    s32 delta;
    s32 length;
    s32 sides;
    s32 bitmapLength;
    s32 nameLength;
    s32 size;

    if (src->deck.mainCount > 60 || src->deck.extraCount > 15 || src->deck.sideCount > 15) {
        return 0;
    }
    count = 0;
    for (i = 0; i < src->deck.mainCount; i++) {
        indices[count] = Card_GetPropIndex(src->deck.main[i]);
        count++;
    }
    for (i = 0; i < src->deck.extraCount; i++) {
        indices[count] = Card_GetPropIndex(src->deck.extra[i]);
        count++;
    }
    for (i = 0; i < src->deck.sideCount; i++) {
        indices[count] = Card_GetPropIndex(src->deck.side[i]);
        indices[count] |= SIDE_FLAG;
        count++;
    }

    for (i = 0; i < count; i++) {
        for (j = i + 1; j < count; j++) {
            if ((indices[i] & INDEX_MASK) > (indices[j] & INDEX_MASK)) {
                s32 tmp = indices[i];

                indices[i] = indices[j];
                indices[j] = tmp;
            }
        }
    }

    // The encoder stores a zero-based position. The decoder subtracts one from a nonzero marker.
    buffer->marker = 0;
    for (i = 0; i < count; i++) {
        if ((indices[i] & INDEX_MASK) == Card_GetPropIndex(src->markerCid)) {
            buffer->marker = i;
        }
    }

    // Prefixes 250..255 add multiples of 250. A smaller byte finishes the delta.
    length = 0;
    for (i = 1; i < count; i++) {
        s32 k;

        delta = (indices[i] & INDEX_MASK) - (indices[i - 1] & INDEX_MASK);
        for (k = 0; k < 10; k++) {
            if (delta < 250) {
                deltas[length] = delta;
                length++;
                break;
            }
            if (delta >= 1500) {
                delta -= 1500;
                deltas[length] = 255;
            } else if (delta >= 1250) {
                delta -= 1250;
                deltas[length] = 254;
            } else if (delta >= 1000) {
                delta -= 1000;
                deltas[length] = 253;
            } else if (delta >= 750) {
                delta -= 750;
                deltas[length] = 252;
            } else if (delta >= 500) {
                delta -= 500;
                deltas[length] = 251;
            } else {
                delta -= 250;
                deltas[length] = 250;
            }
            length++;
        }
    }

    if (src->nameLanguage == 0) {
        buffer->type = 0;
        buffer->special = 0;
    } else if (src->nameLanguage == 6) {
        buffer->type = 1;
        buffer->special = 1;
    } else {
        buffer->type = 1;
        buffer->special = 0;
    }
    buffer->flag = src->unk_18;
    buffer->count = count;
    // The original reads the first index even when count is zero.
    buffer->first = indices[0];

    for (i = 0; i < 148; i++) {
        buffer->bytes[i] = 0;
    }
    nameLength = 0;
    for (n = 0; n < 20; n++) {
        buffer->bytes[n] = src->name[n];
        nameLength++;
    }
    for (i = 0; i < length; i++) {
        buffer->bytes[nameLength + i] = deltas[i];
    }
    sides = 0;
    for (i = 0; i < count; i++) {
        if ((indices[i] & SIDE_FLAG) == SIDE_FLAG) {
            buffer->bytes[length + nameLength + i / 8] |= (u8)(1 << (i % 8));
            sides++;
        }
        if (sides >= 15) {
            break;
        }
    }
    bitmapLength = SIDE_BYTES;
    for (i = SIDE_BYTES - 1; i >= 0; i--) {
        if (buffer->bytes[length + nameLength + i] != 0) {
            break;
        }
        bitmapLength--;
    }
    size = 4 + nameLength + length + bitmapLength;
    if (size >= 125 && size <= 127) {
        size = 128;
    }
    return size;
}

BOOL Save_UnpackDeck(NamedDeck *dest, PackedDeck *buffer) {
    u16 indices[MAX_CARDS];
    s32 i;
    s32 nameLength;
    s32 index;
    s32 count;
    s32 mainCount, sideCount, extraCount;

    memset(dest, 0, sizeof(NamedDeck));
    if (buffer->special != 0) {
        dest->nameLanguage = 6;
    } else if (buffer->type == 0) {
        dest->nameLanguage = 0;
    } else {
        dest->nameLanguage = 1;
    }
    dest->unk_18 = buffer->flag;
    dest->markerCid = buffer->marker;
    if (buffer->count > MAX_CARDS) {
        return FALSE;
    }
    if (buffer->marker > buffer->count) {
        return FALSE;
    }
    if (buffer->first > INDEX_MAX) {
        return FALSE;
    }

    nameLength = 0;
    for (i = 0; i < 20; i++) {
        dest->name[i] = buffer->bytes[i];
        nameLength++;
    }
    dest->name[20] = 0;
    dest->deck.mainCount = 0;
    dest->deck.sideCount = 0;
    dest->deck.extraCount = 0;
    dest->markerCid = 0;
    if (buffer->count == 0) {
        return TRUE;
    }

    for (i = 0; i < MAX_CARDS; i++) {
        indices[i] = 0;
    }

    s32 length = 0;

    count = 1;
    index = buffer->first;
    indices[0] = index;
    if (buffer->count >= 2) {
        for (i = 0; i < 150; i++) {
            u32 code = buffer->bytes[nameLength + i];

            if (code >= 255) {
                index += 1500;
            } else if (code >= 254) {
                index += 1250;
            } else if (code >= 253) {
                index += 1000;
            } else if (code >= 252) {
                index += 750;
            } else if (code >= 251) {
                index += 500;
            } else if (code >= 250) {
                index += 250;
            } else {
                index += code;
                indices[count] = index;
                if (index > INDEX_MAX) {
                    return FALSE;
                }
                count++;
            }
            length++;
            if (count >= buffer->count) {
                break;
            }
        }
    }

    mainCount = 0;
    sideCount = 0;
    extraCount = 0;
    for (i = 0; i < count; i++) {
        u16 cid = Card_GetCid(indices[i]);
        u8 bit = 1 << (i % 8);

        if (sideCount < 15 && (buffer->bytes[length + nameLength + i / 8] & bit)) {
            dest->deck.side[sideCount] = cid;
            sideCount++;
        } else if (Card_IsSynchro(cid) || Card_IsFusion(cid)) {
            if (extraCount < 15) {
                dest->deck.extra[extraCount] = cid;
                extraCount++;
            }
        } else if (mainCount < 60) {
            dest->deck.main[mainCount] = cid;
            mainCount++;
        }
    }
    dest->deck.extraCount = extraCount;
    dest->deck.mainCount = mainCount;
    dest->deck.sideCount = sideCount;
    if (buffer->marker >= 1) {
        dest->markerCid = *(indices + buffer->marker - 1);
    } else {
        dest->markerCid = 0;
    }
    return TRUE;
}

// Extra records of the cartridge save. List positions include a leading count byte.
// The tag of the first entry is 0xFC bytes from the start of the list.

#define SAVE_TAG_START 0xFC
#define SAVE_LIMIT_BYTES 0x280
#define SAVE_LIMIT_COUNT 85
#define SAVE_LIMIT_FLAGS 0x23B4
#define SAVE_ID_COUNT 190

typedef struct {
    /* 0x00 */ u8 slots[SAVE_TAG_START];
    /* 0xFC */ u8 tags[SAVE_ID_COUNT];
} TaggedList;

#define SAVE_TAGS(kind) (((TaggedList *)sSaveLists[kind].list)->tags)

// Save kind zero uses one flag bit per record and a packed buffer of up to 152 bytes.
BOOL Save_ReadDeck(s32 id, NamedDeck *record) {
    PackedDeck buffer;
    BOOL result = FALSE;
    BOOL success = TRUE;
    s32 lookup;

    memset(&buffer, 0, sizeof(buffer));
    lookup = Save_ReadFile(SAVE_DECK, id, &buffer, TRUE);
    if ((lookup | gSaveIoError) == 0) {
        Save_UnpackDeck(record, &buffer);
        return success;
    }
    return result;
}

BOOL Save_WriteDeck(s32 id, const NamedDeck *record) {
    PackedDeck *buffer = Heap_Alloc(sizeof(PackedDeck), 4, 0);
    s32 size;
    BOOL result = FALSE;

    if (record != NULL) {
        size = Save_PackDeck(buffer, record);
    } else {
        size = 1;
    }
    Save_WriteFile(buffer, SAVE_DECK, id, size, TRUE, TRUE);
    if (gSaveIoError == 0) {
        Save_SetDeckFlag(0, id, TRUE);
        result = TRUE;
    }
    if (buffer != NULL) {
        Heap_Free(buffer);
    }
    return result;
}

BOOL Save_DeleteDeck(s32 id) {
    BOOL result = FALSE;
    s32 found = Save_DeleteFile(SAVE_DECK, id, TRUE);

    if ((found | gSaveReadError | gSaveChecksumError) == 0) {
        result = TRUE;
    }
    Save_SetDeckFlag(0, id, FALSE);
    return result;
}

BOOL Save_ReadDeckByMode(s32 mode, s32 id, NamedDeck *record) {
    if (mode == 0) {
        return Save_ReadDeck(id, record);
    }
    return FALSE;
}

BOOL Save_WriteDeckByMode(s32 mode, s32 id, const NamedDeck *record) {
    switch (mode) {
    case 0:
        return Save_WriteDeck(id, record);
    case 1:
        Save_SetDeckFlag(1, id, TRUE);
        return TRUE;
    default:
        return FALSE;
    }
}

BOOL Save_DeleteDeckByMode(s32 mode, s32 id) {
    switch (mode) {
    case 0:
        return Save_DeleteDeck(id);
    case 1:
        Save_SetDeckFlag(1, id, FALSE);
        return TRUE;
    default:
        return FALSE;
    }
}

// Bank 1 spans three words. Banks other than 1 take a bit in a single word.
BOOL Save_SetListFlag(s32 bank, s32 index, BOOL set) {
    if (bank != 0 && bank == 1) {
        if (index >= 0x60) {
            return FALSE;
        }
        if (index >= 0x40) {
            index -= 0x40;
            bank += 2;
        } else if (index >= 0x20) {
            index -= 0x20;
            bank += 1;
        }
    }

    if (set) {
        *(u32 *)(&gSaveProfile[bank * 4] + SAVE_LIMIT_FLAGS) |= 1u << index;
    } else {
        *(u32 *)(&gSaveProfile[bank * 4] + SAVE_LIMIT_FLAGS) &= ~(1u << index);
    }
    return TRUE;
}

u32 Save_GetListFlag(s32 bank, s32 index) {
    if (bank != 0 && bank == 1) {
        if (index >= 0x60) {
            return 0;
        }
        if (index >= 0x40) {
            index -= 0x40;
            bank += 2;
        } else if (index >= 0x20) {
            index -= 0x20;
            bank += 1;
        }
    }

    return *(u32 *)(&gSaveProfile[bank * 4] + SAVE_LIMIT_FLAGS) & (1u << index);
}

// Drop the availability bit of every limit list that can no longer be read.
void Save_CheckLimitLists(void) {
    u8 buffer[SAVE_LIMIT_BYTES];
    u32 *flags = (u32 *)((u32)gSaveProfile + SAVE_LIMIT_FLAGS);
    s32 index;

    for (index = 0; index < SAVE_LIMIT_COUNT; index++) {
        s32 bank = index / 32 + 1;

        if ((flags[bank] & (1u << (index % 32))) != 0 && !Save_ReadLimitList(index, NULL, buffer)) {
            flags[bank] &= ~(1u << (index % 32));
        }
    }
}

// Read the tag on request. The index in the list is one-based.
BOOL Save_ReadLimitList(s32 index, u8 *tag, void *buffer) {
    SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_LIMIT_LIST, index, TRUE);
    s32 pos = Save_FindListPosition(SAVE_LIMIT_LIST, Save_GetEntryIndex(entry));

    if (entry == NULL || pos == -1) {
        Save_SetListFlag(1, index, FALSE);
        return FALSE;
    }
    if (tag != NULL) {
        *tag = SAVE_TAGS(SAVE_LIMIT_LIST)[pos - 1];
    }
    Save_ReadEntry(entry, buffer, TRUE);
    if (gSaveReadError || gSaveChecksumError) {
        return FALSE;
    }
    return TRUE;
}

// Replace a saved list in place or free an orphaned directory entry before appending.
s32 Save_WriteLimitListBytes(s32 index, s32 tag, const void *buffer, s32 size) {
    SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_LIMIT_LIST, index, TRUE);
    s32 pos = Save_FindListPosition(SAVE_LIMIT_LIST, Save_GetEntryIndex(entry));

    Save_BeginWrite();
    if (entry != NULL && pos != -1) {
        SAVE_TAGS(SAVE_LIMIT_LIST)[pos - 1] = tag;
        Save_ReplaceListEntry(SAVE_LIMIT_LIST, pos - 1, buffer, size, FALSE);
    } else {
        if (entry != NULL) {
            Save_FreeEntry(entry);
        }
        SAVE_TAGS(SAVE_LIMIT_LIST)[Save_CountEntries(SAVE_LIMIT_LIST, NULL, NULL)] = tag;
        if (!Save_AppendListEntry(SAVE_LIMIT_LIST, index, buffer, size, FALSE)) {
            Save_SetListFlag(1, index, TRUE);
        }
    }
    Save_EndWrite();
    return 0;
}

s32 Save_WriteLimitList(s32 index, s32 tag, const void *buffer) {
    return Save_WriteLimitListBytes(index, tag, buffer, SAVE_LIMIT_BYTES);
}

BOOL Save_DeleteLimitList(s32 index) {
    BOOL removed;
    s32 pos;
    SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_LIMIT_LIST, index, TRUE);

    pos = Save_FindListPosition(SAVE_LIMIT_LIST, Save_GetEntryIndex(entry));
    removed = FALSE;

    Save_BeginWrite();
    if (entry != NULL && pos != -1) {
        s32 count = Save_CountEntries(SAVE_LIMIT_LIST, NULL, NULL);
        s32 i;

        for (i = pos - 1; i < count; i++) {
            sSaveLists[SAVE_LIMIT_LIST].list[i + SAVE_TAG_START] =
                sSaveLists[SAVE_LIMIT_LIST].list[i + SAVE_TAG_START + 1];
        }
        Save_RemoveListEntry(SAVE_LIMIT_LIST, pos);
        Save_SetListFlag(1, index, FALSE);
        removed = TRUE;
    } else if (entry != NULL) {
        Save_FreeEntry(entry);
        removed = TRUE;
    }
    Save_EndWrite();
    return removed;
}

// Keep the newest generation observed across all 64 slots. The 128-byte payload and its CRC32 occupy two blocks.
BOOL Save_ReadRecords3(SaveRecord3 *records) {
    s32 i = 0;

    MI_CpuFill8(records, 0, SAVE_RECORD3_COUNT * sizeof(SaveRecord3));
    if (Save_CountEntries(SAVE_KIND_3, NULL, NULL) == 0) {
        return FALSE;
    }
    Save_BeginRead();
    for (; i < *sSaveLists[SAVE_KIND_3].count; i++) {
        SaveEntry *entry = &SAVE_ENTRIES[sSaveLists[SAVE_KIND_3].list[i + 1]];

        SaveEntry packed = *entry;

        if (packed.raw != -1) {
            if (Save_ReadEntryData(entry, &records[packed.id])) {
                records[entry->id].active = 0;
            }
        }
    }
    Save_EndRead();
    s32 slot;

    for (slot = 0; slot < SAVE_RECORD3_COUNT; slot++) {
        if (records[slot].active && records[slot].generation > sSaveGeneration) {
            sSaveGeneration = records[slot].generation;
        }
    }
    return gSaveIoError == 0;
}

// Mode 1 only removes inactive slots. Otherwise rebuild the list in id order.
BOOL Save_WriteRecords3(SaveRecord3 *records) {
    s32 i;
    SaveEntry *entry;

    if (gSaveMode == 1) {
        for (i = 0; i < SAVE_RECORD3_COUNT; i++) {
            if (!records[i].active) {
                entry = Save_FindEntry(SAVE_ENTRIES, SAVE_KIND_3, i, TRUE);
                if (entry != NULL) {
                    s32 pos = Save_FindListPosition(SAVE_KIND_3, Save_GetEntryIndex(entry));

                    if (pos != -1) {
                        Save_RemoveListEntry(SAVE_KIND_3, pos);
                    }
                    Save_FreeEntry(entry);
                }
            }
        }
        return FALSE;
    }
    Save_BeginWrite();
    memset(sSaveLists[SAVE_KIND_3].list, 0, 4);
    entry = SAVE_ENTRIES;
    while (entry != NULL) {
        entry = Save_FindEntry(entry, SAVE_KIND_3, 0, FALSE);
        if (entry != NULL) {
            Save_FreeEntry(entry);
            entry++;
        }
    }

    s32 slot;
    s32 count = 0;

    for (slot = 0; slot < SAVE_RECORD3_COUNT; slot++) {
        if (records[slot].active) {
            if (Save_WriteFile(&records[slot], SAVE_KIND_3, slot, sizeof(SaveRecord3), TRUE, FALSE)) {
                break;
            }
            if (gSaveLastEntry != NULL) {
                sSaveLists[SAVE_KIND_3].list[count + 1] =
                    ((u32)gSaveLastEntry - (u32)SAVE_ENTRIES) / sizeof(SaveEntry);
                count++;
            }
        }
    }
    sSaveLists[SAVE_KIND_3].list[0] = count;
    *sSaveLists[SAVE_KIND_3].count = count;

    BOOL success = TRUE;
    BOOL failed = FALSE;

    Save_WriteFile(sSaveLists[SAVE_KIND_3].list, SAVE_LIST_KIND(SAVE_KIND_3), 0,
                  sSaveLists[SAVE_KIND_3].size, TRUE, FALSE);
    Save_EndWrite();
    if (gSaveIoError) {
        success = failed;
    }
    return success;
}

// The caller reads by slot. Replacement searches again by download code or identity.
BOOL Save_StoreDownload(s32 unused, void *record, s32 unused2, u32 mode) {
    return Save_WriteDownload(record, 0, mode, FALSE);
}

// Position among readable records, counting from one. Hidden entries are optional.
u16 Save_GetDownloadPosition(s32 id, BOOL includeHidden) {
    SaveRecord2 record;
    s32 found;
    s32 position = 0;
    s32 i;
    s32 result = -1;
    s32 count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);

    if (count <= 0) {
        return 0xFFFF;
    }
    Save_BeginRead();
    found = 0;
    for (i = 0; i < SAVE_ID_COUNT && found < count; i++) {
        SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, i, TRUE);

        memset(&record, 0, sizeof(record));
        if (entry != NULL) {
            found++;
            if (Save_ReadEntryData(entry, &record)) {
                memset(&record, 0, sizeof(record));
            } else if (includeHidden || !(((SaveRecord2 *)(u32)&record)->data.duelist.appearance & SAVE_DOWNLOAD_HIDDEN)) {
                position++;
                if (i == id) {
                    result = position;
                    break;
                }
            }
        }
    }
    Save_EndRead();
    return result;
}

extern char sHistoryTag[]; // "HIST"

// Two redundant payloads, each followed by an 8-byte trailer.
#define SAVE_RECORD_A_SIZE 0x3E8
#define SAVE_RECORD_B_SIZE 0x190

BOOL Save_ReadHistoryA(u8 *data) {
    u32 header[2];
    BOOL valid = FALSE;
    u32 offset;
    s32 i;

    Save_BeginRead();
    i = 0;
    offset = (u32)(data + SAVE_RECORD_A_SIZE) - (u32)data;
    for (; i < 2; i++) {
        if (!Save_ReadSection(sSaveCopies[gSaveRecordACopy].recordA, data,
                           SAVE_RECORD_A_SIZE + sizeof(header), offset, header)
            && !Save_CheckSection(data, *(u32 *)sHistoryTag, header, offset, TRUE)) {
            valid = TRUE;
            break;
        }
        gSaveRecordACopy ^= 1;
    }
    Save_EndRead();
    return valid;
}

BOOL Save_WriteHistoryA(u8 *data) {
    u32 header[2];
    BOOL written = FALSE;
    u32 tag;
    s32 copy;

    Save_BeginWrite();
    tag = *(u32 *)sHistoryTag;
    gSaveRecordACopy ^= 1;
    copy = gSaveRecordACopy;
    SAVE_HEADER->recordA = copy;
    if (!Save_WriteSection(data, sSaveCopies[copy].recordA,
                       SAVE_RECORD_A_SIZE + sizeof(header), tag, header,
                       (u32)(data + SAVE_RECORD_A_SIZE) - (u32)data, TRUE)) {
        written = TRUE;
    }
    Save_EndWrite();
    return written;
}

BOOL Save_ReadHistoryB(u8 *data) {
    u32 header[2];
    BOOL valid = FALSE;
    u32 offset;
    s32 i;

    Save_BeginRead();
    i = 0;
    offset = (u32)(data + SAVE_RECORD_B_SIZE) - (u32)data;
    for (; i < 2; i++) {
        if (!Save_ReadSection(sSaveCopies[gSaveRecordBCopy].recordB, data,
                           SAVE_RECORD_B_SIZE + sizeof(header), offset, header)
            && !Save_CheckSection(data, *(u32 *)sHistoryTag, header, offset, TRUE)) {
            valid = TRUE;
            break;
        }
        gSaveRecordBCopy ^= 1;
    }
    Save_EndRead();
    return valid;
}

BOOL Save_WriteHistoryB(u8 *data) {
    u32 header[2];
    BOOL written = FALSE;
    u32 tag;
    s32 copy;

    Save_BeginWrite();
    tag = *(u32 *)sHistoryTag;
    gSaveRecordBCopy ^= 1;
    copy = gSaveRecordBCopy;
    SAVE_HEADER->recordB = copy;
    if (!Save_WriteSection(data, sSaveCopies[copy].recordB,
                       SAVE_RECORD_B_SIZE + sizeof(header), tag, header,
                       (u32)(data + SAVE_RECORD_B_SIZE) - (u32)data, TRUE)) {
        written = TRUE;
    }
    Save_EndWrite();
    return written;
}

// List kinds 4 and 5 both carry a tag byte beside each indexed record.
BOOL Save_ReadList4(s32 index, void *buffer, u8 *tag) {
    if (Save_CountEntries(SAVE_KIND_4, NULL, NULL) == 0 || index >= Save_CountEntries(SAVE_KIND_4, NULL, NULL)) {
        return FALSE;
    }
    *tag = SAVE_TAGS(SAVE_KIND_4)[index];
    Save_ReadEntry(&SAVE_ENTRIES[sSaveLists[SAVE_KIND_4].list[index + 1]], buffer, TRUE);
    if (gSaveReadError || gSaveChecksumError) {
        return FALSE;
    }
    return TRUE;
}

BOOL Save_WriteList4(s32 index, const void *buffer, s32 size, s32 tag) {
    s32 id = 0;
    s32 count = Save_CountEntries(SAVE_KIND_4, NULL, NULL);

    if (index < count) {
        SAVE_TAGS(SAVE_KIND_4)[index] = tag;
        if (!Save_ReplaceListEntry(SAVE_KIND_4, index, buffer, size, TRUE)) {
            return TRUE;
        }
    } else {
        for (; id < SAVE_ID_COUNT; id++) {
            if (Save_FindEntry(SAVE_ENTRIES, SAVE_KIND_4, id, TRUE) == NULL) {
                break;
            }
        }
        SAVE_TAGS(SAVE_KIND_4)[count] = tag;
        if (!Save_AppendListEntry(SAVE_KIND_4, id, buffer, size, TRUE)) {
            return TRUE;
        }
    }
    return FALSE;
}

BOOL Save_DeleteList4(s32 index) {
    s32 count = Save_CountEntries(SAVE_KIND_4, NULL, NULL);
    s32 i;

    for (i = index; i < count - 1; i++) {
        sSaveLists[SAVE_KIND_4].list[i + SAVE_TAG_START] = sSaveLists[SAVE_KIND_4].list[i + SAVE_TAG_START + 1];
    }
    if (Save_DeleteListEntry(SAVE_KIND_4, index + 1) == 0) {
        return TRUE;
    }
    return FALSE;
}

s32 Save_GetList4EntrySize(s32 index) {
    s32 result;

    if (index < Save_CountEntries(SAVE_KIND_4, NULL, NULL)) {
        result = Save_GetListEntrySize(SAVE_KIND_4, index);
    } else {
        result = 0;
    }
    return result;
}

u8 Save_GetList4Count(void) {
    return Save_CountEntries(SAVE_KIND_4, NULL, NULL);
}

BOOL Save_ReadList5(s32 index, void *buffer, u8 *tag) {
    if (Save_CountEntries(SAVE_KIND_5, NULL, NULL) == 0 || index >= Save_CountEntries(SAVE_KIND_5, NULL, NULL)) {
        return FALSE;
    }
    *tag = SAVE_TAGS(SAVE_KIND_5)[index];
    Save_ReadEntry(&SAVE_ENTRIES[sSaveLists[SAVE_KIND_5].list[index + 1]], buffer, TRUE);
    if (gSaveReadError || gSaveChecksumError) {
        return FALSE;
    }
    return TRUE;
}

BOOL Save_WriteList5(s32 index, const void *buffer, s32 size, s32 tag) {
    s32 id = 0;
    s32 count = Save_CountEntries(SAVE_KIND_5, NULL, NULL);

    if (index < count) {
        SAVE_TAGS(SAVE_KIND_5)[index] = tag;
        if (!Save_ReplaceListEntry(SAVE_KIND_5, index, buffer, size, TRUE)) {
            return TRUE;
        }
    } else {
        for (; id < SAVE_ID_COUNT; id++) {
            if (Save_FindEntry(SAVE_ENTRIES, SAVE_KIND_5, id, TRUE) == NULL) {
                break;
            }
        }
        SAVE_TAGS(SAVE_KIND_5)[count] = tag;
        if (!Save_AppendListEntry(SAVE_KIND_5, id, buffer, size, TRUE)) {
            return TRUE;
        }
    }
    return FALSE;
}

BOOL Save_DeleteList5(s32 index) {
    s32 count = Save_CountEntries(SAVE_KIND_5, NULL, NULL);
    s32 i;

    for (i = index; i < count - 1; i++) {
        sSaveLists[SAVE_KIND_5].list[i + SAVE_TAG_START] = sSaveLists[SAVE_KIND_5].list[i + SAVE_TAG_START + 1];
    }
    if (Save_DeleteListEntry(SAVE_KIND_5, index + 1) == 0) {
        return TRUE;
    }
    return FALSE;
}

s32 Save_GetList5EntrySize(s32 index) {
    s32 list = SAVE_KIND_5;

    if (index >= Save_CountEntries(SAVE_KIND_5, NULL, NULL)) {
        return 0;
    }
    return Save_GetListEntrySize(list, index);
}

// Deck_ApplyLimits calls this stub and ignores the result.
s32 func_0202f6a4(void) {
    return 0;
}

// Player counters and two mode-dependent decks of the save profile.

#define PROFILE_TABLE_BYTES 28
#define PROFILE_COUNTERS 0x2526
#define STAT_LOW(id) (*(u16 *)(gSaveProfile + ((id) - FIRST_STORED_COUNTER) * 2 + PROFILE_COUNTERS))
#define PROFILE_MODE_0 0xEC
#define PROFILE_MODE_1 0x1C8
#define PROFILE_TABLE_OFFSET 0x5C
#define PROFILE_MODE_FLAG 0x80000000

typedef struct {
    /* 0x00 */ u8 unk_00[0x18];
    /* 0x18 */ s8 value; // signed here, copied to unsigned bytes in the table
} ProfileDefault;

typedef struct {
    /* 0x00 */ u16 successes6;
    /* 0x02 */ u8 unk_02[4];
    /* 0x06 */ u16 total13;
    /* 0x08 */ u16 successes13;
    /* 0x0A */ u8 unk_0A[4];
    /* 0x0E */ u16 total15;
    /* 0x10 */ u16 successes15;
} ProfileRates;

typedef struct {
    /* 0x00 */ u8 unk_00[0x14];
    /* 0x14 */ u16 high46;
    /* 0x16 */ u16 high48;
    /* 0x18 */ u16 high49;
} ProfileHighWords;

#define PROFILE_DEFAULT_BYTES ((u8 *)(gSaveProfile + 0x5C))
#define PROFILE_DEFAULT ((ProfileDefault *)(gSaveProfile + 0x60))
#define PROFILE_RATES ((ProfileRates *)(gSaveProfile + 0x2C0))
#define PROFILE_HIGH_WORDS ((ProfileHighWords *)(gSaveProfile + 0x2700))

void Save_SetProfileByte(s32 index, u8 value) {
    PROFILE_DEFAULT_BYTES[index] = value;
}

u8 Save_GetProfileByte(s32 index) {
    return PROFILE_DEFAULT_BYTES[index];
}

void Save_InitProfileBytes(s32 mode) {
    s32 value = 0x44;
    s32 i;

    if (mode != 1) {
        value = 6;
    }
    PROFILE_DEFAULT->value = value;
    for (i = 0; i < PROFILE_TABLE_BYTES; i++) {
        (gSaveProfile + i)[PROFILE_TABLE_OFFSET] = value;
    }
}

// Rates are rounded to the nearest thousandth. A rate with no samples is -1.
#define PROFILE_RATE(n, total) ((total) ? (((total) / 2 + (n) * 1000) / (total)) : -1)

s32 Save_GetStat(s32 index) {
    s32 value;

    switch (index) {
    case STAT_PLAY_SECONDS:
        return ((u32 *)gSaveProfile)[1] / 60; // play time in frames
    case STAT_REMAINDER:
        return PROFILE_RESULTS->total - PROFILE_RESULTS->result2 - PROFILE_RESULTS->result4 - PROFILE_RESULTS->result3;
    case STAT_RESULT_2:
        return PROFILE_RESULTS->result2;
    case STAT_RESULT_3:
        return PROFILE_RESULTS->result3;
    case STAT_RESULT_4:
        return PROFILE_RESULTS->result4;
    case STAT_RESULT_8:
        return PROFILE_RESULTS->result8;
    case STAT_RESULT_9:
        return PROFILE_RESULTS->result9;
    case STAT_RESULT_10:
        return PROFILE_RESULTS->result10;
    case STAT_RESULT_11:
        return PROFILE_RESULTS->result11;
    case STAT_RESULT_7:
        return PROFILE_RESULTS->result7;
    case STAT_MAX_OF_TWO:
        return PROFILE_VALUES->value2 > PROFILE_VALUES->value1 ? PROFILE_VALUES->value2 : PROFILE_VALUES->value1;
    case STAT_TOTAL_13:
        return PROFILE_RATES->total13;
    case STAT_TOTAL_15:
        return PROFILE_RATES->total15;
    case STAT_RATE_5:
        return PROFILE_RATE(PROFILE_RESULTS->successes, PROFILE_RESULTS->total);
    case STAT_RATE_6:
        return PROFILE_RATE(PROFILE_RATES->successes6, PROFILE_RESULTS->total6);
    case STAT_RATE_13:
        return PROFILE_RATE(PROFILE_RATES->successes13, PROFILE_RATES->total13);
    case STAT_RATE_15:
        return PROFILE_RATE(PROFILE_RATES->successes15, PROFILE_RATES->total15);
    case STAT_BEST_46:
        value = STAT_LOW(index);
        value |= PROFILE_HIGH_WORDS->high46 << 16;
        return value;
    case STAT_BEST_48:
        value = STAT_LOW(index);
        value |= PROFILE_HIGH_WORDS->high48 << 16;
        return value;
    case STAT_BEST_49:
        value = STAT_LOW(index);
        value |= PROFILE_HIGH_WORDS->high49 << 16;
        return value;
    }
    if (index < FIRST_STORED_COUNTER) {
        return 0;
    }
    return STAT_LOW(index);
}

// The three wide counters store their high half separately. The common path still clamps
// the low half to 0xFFFF after writing both halves.
void Save_SetStat(s32 index, s32 value) {
    switch (index) {
    case STAT_BEST_46:
        STAT_LOW(index) = value;
        PROFILE_HIGH_WORDS->high46 = (u32)value >> 16;
        break;
    case STAT_BEST_48:
        STAT_LOW(index) = value;
        PROFILE_HIGH_WORDS->high48 = (u32)value >> 16;
        break;
    case STAT_BEST_49:
        STAT_LOW(index) = value;
        PROFILE_HIGH_WORDS->high49 = (u32)value >> 16;
        break;
    }
    if (index >= FIRST_STORED_COUNTER) {
        if (value >= 0xFFFF) {
            value = 0xFFFF;
        }
        STAT_LOW(index) = value;
    }
}

void Save_AddStat(s32 index, s32 offset) {
    s32 base = Save_GetStat(index);

    Save_SetStat(index, offset + base);
}

// Updating a personal best records the corresponding event.
void Save_SetBestStat(s32 index, s32 value) {
    if (Save_GetStat(index) < value) {
        Save_SetStat(index, value);
        switch (index) {
        case STAT_BEST_47:
            SaveEvent_Update(EVENT_BEST_47);
            break;
        case STAT_BEST_46:
            SaveEvent_Update(EVENT_BEST_46);
            break;
        case STAT_BEST_48:
            SaveEvent_Update(EVENT_BEST_48);
            break;
        case STAT_BEST_49:
            SaveEvent_Update(EVENT_BEST_49);
            break;
        case STAT_BEST_50:
            SaveEvent_Update(EVENT_BEST_50);
            break;
        }
    }
}

void Save_MarkStat(s32 index) {
    STAT_LOW(index) = 1;
}

void Save_SetProfileMode(u32 value) {
    gSaveProfileMode = value;
}

u32 Save_GetProfileMode(void) {
    return gSaveProfileMode & ~PROFILE_MODE_FLAG;
}

// The original adds the offset at run time, so do the addition as an integer.
NamedDeck *Save_GetModeDeck(void) {
    u32 mode = gSaveProfileMode & ~PROFILE_MODE_FLAG;

    if (mode == 0) {
        return (NamedDeck *)((u32)gSaveProfile + PROFILE_MODE_0);
    }
    if (mode == 1) {
        return (NamedDeck *)((u32)gSaveProfile + PROFILE_MODE_1);
    }
    return (NamedDeck *)((u32)gSaveProfile + PROFILE_MODE_0);
}

NamedDeck *Save_GetMode0Deck(void) {
    u32 address = (u32)gSaveProfile;
    return (NamedDeck *)(address + PROFILE_MODE_0);
}

NamedDeck *Save_GetMode1Deck(void) {
    u32 address = (u32)gSaveProfile;
    return (NamedDeck *)(address + PROFILE_MODE_1);
}

BOOL Save_HasModeFlag(void) {
    if (gSaveProfileMode & PROFILE_MODE_FLAG) {
        return TRUE;
    }
    return FALSE;
}

// The profile keeps a 14-bit date and a 10-bit sequence number per event.

#define EVENT_DAY_MASK 0x3FFF

#define EVENT_RESULTS_A (*(u32 *)((u32)gSaveProfile + 0x29C8))
#define EVENT_RESULTS_B (*(u32 *)((u32)gSaveProfile + 0x29E0))
#define EVENT_STAMP(index) (SAVE_PROFILE->stamps[index])
#define EVENT_YEAR_LIMIT 44

typedef struct {
    /* 0x00 */ u8 unk_00[0x2C];
    /* 0x2C */ u16 position;
    /* 0x2E */ u8 unk_2E[0x54 - 0x2E];
    /* 0x54 */ u32 flags;
} EventPosition;

typedef struct {
    /* 0x00 */ u32 value[8];
} PositionTable;

static const PositionTable sPositionGroups = { { 11, 12, 17, 18, 19, 33, 40, 41 } };
static const PositionTable sPositionCounts = { { 26, 16, 20, 47, 16, 18, 10, 50 } };

// Convert the position within one group to a running total.
s32 Save_GetGroupPosition(void) {
    s32 base = 0;
    PositionTable groups = sPositionGroups;
    PositionTable sizes = sPositionCounts;
    EventPosition *state = (EventPosition *)gSaveProfile;
    u32 group;
    s32 total;
    s32 i;

    if (state->position == 0) {
        return 0;
    }
    group = (state->flags & 0x7E00000) >> 21;
    for (i = 0; i < 8; i++) {
        if (group == groups.value[i]) {
            break;
        }
        base += sizes.value[i];
    }

    total = 0;

    if (i != 8) {
        total = base + state->position;
    }
    return total;
}

// The final second of 2099 is the special "no expiry" value.
BOOL Save_IsMaxTimestamp(SaveTimestamp *stamp) {
    if (stamp->year == 99 && stamp->month == 12 && stamp->day == 31 && stamp->hour == 23
        && stamp->minute == 59 && stamp->second == 59) {
        return TRUE;
    }
    return FALSE;
}

EventStamp SaveEvent_Today(u32 order) {
    RTCDate date;
    EventStamp stamp;
    u32 packed;
    u32 rank = (order & EVENT_UNSET) << 14;

    RTC_GetDate(&date);
    if (date.year >= EVENT_YEAR_LIMIT) {
        date.year = 0;
    }
    packed = rank | (RTC_ConvertDateToDay(&date) & EVENT_DAY_MASK);
    stamp.low = packed;
    stamp.middle = (packed & 0xFF00) >> 8;
    stamp.high = (packed & 0xFF0000) >> 16;
    return stamp;
}

EventStamp SaveEvent_AtPlayHour(u32 order, u32 hours) {
    RTCDate date;
    EventStamp stamp;
    u32 packed;
    u32 rank = (order & EVENT_UNSET) << 14;

    RTCTime time;
    s64 seconds;
    u32 played;
    s64 elapsed;

    RTC_GetDateTime(&date, &time);
    seconds = RTC_ConvertDateTimeToSecond(&date, &time);
    played = ((u32 *)gSaveProfile)[1] / 60;
    if (played >= hours * 3600) {
        elapsed = played - hours * 3600;
    } else {
        elapsed = 0;
    }
    RTC_ConvertSecondToDateTime(&date, &time, seconds - elapsed);
    if (date.year >= EVENT_YEAR_LIMIT) {
        date.year = 0;
    }
    packed = rank | (RTC_ConvertDateToDay(&date) & EVENT_DAY_MASK);
    stamp.low = packed;
    stamp.middle = (packed & 0xFF00) >> 8;
    stamp.high = (packed & 0xFF0000) >> 16;
    return stamp;
}

EventStamp SaveEvent_OnDay(u32 order, s32 day) {
    RTCDate date;
    EventStamp stamp;
    u32 packed;

    RTC_ConvertDayToDate(&date, day);
    if (date.year >= EVENT_YEAR_LIMIT) {
        date.year = 0;
    }
    packed = ((order & EVENT_UNSET) << 14) | (RTC_ConvertDateToDay(&date) & EVENT_DAY_MASK);
    stamp.low = packed;
    stamp.middle = (packed & 0xFF00) >> 8;
    stamp.high = (packed & 0xFF0000) >> 16;
    return stamp;
}

s32 SaveEvent_GetOrder(EventStamp stamp) {
    u32 value = stamp.high;

    value = (value << 8) | stamp.middle;
    value = (value << 8) | stamp.low;
    return (value & 0xFFC000) >> 14;
}

s32 SaveEvent_GetDay(EventStamp stamp) {
    u32 value = stamp.high;

    value = (value << 8) | stamp.middle;
    value = (value << 8) | stamp.low;
    return value & EVENT_DAY_MASK;
}

// Categories are numbered from one, in order of their first event.
s32 SaveEvent_GetCategory(s32 index) {
    if (index < 0) {
        return -1;
    }
    if (index < 10) {
        return 1;
    }
    if (index < 30) {
        return 2;
    }
    if (index < 110) {
        return 3;
    }
    if (index < 116) {
        return 4;
    }
    if (index < 127) {
        return 5;
    }
    if (index < 186) {
        return 6;
    }
    if (index < 207) {
        return 7;
    }
    if (index < 266) {
        return 8;
    }
    if (index < 298) {
        return 9;
    }
    if (index < 318) {
        return 10;
    }
    if (index < 350) {
        return 11;
    }
    if (index < 550) {
        return 12;
    }
    if (index < 557) {
        return 13;
    }
    if (index < 581) {
        return 14;
    }
    if (index < 591) {
        return 15;
    }
    if (index < 611) {
        return 16;
    }
    if (index < 641) {
        return 17;
    }
    if (index < 646) {
        return 18;
    }
    if (index < 652) {
        return 19;
    }
    if (index < 653) {
        return 20;
    }
    if (index < 663) {
        return 21;
    }
    if (index < 664) {
        return 22;
    }
    if (index < 665) {
        return 23;
    }
    return 24;
}

// Find the next sequence number. Play-time milestones are backdated in 50-hour steps.
void SaveEvent_Append(s32 index) {
    s32 last = -1;
    s32 i;

    if (index >= EVENT_COUNT) {
        return;
    }
    for (i = 0; i < EVENT_COUNT; i++) {
        if (SaveEvent_GetOrder(EVENT_STAMP(i)) != EVENT_UNSET && SaveEvent_GetOrder(EVENT_STAMP(i)) > last) {
            last = SaveEvent_GetOrder(EVENT_STAMP(i));
        }
    }
    if (SaveEvent_GetCategory(index) != 4) {
        EVENT_STAMP(index) = SaveEvent_Today(last + 1);
    } else {
        EVENT_STAMP(index) = SaveEvent_AtPlayHour(last + 1, (index - 109) * 50);
    }
}

void SaveEvent_AppendOnce(s32 index) {
    EventStamp stamp = EVENT_STAMP(index);

    if (SaveEvent_GetOrder(stamp) == EVENT_UNSET) {
        SaveEvent_Append(index);
    }
}

void SaveEvent_TryAppend(s32 index) {
    if (SaveEvent_GetCategory(index) != 1 && SaveEvent_GetCategory(index) != 2 && SaveEvent_GetCategory(index) != 0x10 &&
        SaveEvent_GetCategory(index) != 9 && SaveEvent_GetCategory(index) != 0xF && SaveEvent_GetCategory(index) != 0xD &&
        SaveEvent_GetCategory(index) != 0xE && SaveEvent_GetCategory(index) != 0x14 && SaveEvent_GetCategory(index) != 0x16) {
        SaveEvent_AppendOnce(index);
    }
}

// When one of the repeatable events recurs, close the gap in the sequence before
// stamping it at the end again.
void SaveEvent_Update(s32 index) {
    s32 i;

    if (SaveEvent_GetCategory(index) == 13 || SaveEvent_GetCategory(index) == 14 || SaveEvent_GetCategory(index) == 9) {
        if (SaveEvent_GetOrder(EVENT_STAMP(index)) != EVENT_UNSET) {
            s32 order = SaveEvent_GetOrder(EVENT_STAMP(index));

            EVENT_STAMP(index) = SaveEvent_OnDay(EVENT_UNSET, -1);
            for (i = 0; i < EVENT_COUNT; i++) {
                if (SaveEvent_GetOrder(EVENT_STAMP(i)) != EVENT_UNSET && SaveEvent_GetOrder(EVENT_STAMP(i)) > order) {
                    EVENT_STAMP(i) = SaveEvent_OnDay(SaveEvent_GetOrder(EVENT_STAMP(i)) - 1, SaveEvent_GetDay(EVENT_STAMP(i)));
                }
            }
        }
        SaveEvent_Append(index);
    }
}

// When a history drops its last entry, later events keep their relative order.
// Histories A and B store one base-three result per entry, newest digit first.
void SaveEvent_PushHistoryA(u8 id, u32 result) {
    s32 i;
    s32 order;
    u32 place;
    u32 oldest;

    // The upper and lower bounds coincide in this build.
    if (id > 252 || id < 252) {
        return;
    }

    place = 1;
    for (i = 0; i < 19; i++) {
        place *= 3;
    }
    oldest = EVENT_RESULTS_A % (place * 3) / place;
    EVENT_RESULTS_A -= oldest * place;
    EVENT_RESULTS_A *= 3;
    EVENT_RESULTS_A %= place;

    for (i = 18; i >= 0; i--) {
        SAVE_PROFILE->recentA[i + 1] = SAVE_PROFILE->recentA[i];
    }
    order = SaveEvent_GetOrder(EVENT_STAMP(29));
    for (i = 18; i >= 0; i--) {
        if (SaveEvent_GetOrder(EVENT_STAMP(10 + i)) != EVENT_UNSET) {
            EVENT_STAMP(11 + i) = EVENT_STAMP(10 + i);
        }
    }
    EVENT_STAMP(10) = SaveEvent_OnDay(EVENT_UNSET, -1);
    for (i = 0; i < EVENT_COUNT; i++) {
        if (SaveEvent_GetOrder(EVENT_STAMP(i)) != EVENT_UNSET && SaveEvent_GetOrder(EVENT_STAMP(i)) > order) {
            EVENT_STAMP(i) = SaveEvent_OnDay(SaveEvent_GetOrder(EVENT_STAMP(i)) - 1, SaveEvent_GetDay(EVENT_STAMP(i)));
        }
    }
    EVENT_RESULTS_A += result;
    SAVE_PROFILE->recentA[0] = id;
    SaveEvent_Append(10);
}

void SaveEvent_PushHistoryB(u8 id, u32 result) {
    s32 i;
    s32 order;
    u32 place;
    u32 oldest;

    place = 1;
    for (i = 0; i < 19; i++) {
        place *= 3;
    }
    oldest = EVENT_RESULTS_B % (place * 3) / place;
    EVENT_RESULTS_B -= oldest * place;
    EVENT_RESULTS_B *= 3;
    EVENT_RESULTS_B %= place;

    for (i = 18; i >= 0; i--) {
        SAVE_PROFILE->recentB[i + 1] = SAVE_PROFILE->recentB[i];
    }
    order = SaveEvent_GetOrder(EVENT_STAMP(610));
    for (i = 18; i >= 0; i--) {
        if (SaveEvent_GetOrder(EVENT_STAMP(591 + i)) != EVENT_UNSET) {
            EVENT_STAMP(592 + i) = EVENT_STAMP(591 + i);
        }
    }
    EVENT_STAMP(591) = SaveEvent_OnDay(EVENT_UNSET, -1);
    for (i = 0; i < EVENT_COUNT; i++) {
        if (SaveEvent_GetOrder(EVENT_STAMP(i)) != EVENT_UNSET && SaveEvent_GetOrder(EVENT_STAMP(i)) > order) {
            EVENT_STAMP(i) = SaveEvent_OnDay(SaveEvent_GetOrder(EVENT_STAMP(i)) - 1, SaveEvent_GetDay(EVENT_STAMP(i)));
        }
    }
    EVENT_RESULTS_B += result;
    SAVE_PROFILE->recentB[0] = id;
    SaveEvent_Append(591);
}

void SaveEvent_PushHistoryC(u8 id) {
    s32 i;
    s32 order;

    for (i = 8; i >= 0; i--) {
        SAVE_PROFILE->recentC[i + 1] = SAVE_PROFILE->recentC[i];
    }
    order = SaveEvent_GetOrder(EVENT_STAMP(590));
    for (i = 8; i >= 0; i--) {
        if (SaveEvent_GetOrder(EVENT_STAMP(581 + i)) != EVENT_UNSET) {
            EVENT_STAMP(582 + i) = EVENT_STAMP(581 + i);
        }
    }
    EVENT_STAMP(581) = SaveEvent_OnDay(EVENT_UNSET, -1);
    for (i = 0; i < EVENT_COUNT; i++) {
        if (SaveEvent_GetOrder(EVENT_STAMP(i)) != EVENT_UNSET && SaveEvent_GetOrder(EVENT_STAMP(i)) > order) {
            EVENT_STAMP(i) = SaveEvent_OnDay(SaveEvent_GetOrder(EVENT_STAMP(i)) - 1, SaveEvent_GetDay(EVENT_STAMP(i)));
        }
    }
    SAVE_PROFILE->recentC[0] = id;
    SaveEvent_Append(581);
}

void SaveEvent_SetFlagA(s32 id) {
    u8 *word = gSaveProfile + (id / 32) * 4;

    *(u32 *)(word + 0x2818) |= 1u << (id % 32);
    if (id < 0xD5) {
        SaveEvent_TryAppend(id - 0x53);
        return;
    }
    SaveEvent_TryAppend(id - 0x7B);
}

void SaveEvent_SetFlagB(s32 id) {
    u8 *word = gSaveProfile + (id / 32) * 4;

    *(u32 *)(word + 0x2848) |= 1u << (id % 32);
    SaveEvent_TryAppend(id + 0x263);
}

// A nonzero incoming code selects by code. Otherwise the first matching identity
// wins, even if it belongs to a coded download. Set to 1 to keep those records
// separate when the result dialogs write back in mode 2.
#define SAVE_SEPARATE_CODED_RESULTS 0

// Set to a code from 1 to 255 to clear its counters on a mode 3 refresh.
#define SAVE_RESET_DOWNLOAD_CODE 0

#define RECORD(buf) ((SaveRecord2 *)(u32)&(buf))

BOOL Save_WriteDownload(DuelistWithDeck *data, u8 tag, u32 mode, BOOL preserve) {
    SaveRecord2 record;
    SaveRecord2 *saved = &record;
    s32 found;
    BOOL replace;
    s32 count;
    s32 i;
    s32 slot = 0;
    BOOL error;

    memset(&record, 0, sizeof(record));
    count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);
    if (count == 0) {
        memset(&record, 0, sizeof(record));
    } else {
        slot = -1;
    }
    Save_BeginRead();
    gSaveWriting = TRUE;
    found = 0;
    replace = FALSE;
    for (i = 0; i < SAVE_DOWNLOAD_LIMIT && found < count; i++) {
        SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, i, TRUE);

        memset(&record, 0, sizeof(record));
        if (entry != NULL) {
            found++;
            if (Save_ReadEntryData(entry, &record)) {
                memset(&record, 0, sizeof(record));
                if (slot < 0) {
                    slot = i;
                }
            } else if (data->duelist.downloadCode != 0) {
                if (saved->data.duelist.downloadCode == data->duelist.downloadCode) {
                    replace = TRUE;
                    slot = i;
                    break;
                }
            } else if ((!SAVE_SEPARATE_CODED_RESULTS || mode != 2 || saved->data.duelist.downloadCode == 0) &&
                       func_0205adb0(saved->data.duelist.identity, data->duelist.identity)) {
                replace = TRUE;
                slot = i;
                break;
            }
        } else if (slot < 0) {
            slot = i;
        }
    }
    if (slot < 0) {
        slot = i;
    }
    Save_EndRead();
    gSaveWriting = FALSE;
    if (slot >= SAVE_DOWNLOAD_LIMIT) {
        return FALSE;
    }

    if (replace) {
        if (SAVE_RESET_DOWNLOAD_CODE && preserve && mode == 3 && data->duelist.downloadCode == SAVE_RESET_DOWNLOAD_CODE) {
            data->duelist.resultCounts[0] = 0;
            data->duelist.resultCounts[1] = 0;
            data->duelist.resultCounts[2] = 0;
        } else if (preserve) {
            data->duelist.resultCounts[0] = saved->data.duelist.resultCounts[0];
            data->duelist.resultCounts[1] = saved->data.duelist.resultCounts[1];
            data->duelist.resultCounts[2] = saved->data.duelist.resultCounts[2];
        }
        if (tag == 0) {
            tag = saved->tag;
        }
    }
    saved->id = slot;
    memcpy(&saved->data, data, sizeof(*data));
    saved->tag = tag;

    if (mode <= 1) {
        RTCTime time;
        RTCDate date;
        s64 now;

        RTC_GetDateTime(&date, &time);
        now = RTC_ConvertDateTimeToSecond(&date, &time);
        RTC_ConvertSecondToDateTime(&date, &time, now + 86400);
        saved->expiry.year = date.year;
        saved->expiry.month = date.month;
        saved->expiry.day = date.day;
        saved->expiry.hour = time.hour;
        saved->expiry.minute = time.minute;
        saved->expiry.second = time.second;
    } else if (mode == 2) {
        // Keep the previous expiry.
    } else if (mode == 3) {
        saved->expiry.year = 99;
        saved->expiry.month = 12;
        saved->expiry.day = 31;
        saved->expiry.hour = 23;
        saved->expiry.minute = 59;
        saved->expiry.second = 59;
    }

    if (replace) {
        Save_WriteFile(&record, SAVE_DOWNLOAD, slot, sizeof(record), TRUE, TRUE);
        error = gSaveIoError;
    } else if (Save_CountAvailableBlocks() < 3) {
        error = TRUE;
    } else {
        Save_WriteFile(&record, SAVE_DOWNLOAD, slot, sizeof(record), TRUE, TRUE);
        error = gSaveIoError;
    }
    return error == FALSE;
}

BOOL Save_FindDownloadByCode(DuelistWithDeck *dest, u8 *tag, u32 code) {
    SaveRecord2 record;
    BOOL success = FALSE;
    s32 found;
    s32 i;
    s32 count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);

    if (count <= 0) {
        return FALSE;
    }
    Save_BeginRead();
    found = 0;
    for (i = 0; i < SAVE_DOWNLOAD_LIMIT && found < count; i++) {
        SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, i, TRUE);

        memset(&record, 0, sizeof(record));
        if (entry != NULL) {
            found++;
            if (Save_ReadEntryData(entry, &record)) {
                memset(&record, 0, sizeof(record));
            } else if (RECORD(record)->data.duelist.downloadCode == code) {
                if (dest != NULL) {
                    memcpy(dest, &RECORD(record)->data, sizeof(*dest));
                }
                if (tag != NULL) {
                    *tag = RECORD(record)->tag;
                }
                success = TRUE;
                break;
            }
        }
    }
    Save_EndRead();
    return success;
}

BOOL Save_FindDownloadByIdentity(DuelistWithDeck *dest, u8 *tag, const void *identity) {
    SaveRecord2 record;
    BOOL success = FALSE;
    s32 found;
    s32 i;
    s32 count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);

    if (count <= 0) {
        return FALSE;
    }
    Save_BeginRead();
    found = 0;
    for (i = 0; i < SAVE_DOWNLOAD_LIMIT && found < count; i++) {
        SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, i, TRUE);

        memset(&record, 0, sizeof(record));
        if (entry != NULL) {
            found++;
            if (Save_ReadEntryData(entry, &record)) {
                memset(&record, 0, sizeof(record));
            } else if (func_0205adb0(RECORD(record)->data.duelist.identity, identity)) {
                if (dest != NULL) {
                    memcpy(dest, &RECORD(record)->data, sizeof(*dest));
                }
                if (tag != NULL) {
                    *tag = RECORD(record)->tag;
                }
                success = TRUE;
                break;
            }
        }
    }
    Save_EndRead();
    return success;
}

// Set to 1 to exclude marked opponents in the two single-duel lists.
// Listing, counting and resolving a one-based position must use the same order.
// The four-player partner list still needs access to a saved hidden partner.
#define SAVE_HIDE_MARKED_OPPONENTS 0

static inline BOOL Save_IncludeHiddenDownloads(BOOL includeHidden) {
    if (SAVE_HIDE_MARKED_OPPONENTS && (gDuelSetup.unk_7B0 == 0x2001 || gDuelSetup.unk_7B0 == 0x2002)) {
        return FALSE;
    }
    return includeHidden;
}

BOOL Save_ListDownloads(DuelistWithDeck *data, SaveTimestamp *expiry, u8 *ids, BOOL includeHidden) {
    SaveRecord2 record;
    s32 found;
    s32 copied = 0;
    s32 i;
    s32 count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);

    if (count <= 0) {
        return FALSE;
    }
    includeHidden = Save_IncludeHiddenDownloads(includeHidden);
    Save_BeginRead();
    found = 0;
    for (i = 0; i < SAVE_DOWNLOAD_LIMIT && found < count; i++) {
        SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, i, TRUE);

        memset(&record, 0, sizeof(record));
        if (entry != NULL) {
            found++;
            if (Save_ReadEntryData(entry, &record)) {
                memset(&record, 0, sizeof(record));
            } else if (includeHidden || !(RECORD(record)->data.duelist.appearance & SAVE_DOWNLOAD_HIDDEN)) {
                copied++;
                if (data != NULL) {
                    MI_CpuCopy8(&RECORD(record)->data, data, sizeof(*data));
                    data++;
                }
                if (expiry != NULL) {
                    MI_CpuCopy8(&RECORD(record)->expiry, expiry, sizeof(*expiry));
                    expiry++;
                }
                if (ids != NULL) {
                    *ids = i;
                    ids++;
                }
                if (found >= SAVE_DOWNLOAD_LIMIT) {
                    break;
                }
            }
        }
    }
    Save_EndRead();
    return copied != 0;
}

u16 Save_CountDownloads(BOOL includeHidden) {
    SaveRecord2 record;
    s32 matches = 0;
    s32 i;
    s32 found;
    s32 count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);

    if (count <= 0) {
        return FALSE;
    }
    includeHidden = Save_IncludeHiddenDownloads(includeHidden);
    Save_BeginRead();
    found = 0;
    for (i = 0; i < SAVE_DOWNLOAD_LIMIT && found < count; i++) {
        SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, i, TRUE);

        memset(&record, 0, sizeof(record));
        if (entry != NULL) {
            found++;
            if (Save_ReadEntryData(entry, &record)) {
                memset(&record, 0, sizeof(record));
            } else if (includeHidden || !(RECORD(record)->data.duelist.appearance & SAVE_DOWNLOAD_HIDDEN)) {
                matches++;
            }
        }
    }
    Save_EndRead();
    return matches;
}

u16 Save_GetDownloadId(s32 position, BOOL includeHidden) {
    SaveRecord2 record;
    s32 matches = 0;
    s32 id = -1;
    s32 found;
    s32 i;
    s32 count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);

    if (count <= 0) {
        return 0xFFFF;
    }
    includeHidden = Save_IncludeHiddenDownloads(includeHidden);
    Save_BeginRead();
    found = 0;
    for (i = 0; i < SAVE_DOWNLOAD_LIMIT && found < count; i++) {
        SaveEntry *entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, i, TRUE);

        memset(&record, 0, sizeof(record));
        if (entry != NULL) {
            found++;
            if (Save_ReadEntryData(entry, &record)) {
                memset(&record, 0, sizeof(record));
            } else if (includeHidden || !(RECORD(record)->data.duelist.appearance & SAVE_DOWNLOAD_HIDDEN)) {
                matches++;
                if (matches == position) {
                    id = i;
                    break;
                }
            }
        }
    }
    Save_EndRead();
    return id;
}

BOOL Save_ReadDownload(s32 id, DuelistWithDeck *dest, BOOL unused) {
    SaveRecord2 record;
    SaveRecord2 *saved = RECORD(record);
    SaveEntry *entry;
    BOOL success = FALSE;
    s32 count = Save_CountEntries(SAVE_DOWNLOAD, NULL, NULL);

    if (count <= 0) {
        return FALSE;
    }
    Save_BeginRead();
    entry = Save_FindEntry(SAVE_ENTRIES, SAVE_DOWNLOAD, id, TRUE);
    memset(&record, 0, sizeof(record));
    if (entry != NULL && !Save_ReadEntryData(entry, &record)) {
        memcpy(dest, &saved->data, sizeof(*dest));
        success = TRUE;
    }
    Save_EndRead();
    return success;
}

u32 Save_DeleteDownload(s32 id) {
    u32 result = Save_DeleteFile(SAVE_DOWNLOAD, id, TRUE);

    return result | gSaveReadError | gSaveChecksumError;
}
