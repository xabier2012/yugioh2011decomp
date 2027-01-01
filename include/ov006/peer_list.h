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
    /* 0x00 */ u8 id;
} PeerListEvent;

typedef struct {
    /* 0x00 */ s32 first;
    /* 0x04 */ s32 index;
    /* 0x08 */ s32 count;
    /* 0x0C */ s32 visible;
    /* 0x10 */ u8 unk_10[0x1C - 0x10];
    /* 0x1C */ s32 minimum;
    /* 0x20 */ s32 maximum;
    /* 0x24 */ s32 position;
} PeerListSelection;

typedef struct PeerList PeerList;

typedef struct {
    /* 0x00 */ BOOL (*callback)(PeerList *list);
    /* 0x04 */ u32 unk_04;
} PeerListStep;

struct PeerList {
    /* 0x0000 */ u8 unk_0000[0xBDC];
    /* 0x0BDC */ u8 rows[0x1850 - 0xBDC];
    /* 0x1850 */ s32 state;
    /* 0x1854 */ u8 unk_1854[4];
    /* 0x1858 */ u32 unk_1858;
    /* 0x185C */ u8 unk_185C;
    /* 0x185D */ u8 unk_185D[3];
    /* 0x1860 */ s32 unk_1860;
    /* 0x1864 */ u8 unk_1864[0x188C - 0x1864];
    /* 0x188C */ PeerListSelection selection;
    /* 0x18B4 */ u8 unk_18B4[0x18F0 - 0x18B4];
    /* 0x18F0 */ s32 lastEvent;
    /* 0x18F4 */ u8 unk_18F4[0x1904 - 0x18F4];
    /* 0x1904 */ s32 count;
    /* 0x1908 */ s32 unk_1908;
    /* 0x190C */ PeerListNode *head;
    /* 0x1910 */ PeerListNode *free;
    /* 0x1914 */ PeerListNode nodes[PEER_LIST_CAPACITY];
    /* 0x2014 */ u8 unk_2014[0x2030 - 0x2014];
    /* 0x2030 */ PeerListSource source;
    /* 0x207C */ u8 unk_207C[0x2088 - 0x207C];
    /* 0x2088 */ PeerListStep step;
    /* 0x2090 */ PeerListStep nextStep;
    /* 0x2098 */ u8 tapArmed;
    /* 0x2099 */ u8 unk_2099[0x20B9 - 0x2099];
    /* 0x20B9 */ u8 unk_20B9;
    /* 0x20BA */ u8 unk_20BA[2];
    /* 0x20BC */ u8 unk_20BC;
    /* 0x20BD */ u8 unk_20BD;
};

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
void PeerList_Confirm(PeerList *list, s32 position);

BOOL PeerList_BeginEvents(PeerList *list);
void PeerList_HandleEvent(PeerList *list, s32 phase, const PeerListEvent *event, void *context);
void PeerList_DispatchEvent(PeerList *list, s32 phase, const PeerListEvent *event, void *context);

#endif // OV006_PEER_LIST_H
