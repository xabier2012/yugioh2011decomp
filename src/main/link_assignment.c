// The parent assigns a packet option using a six-byte control message.
#pragma thumb on

#include "link_assignment.h"

#include "functions.h"

// Only the disconnect side effect is used here. Some modes leave the result undefined.
s32 Link_DisconnectAllPeers(void);

__declspec(noinline) void Link_InitMessageHeader(LinkMessageHeader *header, u8 type, u8 option, u8 target,
                                               u8 sender, u16 sequence)
{
    header->type = type;
    header->option = option;
    header->target = target;
    header->sender = sender;
    header->sequence = sequence;
}

BOOL Link_SendAssignment(LinkMessageState *state, s32 target, s32 sender, u8 option)
{
    LinkMessageHeader header;
    u16 sequence = state->sequence++;

    Link_InitMessageHeader(&header, LINK_ASSIGNMENT, option, target, sender, sequence);
    // Byte arithmetic lets mwcc reuse the header address for the empty payload.
    return Link_QueueMessage(state, &header, 0, (u8 *)&header + sizeof(header), 0, sender, 0) != -1;
}

void Link_ReceiveAssignment(LinkMessageState *state, const LinkMessageHeader *header)
{
    if (Link_IsParent() || !Link_IsMessageForPeer(header, Link_GetLocalPeer())) {
        return;
    }
    if (state->assigned) {
        Link_DisconnectAllPeers();
        return;
    }
    state->localOption = header->option;
    Link_SetPacketOption(state->localOption);
    Link_PauseSend(FALSE);
    Link_SetPeerAssigned(state, header->sender, TRUE);
}

__declspec(noinline) BOOL Link_IsMessageForPeer(const LinkMessageHeader *header, s32 peer)
{
    if (header->target == peer) {
        return TRUE;
    }
    if (header->target == LINK_ALL_PEERS) {
        return TRUE;
    }
    return FALSE;
}
