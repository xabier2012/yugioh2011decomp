#pragma optimize_for_size off

#include "ov006/peer_list.h"

void PeerList_Init(PeerList *list)
{
    s32 i;

    list->head = NULL;
    for (i = 0; i < PEER_LIST_CAPACITY - 1; i++) {
        PeerList_ResetNode(&list->nodes[i]);
        list->nodes[i].next = &list->nodes[i + 1];
    }
    PeerList_ResetNode(&list->nodes[i]);
    list->nodes[i].next = NULL;
    list->free = list->nodes;
    list->unk_1908 = 0;
    list->count = 0;
}
