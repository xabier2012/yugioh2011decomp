#ifndef SAVE_H
#define SAVE_H

#include "types.h"
#include "card.h"
#include "deck.h"
#include "fx.h"
#include "save_events.h"

// Cartridge backup data. The directory uses one entry per file and one link per block.

#define SAVE_BLOCK_SIZE 0x80
#define SAVE_BLOCK_COUNT 241
#define SAVE_DIR_SIZE 0x600
#define SAVE_DATA_START 0xC80
// Bit 15 marks the last payload block. A low index with this bit set points
// to one further block reserved for the checksum.
#define SAVE_LINK_LAST 0x8000
#define SAVE_LINK_MASK 0x7FFF
#define SAVE_LINK_END 0xFFFE
#define SAVE_LINK_FREE 0xFFFF
#define SAVE_MAX_BLOCKS 40
#define SAVE_PROFILE_SIZE 0x3338
#define SAVE_STORY_SIZE 0x4AC
#define SAVE_VARIABLE_COUNT 80
#define SAVE_STORY_ACTOR_COUNT 20
#define SAVE_STORY_FLAG_COUNT 1280
#define SAVE_PROFILE_FLAG_COUNT 250
#define PROFILE_WEIGHT_COUNT 5
#define PROFILE_SELECTOR_COUNT 28
#define PROFILE_WEIGHT_MIN 5
#define PROFILE_WEIGHT_MAX 40
#define SAVE_LIST_COUNT 6
#define SAVE_LIST_KIND(n) (0x20 | (6 + (n)))
#define SAVE_NO_LOCK (-3)
#define EVENT_COUNT 0x299

typedef struct {
    /* 0x0 */ u8 result;
    /* 0x1 */ u8 losses;
    /* 0x2 */ u8 draws;
    /* 0x3 */ u8 unk_3;
} DuelRecord;

// The original accesses the same profile through its byte address and through subregions.
typedef struct {
    /* 0x0000 */ u32 tag;
    /* 0x0004 */ u32 frames;
    /* 0x0008 */ u8 unk_08[4];
    /* 0x000C */ u8 textLanguage : 3;
    /* 0x000D */ char playerName[21];
    /* 0x0022 */ u8 evaluationWeights[PROFILE_WEIGHT_COUNT];
    /* 0x0027 */ u8 unk_27;
    /* 0x0028 */ u32 duelPoints;
    /* 0x002C */ u8 unk_2C[2];
    /* 0x002E */ u8 options[10];
    /* 0x0038 */ u32 scriptBits[7];
    /* 0x0054 */ u32 appearance;
    /* 0x0058 */ u16 facePartColor;
    /* 0x005A */ u16 thirdPartColor;
    /* 0x005C */ u8 selectors[PROFILE_SELECTOR_COUNT];
    /* 0x0078 */ u8 unk_78[4];
    /* 0x007C */ u32 partsC;
    /* 0x0080 */ u32 partsD;
    /* 0x0084 */ u8 identitySource[0xC4 - 0x84];
    /* 0x00C4 */ u8 unk_C4[0xDD - 0xC4];
    /* 0x00DD */ u8 rewards[2];
    /* 0x00DF */ u8 unk_DF;
    /* 0x00E0 */ u8 unk_E0;
    /* 0x00E1 */ u8 unk_E1[0xEC - 0xE1];
    /* 0x00EC */ NamedDeck decks[2];
    /* 0x02A4 */ u8 unk_02A4[0x2EC - 0x2A4];
    /* 0x02EC */ DuelRecord singleRecords[113];
    /* 0x04B0 */ u8 unk_04B0[0x75C - 0x4B0];
    /* 0x075C */ DuelRecord pairRecords[49];
    /* 0x0820 */ u8 unk_0820[CARD_COUNT_OFFSET - 0x820];
    /* 0x0906 */ u8 copies[CARD_RECORD_COUNT / 2];
    /* 0x116F */ u8 cardFlags[CARD_RECORD_COUNT];
    /* 0x2241 */ u8 unk_2241[0x23F4 - 0x2241];
    /* 0x23F4 */ u32 savedList : 1;
    /* 0x23F8 */ u8 unk_23F8[0x2438 - 0x23F8];
    /* 0x2438 */ u32 settings : 8;
    /* 0x2438 */ u32 language : 3;
    /* 0x2438 */ u32 unk_2438_11 : 3;
    /* 0x2438 */ u32 ruby : 1; // Japanese descriptions with furigana
    /* 0x243C */ u32 unk_243C;
    /* 0x2440 */ u32 selected : 16;
    /* 0x2444 */ u8 unk_2444[0x2824 - 0x2444];
    /* 0x2824 */ u32 flags[9];
    /* 0x2848 */ u32 pairFlags[5];
    /* 0x285C */ u32 selectionFlags[10];
    /* 0x2884 */ u8 unk_2884[8];
    /* 0x288C */ s8 variableFlags[(SAVE_PROFILE_FLAG_COUNT + 7) / 8];
    /* 0x28AC */ u8 unk_28AC[0x28B0 - 0x28AC];
    /* 0x28B0 */ u16 memoryClears; // Saturates at 9999.
    /* 0x28B2 */ u16 memoryBoard;
    /* 0x28B4 */ u16 memoryPrizes[3];
    /* 0x28BA */ u16 memoryKinds[9];
    /* 0x28CC */ u16 memoryStates[9]; // State in the low byte, pair mark in the high byte.
    /* 0x28DE */ u8 unk_28DE[0x29B0 - 0x28DE];
    /* 0x29B0 */ u8 flag0 : 1;
    /* 0x29B0 */ u8 flag1 : 1;
    /* 0x29B1 */ u8 unk_29B1[3];
    /* 0x29B4 */ u8 recentA[20];
    /* 0x29C8 */ u32 resultsA;
    /* 0x29CC */ u8 recentB[20];
    /* 0x29E0 */ u32 resultsB;
    /* 0x29E4 */ u8 unk_29E4[0x2AC2 - 0x29E4];
    /* 0x2AC2 */ u8 recentC[10];

    /* 0x2ACC */ EventStamp stamps[EVENT_COUNT];
    /* 0x3297 */ u8 unk_3297[2];
    /* 0x3299 */ u8 listIndex;
    /* 0x329A */ u8 listTag;
    /* 0x329B */ u8 unk_329B[0x3318 - 0x329B];
    /* 0x3318 */ u8 unk_3318;
    /* 0x3319 */ u8 unk_3319[3];
    /* 0x331C */ u32 flags_331C;
    /* 0x3320 */ u8 signature[4];
    /* 0x3324 */ u8 unk_3324[3];
    /* 0x3327 */ u8 unk_3327[8];
    /* 0x332F */ u8 unk_332F;
    /* 0x3330 */ u32 unk_3330;
    /* 0x3334 */ u32 checksum;
} SaveProfile; // size 0x3338

#define SAVE_PROFILE ((SaveProfile *)gSaveProfile)

typedef struct {
    /* 0x000 */ u32 tag;
    /* 0x004 */ char path[32];
    /* 0x024 */ s16 variables[SAVE_VARIABLE_COUNT];
    /* 0x0C4 */ s8 flags[SAVE_STORY_FLAG_COUNT / 8];
    /* 0x164 */ u8 unk_164[0x390 - 0x164];
    /* 0x390 */ VecFx32 actorPositions[SAVE_STORY_ACTOR_COUNT];
    /* 0x480 */ u16 actorAngles[SAVE_STORY_ACTOR_COUNT];
    /* 0x4A8 */ u32 checksum;
} SaveStory; // size 0x4AC

#define SAVE_STORY ((SaveStory *)gStorySave)

// Profile settings accessed through a literal at +0x2400.
typedef struct {
    /* 0x00 */ u8 unk_00[0x38];
    /* 0x38 */ u32 unk_38_0 : 8;
    /* 0x38 */ u32 language : 3;
} DeckProfileOptions;

#define PROFILE_OPTIONS ((DeckProfileOptions *)(gSaveProfile + 0x2400))

// Subregions shared by the statistics reader and duel profile calculation.
typedef struct {
    /* 0x00 */ u8 unk_00[0x24];
    /* 0x24 */ u16 total;
    /* 0x26 */ u16 successes;
    /* 0x28 */ u8 unk_28[4];
    /* 0x2C */ u16 result2;
    /* 0x2E */ u16 result3;
    /* 0x30 */ u16 result4;
    /* 0x32 */ u16 result8;
    /* 0x34 */ u16 result9;
    /* 0x36 */ u16 result10;
    /* 0x38 */ u16 result11;
    /* 0x3A */ u16 unk_3A;
    /* 0x3C */ u16 result7;
    /* 0x3E */ u16 total6;
} ProfileResults;

typedef struct {
    /* 0x00 */ u8 unk_00[0x44];
    /* 0x44 */ u32 value1;
    /* 0x48 */ u32 value2;
} ProfileValues;

#define PROFILE_VALUES ((ProfileValues *)(gSaveProfile + 0x80))
#define PROFILE_RESULTS ((ProfileResults *)(gSaveProfile + 0x280))

typedef struct {
    /* 0x0 */ u32 tag : 32;
    /* 0x4 */ u32 lastBlock : 10;
    /* 0x4 */ u32 lastSlot : 10;
    /* 0x4 */ u32 generation : 4;
    /* 0x4 */ u32 profile : 1;
    /* 0x4 */ u32 recordA : 1;
    /* 0x4 */ u32 recordB : 1;
    /* 0x4 */ u32 story : 1;
    /* 0x4 */ u32 hasProfile : 1;
} SaveHeader; // size 0x8

enum SaveKind {
    SAVE_DECK,
    SAVE_LIMIT_LIST,
    SAVE_DOWNLOAD,
    SAVE_KIND_3,
    SAVE_KIND_4,
    SAVE_KIND_5,
};

// An empty entry reads as -1. The first 24 bits select an entry and the first block
// in its chain. The top byte gives the number of data bytes in the last payload block.
typedef union {
    /* 0x0 */ s32 raw;
    struct {
        /* 0x0 */ u32 kind : 6;
        /* 0x0 */ u32 crc32 : 1;
        /* 0x0 */ u32 id : 8;
        /* 0x0 */ u32 firstBlock : 9;
        /* 0x0 */ u32 tailSize : 8;
    };
} SaveEntry; // size 0x4

// Only kinds 1, 3, 4 and 5 have a list. Byte zero holds the number of entries,
// followed by their directory indices in display order.
typedef struct {
    /* 0x0 */ u8 *list;
    /* 0x4 */ u16 *unk_04;
    /* 0x8 */ u16 *count;
    /* 0xC */ u32 size;
} SaveList; // size 0x10

// Cartridge addresses, in bytes. Links start 0x400 bytes into the FAT_ directory.
// The two HIST sections carry the checksum and tag after the payload.
typedef struct {
    /* 0x00 */ u32 directory;
    /* 0x04 */ u32 links;
    /* 0x08 */ u32 profile;
    /* 0x0C */ u32 recordA;
    /* 0x10 */ u32 recordB;
    /* 0x14 */ u32 story;
} SaveCopy; // size 0x18

extern u16 gSaveCount1;
extern u16 gSaveList3;
extern u16 gSaveStoryCopy;
extern u16 gSaveProfileCopy;
extern u16 gSaveList4;
extern u16 gSaveCount3;
extern u16 gSaveRecordBCopy;
extern u16 gSaveLastSlot;
extern u16 gSaveBlockCount;
extern u16 gSaveDirectoryGeneration;
extern u16 gSaveCount5;
extern u16 gSaveList1;
extern u16 gSaveLastBlock;
extern u16 gSaveHasProfile;
extern u16 gSaveRecordACopy;
extern u16 gSaveCount4;
extern u16 gSaveList5;
extern SaveEntry *gSaveLastEntry;
extern s32 gSaveMode;
extern u32 gSaveProfileMode;
extern u32 gSaveDirtyBlocks[1];
extern u32 gSaveSignatureError;
extern BOOL gSaveIoError;
extern BOOL gSaveReadError;
extern BOOL gSaveRetry;
extern s32 gSaveLockId;
extern s32 gSavePendingCount;
extern BOOL gSaveLockError;
extern BOOL gSaveChecksumError;
extern BOOL gSaveBusy;
extern s32 gSaveLoadState;
extern u32 data_02122980;
extern BOOL gSaveWriting;

extern u8 gSaveDirectory[SAVE_DIR_SIZE];
extern u8 gSaveProfile[SAVE_PROFILE_SIZE];
extern u8 gStorySave[SAVE_STORY_SIZE];
#define PROFILE_DECK_FLAGS ((u32 *)(gSaveProfile + 0x820))

#define SAVE_HEADER ((SaveHeader *)gSaveDirectory)
#define SAVE_ENTRIES ((SaveEntry *)((u8 *)gSaveDirectory + 8))
#define SAVE_LINKS ((u16 *)((u8 *)gSaveDirectory + 0x400))

// These two low-level transfers return TRUE on success. Most callers accumulate
// failures in gSaveIoError and return TRUE on error.
BOOL Save_WriteBackup(u32 address, const void *src, u32 size);
BOOL Save_ReadBackup(u32 address, void *dest, u32 size);
void Save_SetDirectoryDirty(s32 copy, BOOL marked);
void Save_MarkBlockDirty(u32 address);
void Save_ClearBlockDirty(u32 address);
BOOL Save_WriteDirectory(void);
SaveEntry *Save_FindEntry(SaveEntry *entry, u32 kind, u32 id, BOOL matchId);
void Save_FreeEntry(SaveEntry *entry);
s32 Save_GetEntrySize(SaveEntry *entry);
BOOL Save_ReadEntryData(SaveEntry *entry, void *dest);
BOOL Save_WriteSection(void *buf, u32 address, u32 size, u32 tag, void *header, u32 payloadSize, BOOL crc32);
BOOL Save_CheckSection(void *buf, u32 tag, void *header, u32 size, BOOL crc32);
void Save_StoreChecksum(u8 *base, s32 offset, u32 value, BOOL wide);
void Save_WriteProfile(void);
BOOL Save_ReadSection(u32 address, void *dest, s32 size, s32 split, void *suffix);
BOOL Save_CheckProfile(u8 *profile);
BOOL Save_WriteSignature(void);
BOOL Save_ReadDirectory(u8 *buf, s32 copy);
BOOL Save_CheckDirectory(u8 *buf);
void Save_ResetList(s32 kind);
void Save_ResetDirectory(void);
void Save_ReportIoError(void);
void Save_LockForWrite(void);
void Save_BeginWrite(void);
BOOL Save_EndWrite(void);
void Save_BeginRead(void);
BOOL Save_EndRead(void);
BOOL Save_FlushProfile(void);
BOOL Save_ReadProfile(u8 *profile, s32 copy);
SaveEntry *Save_AllocateEntry(u32 kind, u32 id, s32 size, BOOL crc32);
BOOL Save_WriteFile(const void *src, u32 kind, u32 id, s32 size, BOOL crc32, BOOL standalone);
BOOL Save_ReadEntry(SaveEntry *entry, void *dest, BOOL standalone);
BOOL Save_ReadFile(u32 kind, u32 id, void *dest, BOOL standalone);
BOOL Save_DeleteEntry(SaveEntry *entry, BOOL standalone);
BOOL Save_DeleteFile(u32 kind, u32 id, BOOL standalone);
BOOL Save_HasIoError(void);
u32 Save_GetEntryIndex(SaveEntry *entry);
s32 Save_FindListPosition(s32 kind, u32 index);
void Save_RemoveListIndex(s32 kind, s32 pos);
void Save_RemoveListEntry(s32 kind, s32 pos);
BOOL Save_DeleteListEntry(s32 kind, s32 pos);
BOOL Save_AppendListEntry(s32 kind, u32 id, const void *src, s32 size, BOOL standalone);
BOOL Save_ReplaceListEntry(s32 kind, s32 index, const void *src, s32 size, BOOL standalone);
s32 Save_GetListEntrySize(s32 kind, s32 index);
s32 Save_CountFreeBlocks(void);
s32 Save_CountAvailableBlocks(void);
s32 Save_CountEntries(s32 kind, s32 *countOut, s32 *blocksOut);
s32 Save_CountType3(void);
s32 Save_CountDownloadEntries(void);
s32 Save_CountType4(void);
s32 Save_CountType5(void);
s32 Save_GetDeckUsage(s32 *countOut, s32 *blocksOut);
s32 Save_GetType3Usage(s32 *countOut, s32 *blocksOut);
s32 Save_GetLimitListUsage(s32 *countOut, s32 *blocksOut);
s32 Save_GetDownloadUsage(s32 *countOut, s32 *blocksOut);
s32 Save_GetType4Usage(s32 *countOut, s32 *blocksOut);
s32 Save_GetType5Usage(s32 *countOut, s32 *blocksOut);
BOOL Save_InitBackup(void);
BOOL Save_IsProfileCorrupt(void);
void Save_InvalidateBackup(void);
void Save_InitLanguage(void);
void Save_ProbeBackup(void);
void Save_RepairDirectory(void);
BOOL Save_Load(void);
BOOL Save_Reload(void);
void Save_UpdateMilestones(void);
BOOL Save_CommitProfile(void);
BOOL Save_CommitStory(void);
BOOL Save_Reset(void);
void Save_ResetLists(void);
u32 Save_NextGeneration(void);
void func_0202df98(void);
void Save_InitAppearance(void);
void Save_InitProfile(void);
void Save_InitVariables(void);
void Save_SetVariable(s32 id, s32 value);
s16 Save_GetVariable(s32 id);
u8 *Save_GetStoryData(void);
BOOL Save_HasProfile(void);
u32 Save_HasSignatureError(void);
u32 func_0202e50c(void);
BOOL Save_SetEventFlag(s32 id, BOOL enabled);
u32 Save_TestEventFlag(s32 id);
void Save_RefreshDeckBits(void);
BOOL Save_HasDeck(s32 unused, s32 id);

#endif // SAVE_H
