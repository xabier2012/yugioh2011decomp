#pragma optimize_for_size off

#include "ov006/peer_list.h"

void func_ov006_02162fe8(PeerList *list, s32 phase, const PeerListEvent *event, void *context);
void func_ov006_02162318(PeerList *list, s32 phase, const PeerListEvent *event, void *context);
void func_ov006_02164664(PeerList *list, s32 phase, const PeerListEvent *event, void *context);
void func_ov006_02160e7c(PeerList *list, s32 phase, const PeerListEvent *event, void *context);
void func_ov006_021651d8(PeerList *list, s32 phase, const PeerListEvent *event, void *context);

void PeerList_DispatchEvent(PeerList *list, s32 phase, const PeerListEvent *event, void *context)
{
    switch (list->state) {
    case 1:
        PeerList_HandleEvent(list, phase, event, context);
        break;
    case 2:
        func_ov006_02162fe8(list, phase, event, context);
        break;
    case 3:
        func_ov006_02162318(list, phase, event, context);
        break;
    case 5:
        func_ov006_02164664(list, phase, event, context);
        break;
    case 6:
        func_ov006_02160e7c(list, phase, event, context);
        break;
    case 12:
        func_ov006_021651d8(list, phase, event, context);
        break;
    }
}
