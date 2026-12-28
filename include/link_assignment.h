#ifndef LINK_ASSIGNMENT_H
#define LINK_ASSIGNMENT_H

#include "types.h"

#define LINK_PEER_COUNT       4
#define LINK_ALL_PEERS        4
#define LINK_DATA             0x02
#define LINK_ASSIGNMENT       0x10
#define LINK_ASSIGNMENT_DELAY 1

typedef struct {
    /* 0x00 */ u8 type;
    /* 0x01 */ u8 option;
    /* 0x02 */ u8 target;
    /* 0x03 */ u8 sender;
    /* 0x04 */ u16 sequence;
} LinkMessageHeader;

// Known prefix of the message state shared by the link callbacks.
typedef struct {
    /* 0x00 */ u32 unk_00;
    /* 0x04 */ BOOL present[LINK_PEER_COUNT];
    /* 0x14 */ u32 unk_14;
    /* 0x18 */ u16 sequence;
    /* 0x1A */ u16 unk_1A;
    /* 0x1C */ u32 connected;
    /* 0x20 */ u8 options[LINK_PEER_COUNT];
    /* 0x24 */ u8 lastOption;
    /* 0x25 */ u8 localOption;
    /* 0x26 */ u8 unk_26;
    /* 0x27 */ u8 assigned;
    /* 0x28 */ u8 pending[LINK_PEER_COUNT];
    /* 0x2C */ u8 delay[LINK_PEER_COUNT];
    /* 0x30 */ u8 pendingCount;
} LinkMessageState;

void Link_IgnoreSendResult(s32 result, u32 id, u16 tagLow, u16 tagHigh);
s32 Link_QueueMessage(LinkMessageState *state, const LinkMessageHeader *header, u32 tag,
                      const void *payload, u32 size, u32 sender, u32 flags);

BOOL Link_SendData(LinkMessageState *state, s32 target, u16 tag, const void *payload, u32 size, s32 sender);
void Link_InitDataHeader(LinkMessageHeader *header, u8 type, u8 option, u8 target, u8 sender, u16 sequence);
s32 Link_ReceiveData(LinkMessageState *state, s32 local, s32 sender, u32 tag, void *dest, u32 capacity);

void Link_InitMessageHeader(LinkMessageHeader *header, u8 type, u8 option, u8 target, u8 sender, u16 sequence);
BOOL Link_SendAssignment(LinkMessageState *state, s32 target, s32 sender, u8 option);
void Link_ReceiveAssignment(LinkMessageState *state, const LinkMessageHeader *header);
BOOL Link_IsMessageForPeer(const LinkMessageHeader *header, s32 peer);

void Link_ClearPeerList(LinkMessageState *state);
s32 Link_CountPeerList(const LinkMessageState *state);
void Link_ScheduleNewPeers(LinkMessageState *state);
void Link_RefreshAssignedPeers(LinkMessageState *state);
void Link_ResetAssignmentState(LinkMessageState *state);
void Link_InitAssignments(LinkMessageState *state);
void Link_RenewLocalOption(LinkMessageState *state);
u8 Link_NextPacketOption(LinkMessageState *state);
void Link_ClearUnusedOptions(LinkMessageState *state);
u8 Link_GetPeerOption(const LinkMessageState *state, u8 peer);
void Link_ClearPendingAssignments(LinkMessageState *state);
void Link_ScheduleAssignment(LinkMessageState *state, u8 peer);
BOOL Link_IsAssignmentReady(LinkMessageState *state, u8 index);
void Link_AssignPendingPeer(LinkMessageState *state, u8 index);
void Link_ProcessPendingAssignments(LinkMessageState *state);
s32 Link_CountAssignedPeers(const LinkMessageState *state);
void Link_SetPeerAssigned(LinkMessageState *state, s32 peer, BOOL assigned);

#endif // LINK_ASSIGNMENT_H
