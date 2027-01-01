#ifndef OV006_PEER_LIST_H
#define OV006_PEER_LIST_H

#include "ov006/peer_import.h"
#include "ov006/peer_records.h"

#define PEER_LIST_CAPACITY 32

typedef struct PeerListNode PeerListNode;

struct PeerListNode {
    /* 0x00 */ PeerProfile profile;
    /* 0x30 */ s16 index;
    /* 0x32 */ s16 remaining;
    /* 0x34 */ PeerListNode *next;
};

typedef struct {
    /* 0x00 */ u8 unk_00[0x48];
    /* 0x48 */ PeerExchange *exchange;
} PeerListSource;

typedef struct {
    /* 0x0000 */ u8 unk_0000[0x1904];
    /* 0x1904 */ s32 count;
    /* 0x1908 */ s32 unk_1908;
    /* 0x190C */ PeerListNode *head;
    /* 0x1910 */ PeerListNode *free;
    /* 0x1914 */ PeerListNode nodes[PEER_LIST_CAPACITY];
    /* 0x2014 */ u8 unk_2014[0x2030 - 0x2014];
    /* 0x2030 */ PeerListSource source;
} PeerList;

void PeerProfile_Reset(PeerProfile *profile);
void PeerList_ResetNode(PeerListNode *node);
void PeerList_Init(PeerList *list);
PeerListNode *PeerList_TakeFree(PeerList *list);
void PeerList_Remove(PeerList *list, PeerListNode *node);
void PeerList_Append(PeerList *list, PeerListNode *node);
PeerListNode *PeerList_Find(PeerList *list, s32 index);
s32 PeerList_Count(PeerList *list);
PeerListNode *PeerList_At(PeerList *list, s32 position);
void PeerList_Update(PeerList *list);

#endif // OV006_PEER_LIST_H
