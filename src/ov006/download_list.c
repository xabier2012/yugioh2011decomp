// Update the pending row and queue a refresh if it is visible.
#pragma optimize_for_size off

#include "ov006/download_list.h"

extern void func_ov006_02171e1c(void *queue, s32 index);
extern void func_ov006_02171f38(void *queue, s32 mode, s32 index, DownloadRow *rows);

void DownloadList_SetStatus(DownloadList *list, s32 status)
{
    if (list->pending == -1) {
        return;
    }
    list->rows[list->pending].status = status;
    if (list->cursor->firstVisible <= list->pending && list->cursor->firstVisible + 4 >= list->pending) {
        func_ov006_02171e1c(list->queue, list->pending);
        func_ov006_02171f38(list->queue, list->mode, list->pending, list->rows);
    }
}
