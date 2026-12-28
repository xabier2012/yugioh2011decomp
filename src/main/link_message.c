// Copy a link header and its optional payload into the send queue.
#pragma thumb on

#include "link_assignment.h"
#include "link_queue.h"
#include "mi.h"

void Link_IgnoreSendResult(s32 result, u32 id, u16 tagLow, u16 tagHigh)
{
}

s32 Link_QueueMessage(LinkMessageState *state, const LinkMessageHeader *header, u32 tag,
                      const void *payload, u32 size, u32 sender, u32 flags)
{
    u32 length = size + sizeof(*header);
    LinkMessageHeader *copy = LinkSendQueue_Alloc(LinkSendQueue_Get(), length);

    MI_CpuCopy8(&header->type, &copy->type, 1);
    MI_CpuCopy8(&header->option, &copy->option, 1);
    copy->target = header->target;
    copy->sender = header->sender;
    MI_CpuCopy8(&header->sequence, &copy->sequence, 2);
    if (size) {
        MI_CpuCopy8(payload, (u8 *)copy + sizeof(*copy), size);
    }
    return LinkSendQueue_Push(LinkSendQueue_Get(), tag, sender, flags, header->option, length, (u8 *)copy,
                              Link_IgnoreSendResult);
}
