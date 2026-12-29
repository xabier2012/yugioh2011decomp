#ifndef OV006_DOWNLOAD_LIST_H
#define OV006_DOWNLOAD_LIST_H

#include "types.h"

typedef struct {
    /* 0x00 */ u8 unk_00[8];
    /* 0x08 */ s32 index;
    /* 0x0C */ u32 appearance;
    /* 0x10 */ s16 status;
    /* 0x12 */ s16 tag;
    /* 0x14 */ s16 savedTag;
    /* 0x16 */ u8 unk_16[4];
    /* 0x1A */ u8 nameLanguage;
    /* 0x1B */ char name[21];
    /* 0x30 */ u8 unk_30[4];
} DownloadRow;

typedef struct {
    /* 0x00 */ s32 count;
    /* 0x04 */ s32 selected;
    /* 0x08 */ s32 firstVisible;
} DownloadCursor;

typedef struct {
    /* 0x00 */ s32 first; // Row to clear if rows is NULL, otherwise the draw mode.
    /* 0x04 */ s32 index;
    /* 0x08 */ s32 end;
    /* 0x0C */ DownloadRow *rows;
} DownloadCommand;

typedef struct {
    /* 0x000 */ u8 unk_000[0xD0];
    /* 0x0D0 */ s32 currentPaletteOffset;
    /* 0x0D4 */ s32 pendingPaletteOffset;
    /* 0x0D8 */ s32 unk_0D8;
    /* 0x0DC */ DownloadCommand commands[16];
    /* 0x1DC */ s32 count;
    /* 0x1E0 */ DownloadRow *rows;
} DownloadQueue;

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x4400];
    /* 0x4400 */ DownloadRow *rows;
    /* 0x4404 */ DownloadCursor *cursor;
    /* 0x4408 */ u8 unk_4408[0x448C - 0x4408];
    /* 0x448C */ DownloadQueue queue;
    /* 0x4670 */ u8 unk_4670[0x4696 - 0x4670];
    /* 0x4696 */ u8 pageRequested;
    /* 0x4697 */ u8 unk_4697;
    /* 0x4698 */ s32 mode;
    /* 0x469C */ u8 unk_469C[0x57E4 - 0x469C];
    /* 0x57E4 */ s8 pending;
} DownloadList;

// Zero disables aliases. Set ON_DRAW to reapply an alias after rebuilding the list.
#define DOWNLOAD_LIST_ALIAS_CODE 0
#define DOWNLOAD_LIST_ALIAS_ON_DRAW 0
#define DOWNLOAD_LIST_ALIAS "Rival 10"

#if DOWNLOAD_LIST_ALIAS_CODE
void DownloadList_ApplyAlias(s32 mode, DownloadRow *row);
#endif

void DownloadList_QueueClear(DownloadQueue *queue, s32 index);
void DownloadList_ClearRow(DownloadQueue *queue, s32 index);
void DownloadList_QueueDraw(DownloadQueue *queue, s32 mode, s32 index, DownloadRow *rows);
void DownloadList_QueuePage(DownloadQueue *queue, s32 mode, s32 first, s32 count, DownloadRow *rows);
void DownloadList_DrawPage(DownloadQueue *queue, s32 mode, s32 first, s32 count, DownloadRow *rows);
void DownloadList_SetStatus(DownloadList *list, s32 status);

#endif // OV006_DOWNLOAD_LIST_H
