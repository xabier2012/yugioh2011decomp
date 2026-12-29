// Expand a page command into up to five draw commands in the same queue.
#pragma optimize_for_size off

#include <mi.h>

#include "functions.h"
#include "ov006/download_list.h"

void DownloadList_QueuePage(DownloadQueue *queue, s32 mode, s32 first, s32 count, DownloadRow *rows)
{
    if (queue->count >= 16) {
        return;
    }
    queue->commands[queue->count].first = mode;
    queue->commands[queue->count].index = first;
    // Zero denotes an individual row, even when the page is empty.
    queue->commands[queue->count].end = count + 1;
    queue->commands[queue->count].rows = rows;
    queue->rows = rows;
    queue->count++;
}

void DownloadList_DrawPage(DownloadQueue *queue, s32 mode, s32 first, s32 count, DownloadRow *rows)
{
    DownloadBackground bg = func_ov006_02154c30(0x12);

    if (first + 5 < count) {
        count = first + 5;
    }
    MIi_CpuClear32(0, bg.tiles + 61 * 32, 5 * 78 * 32);
    MIi_CpuClear32(0, bg.map, 32 * 64 * sizeof(u16));
    for (; first < count; first++) {
        DownloadList_QueueDraw(queue, mode, first, rows);
    }
}
