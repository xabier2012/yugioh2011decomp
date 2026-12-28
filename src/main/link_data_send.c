#pragma thumb on

#include "link_assignment.h"

#include "functions.h"

BOOL Link_BroadcastData(LinkMessageState *state, u16 tag, const void *payload, u32 size, s32 sender);

BOOL Link_SendData(LinkMessageState *state, s32 target, u16 tag, const void *payload,
                   u32 size, s32 sender)
{
    LinkMessageHeader header;
    u16 sequence;

    if (Link_IsParent() && target == LINK_ALL_PEERS) {
        return Link_BroadcastData(state, tag, payload, size, sender);
    }
    sequence = state->sequence++;
    Link_InitDataHeader(&header, LINK_DATA, Link_GetPeerOption(state, target), target, sender, sequence);
    return Link_QueueMessage(state, &header, tag, payload, size, sender, 0) != -1;
}

__declspec(noinline) void Link_InitDataHeader(LinkMessageHeader *header, u8 type, u8 option, u8 target,
                                            u8 sender, u16 sequence)
{
    header->type = type;
    header->target = target;
    header->option = option;
    header->sender = sender;
    header->sequence = sequence;
}
