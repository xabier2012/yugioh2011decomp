// Update the pending row and queue a refresh if it is visible.
#pragma optimize_for_size off

#include "ov006/download_list.h"

// Replace the list label after a successful table download. Zero keeps the received name.
#define DOWNLOAD_LIST_ALIAS_CODE 0
#define DOWNLOAD_LIST_ALIAS "Rival 10"

void DownloadList_SetStatus(DownloadList *list, s32 status)
{
    if (list->pending == -1) {
        return;
    }
    list->rows[list->pending].status = status;
#if DOWNLOAD_LIST_ALIAS_CODE
    if (list->mode == 2 && status == 1) {
        DownloadRow *row = &list->rows[list->pending];

        if (row->index == DOWNLOAD_LIST_ALIAS_CODE - 1 && !(row->appearance & 0x80000000) &&
            row->nameLanguage >= 1 && row->nameLanguage <= 5) {
            static const char alias[21] = DOWNLOAD_LIST_ALIAS;
            s32 i;

            for (i = 0; i < 20; i++) {
                row->name[i] = alias[i];
            }
            row->name[20] = '\0';
        }
    }
#endif
    if (list->cursor->firstVisible <= list->pending && list->cursor->firstVisible + 4 >= list->pending) {
        DownloadList_QueueClear(&list->queue, list->pending);
        DownloadList_QueueDraw(&list->queue, list->mode, list->pending, list->rows);
    }
}
