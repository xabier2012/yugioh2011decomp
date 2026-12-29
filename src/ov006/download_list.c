// Update the pending row and queue a refresh if it is visible.
#pragma optimize_for_size off

#include "ov006/download_list.h"

#if DOWNLOAD_LIST_ALIAS_CODE
void DownloadList_ApplyAlias(s32 mode, DownloadRow *row)
{
    static const char alias[21] = DOWNLOAD_LIST_ALIAS;
    s32 i;

    if (mode != 2 || row->status != 1 || row->index != DOWNLOAD_LIST_ALIAS_CODE - 1 ||
        (row->appearance & 0x80000000) || row->nameLanguage < 1 || row->nameLanguage > 5) {
        return;
    }
    for (i = 0; i < 20; i++) {
        row->name[i] = alias[i];
    }
    row->name[20] = '\0';
}
#endif

void DownloadList_SetStatus(DownloadList *list, s32 status)
{
    if (list->pending == -1) {
        return;
    }
    list->rows[list->pending].status = status;
#if DOWNLOAD_LIST_ALIAS_CODE && !DOWNLOAD_LIST_ALIAS_ON_DRAW
    DownloadList_ApplyAlias(list->mode, &list->rows[list->pending]);
#endif
    if (list->cursor->firstVisible <= list->pending && list->cursor->firstVisible + 4 >= list->pending) {
        DownloadList_QueueClear(&list->queue, list->pending);
        DownloadList_QueueDraw(&list->queue, list->mode, list->pending, list->rows);
    }
}
