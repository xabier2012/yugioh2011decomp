#pragma optimize_for_size off

#include "ov006/peer_list.h"

#include "sound.h"
#include "touch.h"

// Event 9 has its own sound request. Event 16 and row changes use other cues.
#define PEER_EVENT_9_CUE 74
#define PEER_ROW_CUE 73
#define PEER_EVENT_16_CUE 75

s32 func_ov006_0216a6b0(void *rows, s32 index);
s32 func_ov006_02154168(PeerListSelection *selection, s32 index);
void func_ov006_0215f85c(PeerList *list, s32 index);
s32 func_ov006_02153f5c(PeerListSelection *selection, s32 delta);
s32 func_ov006_02153f38(PeerListSelection *selection, s32 y);
void func_ov006_02168820(void *rows, s32 event, s32 value);

extern const PeerListStep data_ov006_021d0e58;
extern const PeerListStep data_020a2680;

BOOL PeerList_BeginEvents(PeerList *list)
{
    PeerList_Update(list);
    list->step = data_ov006_021d0e58;
    list->nextStep = data_020a2680;
    return TRUE;
}

void PeerList_HandleEvent(PeerList *list, s32 phase, const PeerListEvent *event, void *context)
{
    switch (event->id) {
    case 9:
        if (phase == 1) {
            list->unk_185C = 1;
            func_02034b80(PEER_EVENT_9_CUE, -1, 0, 1);
        }
        list->unk_1860 = 0;
        break;
    case 16:
        if (phase == 1) {
            list->state = 14;
            func_02034b80(PEER_EVENT_16_CUE, -1, 0, 1);
        }
        break;
    case 14: {
        s32 i;
        s32 previous = list->selection.index;
        s32 x;
        s32 y;

        Touch_GetPosition(&x, &y);
        // Test the lower edge inclusively, scanning from the last row.
        for (i = list->count - 1; i >= 0; i--) {
            s32 top = func_ov006_0216a6b0(list->rows, i);

            if (top > 16 && top <= 192 && y > top && y <= top + 64) {
                break;
            }
        }
        if (i < 0) {
            list->tapArmed = 0;
            return;
        }
        if (phase == 1) {
            if (i != previous) {
                list->tapArmed = 0;
                func_ov006_02154168(&list->selection, i);
                func_02034b80(PEER_ROW_CUE, -1, 0, 1);
            } else {
                if (list->tapArmed) {
                    func_ov006_0215f85c(list, i);
                }
                list->tapArmed = 1;
            }
        }
        list->unk_1860 = 2;
        break;
    }
    case 3:
        if (phase == 1) {
            s32 previous = list->selection.index;

            func_ov006_02153f5c(&list->selection, -88);
            list->unk_1860 = 2;
            if (previous != list->selection.index) {
                func_02034b80(PEER_ROW_CUE, -1, 0, 1);
            }
        }
        if (list->count != 0) {
            func_ov006_02168820(list->rows, 14, 0);
        }
        break;
    case 4:
        if (phase == 1) {
            s32 previous = list->selection.index;

            func_ov006_02153f5c(&list->selection, 88);
            list->unk_1860 = 2;
            if (previous != list->selection.index) {
                func_02034b80(PEER_ROW_CUE, -1, 0, 1);
            }
        }
        if (list->count != 0) {
            func_ov006_02168820(list->rows, 14, 0);
        }
        break;
    case 5:
        if (list->count <= 2) {
            return;
        }
        if (phase == 3) {
            s32 x;
            s32 y;

            Touch_GetPosition(&x, &y);
            func_ov006_02153f38(&list->selection, y);
            list->unk_1860 = 2;
        }
        func_ov006_02168820(list->rows, 14, 0);
        break;
    }
    list->lastEvent = event->id;
}
