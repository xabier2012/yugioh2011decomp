#pragma optimize_for_size off

#include "ov006/peer_list.h"

// Keep a missing peer for this many list updates, including the update that reaches zero.
#define PEER_LIST_TIMEOUT 120

#if PEER_LIST_TIMEOUT < 0 || PEER_LIST_TIMEOUT > 32767
#error "Peer list timeout must fit a nonnegative signed halfword"
#endif

const PeerProfile *func_ov006_02159bf0(PeerListSource *source);
s32 func_ov006_02159be4(PeerListSource *source);

PeerListNode *PeerList_TakeFree(PeerList *list)
{
    PeerListNode *node = NULL;

    if (list->free) {
        node = list->free;
        list->free = node->next;
        node->next = NULL;
    }
    return node;
}

void PeerList_Remove(PeerList *list, PeerListNode *node)
{
    PeerListNode *current = list->head;
    PeerListNode *previous = NULL;

    while (current) {
        if (current == node) {
            break;
        }
        previous = current;
        current = current->next;
    }
    if (!current) {
        return;
    }
    if (previous) {
        previous->next = current->next;
    } else {
        list->head = current->next;
    }
    PeerList_ResetNode(current);
    previous = list->free;
    if (!previous) {
        list->free = current;
        return;
    }
    while (previous->next) {
        previous = previous->next;
    }
    previous->next = node;
}

void PeerList_Append(PeerList *list, PeerListNode *node)
{
    PeerListNode *last = list->head;

    if (!last) {
        list->head = node;
        return;
    }
    while (last->next) {
        last = last->next;
    }
    last->next = node;
}

PeerListNode *PeerList_Find(PeerList *list, s32 index)
{
    PeerListNode *node = list->head;

    while (node) {
        if (node->index == index) {
            break;
        }
        node = node->next;
    }
    return node;
}

s32 PeerList_Count(PeerList *list)
{
    PeerListNode *node = list->head;
    s32 count = 0;

    while (node) {
        node = node->next;
        count++;
    }
    return count;
}

// The caller supplies a position within the active list.
PeerListNode *PeerList_At(PeerList *list, s32 position)
{
    PeerListNode *node = list->head;

    while (position > 0) {
        node = node->next;
        position--;
    }
    return node;
}

void PeerList_Update(PeerList *list)
{
    s32 i;
    const PeerProfile *profiles = func_ov006_02159bf0(&list->source);
    s32 span = func_ov006_02159be4(&list->source);

    for (i = 0; i < PEER_LIST_CAPACITY; i++) {
        PeerListNode *node = &list->nodes[i];

        // State 5 bypasses the countdown. Mark the other entries stale until refreshed below.
        node->remaining--;
        if (node->profile.state == 5) {
            node->remaining = -1;
        }
        node->profile.state = 7;
        if (node->remaining < 0) {
            node->remaining = -1;
            PeerList_Remove(list, node);
        }
    }

    for (i = 0; i < span; i++) {
        PeerListNode *node;
        const PeerProfile *profile = &profiles[i];

        if (profile->state == 0) {
            continue;
        }
        node = PeerList_Find(list, i);
        if (!node) {
            node = PeerList_TakeFree(list);
            if (node) {
                node->index = i;
                PeerList_Append(list, node);
            }
        }
        if (node) {
            node->profile.state = profile->state;
            node->profile.unk_04 = profile->unk_04;
            node->profile.appearance = profile->appearance;
            node->profile.facePartColor = profile->facePartColor;
            node->profile.thirdPartColor = profile->thirdPartColor;
            node->profile.unk_10 = profile->unk_10;
            node->profile.nameLanguage = profile->nameLanguage;
            node->profile.unk_15 = profile->unk_15;
            node->profile.name = profile->name;
            node->profile.options[0] = profile->options[0];
            node->profile.options[1] = profile->options[1];
            node->profile.options[2] = profile->options[2];
            node->profile.options[3] = profile->options[3];
            node->profile.unk_2F = profile->unk_2F;
            node->remaining = PEER_LIST_TIMEOUT;
        }
    }
    list->count = PeerList_Count(list);
}
