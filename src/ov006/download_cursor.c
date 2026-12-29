// Select one of four download tables and copy its cursor into the input state.
#pragma optimize_for_size off

#include "ov006/download_list.h"

extern void *func_0200cf4c(void);
extern s32 func_0200dbd4(void *context);

BOOL DownloadList_IsWaiting(DownloadList *list)
{
    if (func_0200cf4c() != NULL && func_0200dbd4(func_0200cf4c())) {
        return TRUE;
    }
    return FALSE;
}

BOOL DownloadList_ResetDelay(DownloadList *list)
{
    if (list->delay != 0) {
        list->delay = 0;
        return TRUE;
    }
    return FALSE;
}

BOOL DownloadList_TickDelay(DownloadList *list)
{
    if (list->delay > 1) {
        list->delay--;
        return list->delay > 1;
    }
    return FALSE;
}

void DownloadList_SelectMode(DownloadList *list)
{
    if (list->mode < 0) {
        list->mode = 3;
    } else if (list->mode >= 4) {
        list->mode = 0;
    }
    switch (list->mode) {
    case 0:
        list->rows = list->mode0;
        break;
    case 1:
        list->rows = list->mode1;
        break;
    case 2:
        list->rows = list->opponents;
        break;
    case 3:
        list->rows = list->mode3;
        break;
    }
    list->cursor = &list->cursors[list->mode];
}

void DownloadList_CopyCursor(DownloadList *list)
{
    list->inputMode = list->mode;
    list->unk_440C = list->unk_469C;
    list->inputSelected = list->cursor->selected;
    list->inputFirstVisible = list->cursor->firstVisible;
    list->unk_4418 = list->unk_4695;
}
