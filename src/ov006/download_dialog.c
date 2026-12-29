// Confirmation and return states for the download list.
#pragma optimize_for_size off

#include "card.h"
#include "functions.h"
#include "ov006/download_list.h"
#include "variables.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x2C];
    /* 0x2C */ s32 state;
    /* 0x30 */ u8 unk_30[4];
    /* 0x34 */ s32 choice;
} DownloadDialog;

extern DownloadDialog data_ov006_02258f6c;
extern void func_ov006_02191f94(DownloadDialog *dialog, const char *text, s32 mode);
extern void func_0200ec14(void);
extern void func_0200eacc(void);

static inline BOOL DialogBusy(void)
{
    switch (data_ov006_02258f6c.state) {
    default:
        return TRUE;
    case 0:
        return FALSE;
    }
}

static inline s32 DialogAnswer(void)
{
    return 1 - data_ov006_02258f6c.choice;
}

static inline BOOL TickConfirmation(DownloadList *list)
{
    if (list->queue.confirmDelay > 0) {
        list->queue.confirmDelay--;
    }
    return list->queue.confirmDelay > 0;
}

static inline void SetStage(DownloadList *list, s32 stage)
{
    gGameState.duelSetup.unk_068 = stage;
    list->pageRequested = TRUE;
}

static inline void ReturnToList(DownloadList *list)
{
    SetStage(list, 4);
    if (list->pageRequested) {
        list->pageRequested = FALSE;
    }
}

BOOL DownloadList_WaitForMessage(DownloadList *list)
{
    if (!DialogBusy()) {
        ReturnToList(list);
    }
    return TRUE;
}

// Set a one-based opponent code to decline replacement of its saved row.
#define DOWNLOAD_PROTECT_CODE 0

#if DOWNLOAD_PROTECT_CODE
static BOOL IsProtected(const DownloadList *list)
{
    if (list->mode == 2) {
        s32 position = list->cursor->selected;

        if (position >= 0 && position < list->cursor->count && position < 32) {
            const DownloadRow *row = &list->opponents[position];

            return row->status == 1 && row->index == DOWNLOAD_PROTECT_CODE - 1;
        }
    }
    return FALSE;
}
#endif

BOOL DownloadList_ConfirmDownload(DownloadList *list)
{
    if (list->queue.confirmDelay > 0) {
        if (!TickConfirmation(list)) {
            func_ov006_02191f94(&data_ov006_02258f6c, GameText_Get(0x1199), 5);
        }
        return TRUE;
    }
    if (!DialogBusy()) {
        if (DialogAnswer()) {
#if DOWNLOAD_PROTECT_CODE
            if (IsProtected(list)) {
                ReturnToList(list);
                return TRUE;
            }
#endif
            list->unk_57E5 = -1;
            list->pending = list->cursor->selected;
            SetStage(list, 6);
        } else {
            ReturnToList(list);
        }
    }
    return TRUE;
}

BOOL DownloadList_ShowDeleteNotice(DownloadList *list)
{
    func_ov006_02191f94(&data_ov006_02258f6c, GameText_Get(0x1CB5), 3);
    SetStage(list, 14);
    return TRUE;
}

BOOL DownloadList_ShowDeletePrompt(DownloadList *list)
{
    if (!DialogBusy()) {
        func_ov006_02191f94(&data_ov006_02258f6c, GameText_Get(0x1CB6), 5);
        SetStage(list, 15);
    }
    return TRUE;
}

BOOL DownloadList_ConfirmDelete(DownloadList *list)
{
    if (!DialogBusy()) {
        if (DialogAnswer()) {
            list->unk_0024 = TRUE;
            if (func_0200cf4c() != NULL) {
                func_0200ec14();
                func_0200eacc();
            }
            SetStage(list, 16);
        } else {
            ReturnToList(list);
        }
    }
    return TRUE;
}
