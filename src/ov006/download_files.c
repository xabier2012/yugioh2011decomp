// Finish loading the file list before switching to the download tabs.
#pragma optimize_for_size off

#include "ov006/download_list.h"
#include "variables.h"

extern BOOL func_0200eb38(s32 first, s32 count);
extern s32 func_0200ec08(void);
extern void func_ov006_0216f9e4(DownloadList *list);
extern BOOL func_ov006_0216f088(DownloadList *list);

// A nonzero code moves its first match to the front of a newly built opponent table.
#define DOWNLOAD_LIST_FIRST_CODE 0

#if DOWNLOAD_LIST_FIRST_CODE
static void PrioritizeOpponent(DownloadList *list)
{
    s32 i;
    s32 count = list->cursors[2].count;

    if (count > 32 || list->pending != -1 || list->queue.count != 0) {
        return;
    }
    for (i = 0; i < count; i++) {
        if (list->opponents[i].index == DOWNLOAD_LIST_FIRST_CODE - 1) {
            DownloadRow match = list->opponents[i];

            // Move the entire row so the request still uses the original file index.
            for (; i > 0; i--) {
                list->opponents[i] = list->opponents[i - 1];
            }
            list->opponents[0] = match;
            return;
        }
    }
}
#endif

static inline BOOL TakeRequest(DownloadList *list)
{
    if (list->pageRequested) {
        list->pageRequested = FALSE;
        return TRUE;
    }
    return FALSE;
}

BOOL DownloadList_UpdateFiles(DownloadList *list)
{
#if DOWNLOAD_LIST_FIRST_CODE
    BOOL fresh = list->cursors[2].count == 0;
#endif

    if (TakeRequest(list)) {
        if (func_0200eb38(0, 255)) {
            return FALSE;
        }
    }
    DownloadList_TickDelay(list);
    if (func_0200ec08() == 0) {
        if (list->delay > 1) {
            return TRUE;
        }
        if (DownloadList_IsWaiting(list)) {
            return TRUE;
        }
        if (DownloadList_ResetDelay(list)) {
            return FALSE;
        }
        func_ov006_0216f9e4(list);
#if DOWNLOAD_LIST_FIRST_CODE
        if (fresh) {
            PrioritizeOpponent(list);
        }
#endif
        gGameState.duelSetup.unk_068 = 3;
        list->pageRequested = TRUE;
        return TRUE;
    }
    return func_ov006_0216f088(list);
}
