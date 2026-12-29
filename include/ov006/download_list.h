#ifndef OV006_DOWNLOAD_LIST_H
#define OV006_DOWNLOAD_LIST_H

#include "types.h"

typedef struct {
    /* 0x00 */ s32 fileIndex;
    /* 0x04 */ s32 number;
    /* 0x08 */ s32 index;
    /* 0x0C */ u32 appearance;
    /* 0x10 */ s16 status;
    /* 0x12 */ s16 tag;
    /* 0x14 */ s16 savedTag;
    /* 0x16 */ u8 unk_16[2];
    /* 0x18 */ u16 fileSize;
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
    /* 0x000 */ u8 unk_000[0xC0];
    /* 0x0C0 */ s32 confirmDelay;
    /* 0x0C4 */ u8 unk_0C4[0x0D0 - 0x0C4];
    /* 0x0D0 */ s32 currentPaletteOffset;
    /* 0x0D4 */ s32 pendingPaletteOffset;
    /* 0x0D8 */ s32 unk_0D8;
    /* 0x0DC */ DownloadCommand commands[16];
    /* 0x1DC */ s32 count;
    /* 0x1E0 */ DownloadRow *rows;
} DownloadQueue;

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x20];
    /* 0x0020 */ s32 delay;
    /* 0x0024 */ u8 unk_0024;
    /* 0x0025 */ u8 unk_0025[3];
    /* 0x0028 */ DownloadRow mode0[9];
    /* 0x01FC */ DownloadRow mode1[202];
    /* 0x2B04 */ DownloadRow opponents[32];
    /* 0x3184 */ DownloadRow mode3[85];
    /* 0x42C8 */ u8 unk_42C8[0x43D0 - 0x42C8];
    /* 0x43D0 */ DownloadCursor cursors[4];
    /* 0x4400 */ DownloadRow *rows;
    /* 0x4404 */ DownloadCursor *cursor;
    /* 0x4408 */ s32 inputMode;
    /* 0x440C */ s32 unk_440C;
    /* 0x4410 */ s32 inputSelected;
    /* 0x4414 */ s32 inputFirstVisible;
    /* 0x4418 */ u8 unk_4418;
    /* 0x4419 */ u8 unk_4419[0x448C - 0x4419];
    /* 0x448C */ DownloadQueue queue;
    /* 0x4670 */ u8 unk_4670[0x4695 - 0x4670];
    /* 0x4695 */ u8 unk_4695;
    /* 0x4696 */ u8 pageRequested;
    /* 0x4697 */ u8 unk_4697;
    /* 0x4698 */ s32 mode;
    /* 0x469C */ s32 unk_469C;
    /* 0x46A0 */ u8 unk_46A0[0x57E4 - 0x46A0];
    /* 0x57E4 */ s8 pending;
    /* 0x57E5 */ s8 unk_57E5;
} DownloadList;

// Zero disables aliases. Set ON_DRAW to reapply an alias after rebuilding the list.
#define DOWNLOAD_LIST_ALIAS_CODE 0
#define DOWNLOAD_LIST_ALIAS_ON_DRAW 0
#define DOWNLOAD_LIST_ALIAS "Rival 10"

#if DOWNLOAD_LIST_ALIAS_CODE
void DownloadList_ApplyAlias(s32 mode, DownloadRow *row);
#endif

BOOL DownloadList_IsWaiting(DownloadList *list);
BOOL DownloadList_ResetDelay(DownloadList *list);
BOOL DownloadList_TickDelay(DownloadList *list);
BOOL DownloadList_UpdateFiles(DownloadList *list);
void DownloadList_SelectMode(DownloadList *list);
void DownloadList_CopyCursor(DownloadList *list);
void DownloadList_QueueClear(DownloadQueue *queue, s32 index);
void DownloadList_ClearRow(DownloadQueue *queue, s32 index);
void DownloadList_QueueDraw(DownloadQueue *queue, s32 mode, s32 index, DownloadRow *rows);
void DownloadList_QueuePage(DownloadQueue *queue, s32 mode, s32 first, s32 count, DownloadRow *rows);
void DownloadList_DrawPage(DownloadQueue *queue, s32 mode, s32 first, s32 count, DownloadRow *rows);
BOOL DownloadList_WaitForMessage(DownloadList *list);
BOOL DownloadList_ConfirmDownload(DownloadList *list);
BOOL DownloadList_ShowDeleteNotice(DownloadList *list);
BOOL DownloadList_ShowDeletePrompt(DownloadList *list);
BOOL DownloadList_ConfirmDelete(DownloadList *list);
void DownloadList_SetStatus(DownloadList *list, s32 status);

#endif // OV006_DOWNLOAD_LIST_H
