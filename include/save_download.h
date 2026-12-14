#ifndef SAVE_DOWNLOAD_H
#define SAVE_DOWNLOAD_H

#include "types.h"
#include "save_events.h"

#define SAVE_DOWNLOAD_LIMIT 190
#define SAVE_DOWNLOAD_HIDDEN 0x80000000

typedef struct {
    /* 0x00 */ u32 identity[3];
    /* 0x0C */ u8 unk_0C[0x33 - 0xC];
    /* 0x33 */ u8 code;
    /* 0x34 */ u32 flags;
    /* 0x38 */ u8 unk_38[0x5E - 0x38];
    /* 0x5E */ u8 retained[3];
    /* 0x61 */ u8 unk_61[0x140 - 0x61];
} DownloadData; // size 0x140

typedef struct {
    /* 0x000 */ u8 id;
    /* 0x004 */ SaveTimestamp expiry;
    /* 0x00C */ DownloadData data;
    /* 0x14C */ u8 tag;
    /* 0x14D */ u8 unk_14D[7];
} SaveRecord2; // size 0x154

BOOL Save_WriteDownload(DownloadData *data, u8 tag, u32 mode, BOOL preserve);
BOOL Save_FindDownloadByCode(DownloadData *dest, u8 *tag, u32 code);
BOOL Save_FindDownloadByIdentity(DownloadData *dest, u8 *tag, const void *identity);
BOOL Save_ListDownloads(DownloadData *data, SaveTimestamp *expiry, u8 *ids, BOOL includeHidden);
u16 Save_CountDownloads(BOOL includeHidden);
u16 Save_GetDownloadId(s32 position, BOOL includeHidden);
BOOL Save_ReadDownload(s32 id, DownloadData *dest);
u32 Save_DeleteDownload(s32 id);

#endif // SAVE_DOWNLOAD_H
