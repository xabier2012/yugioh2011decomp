// Overlay 6 download row commands and sub-screen background storage.
#pragma optimize_for_size off

#include <mi.h>

#include "ov006/download_list.h"

typedef struct {
    /* 0x00 */ u16 *map;
    /* 0x04 */ u8 *tiles;
} DownloadBackground;

extern DownloadBackground func_ov006_02154c30(s32 layer);

void DownloadList_QueueClear(DownloadQueue *queue, s32 index)
{
    if (queue->count >= 16) {
        return;
    }
    queue->commands[queue->count].first = index;
    queue->commands[queue->count].index = 0;
    queue->commands[queue->count].end = 0;
    queue->commands[queue->count].rows = NULL;
    queue->count++;
}

void DownloadList_ClearRow(DownloadQueue *queue, s32 index)
{
    s32 y = 31 * index + 45;
    DownloadBackground bg = func_ov006_02154c30(0x12);
    s32 offset;
    u16 *line;
    s32 i;

    MIi_CpuClear32(0, bg.tiles + (index % 5 * 78 + 61) * 32, 78 * 32);
    offset = (y >> 3) * 32 + 34;
    while (offset > 2048) {
        offset -= 2048;
    }
    line = bg.map + offset;
    if ((y & 7) == 0) {
        line -= 32;
    }
    for (i = 0; i < 3; i++) {
        MIi_CpuClear16(0, line, 26 * sizeof(u16));
        line += 32;
    }
}

void DownloadList_QueueDraw(DownloadQueue *queue, s32 mode, s32 index, DownloadRow *rows)
{
    if (queue->count >= 16) {
        return;
    }
    queue->commands[queue->count].first = mode;
    queue->commands[queue->count].index = index;
    queue->commands[queue->count].end = 0;
    queue->commands[queue->count].rows = rows;
    queue->count++;
}
