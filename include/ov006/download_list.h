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
    /* 0x00 */ u8 unk_00[4];
    /* 0x04 */ s32 selected;
    /* 0x08 */ s32 firstVisible;
} DownloadCursor;

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x4400];
    /* 0x4400 */ DownloadRow *rows;
    /* 0x4404 */ DownloadCursor *cursor;
    /* 0x4408 */ u8 unk_4408[0x448C - 0x4408];
    /* 0x448C */ u8 queue[0x1E0];
    /* 0x466C */ u8 unk_466C[0x4698 - 0x466C];
    /* 0x4698 */ s32 mode;
    /* 0x469C */ u8 unk_469C[0x57E4 - 0x469C];
    /* 0x57E4 */ s8 pending;
} DownloadList;

void DownloadList_SetStatus(DownloadList *list, s32 status);

#endif // OV006_DOWNLOAD_LIST_H
