#ifndef SAVE_DOWNLOAD_H
#define SAVE_DOWNLOAD_H

#include "duelist.h"
#include "save_events.h"

#define SAVE_DOWNLOAD_LIMIT 190
#define SAVE_DOWNLOAD_HIDDEN 0x80000000

typedef struct {
    /* 0x000 */ u8 id;
    /* 0x004 */ SaveTimestamp expiry;
    /* 0x00C */ DuelistWithDeck data;
    /* 0x14C */ u8 tag;
    /* 0x14D */ u8 unk_14D[7];
} SaveRecord2; // size 0x154

BOOL Save_WriteDownload(DuelistWithDeck *data, u8 tag, u32 mode, BOOL preserve);
BOOL Save_FindDownloadByCode(DuelistWithDeck *dest, u8 *tag, u32 code);
BOOL Save_FindDownloadByIdentity(DuelistWithDeck *dest, u8 *tag, const void *identity);
BOOL Save_ListDownloads(DuelistWithDeck *data, SaveTimestamp *expiry, u8 *ids, BOOL includeHidden);
u16 Save_CountDownloads(BOOL includeHidden);
u16 Save_GetDownloadId(s32 position, BOOL includeHidden);
BOOL Save_ReadDownload(s32 id, DuelistWithDeck *dest, BOOL unused);
u32 Save_DeleteDownload(s32 id);

#endif // SAVE_DOWNLOAD_H
