// Outgoing link messages. New messages enter at the head and pack from the tail.
#pragma thumb on

#include "link_queue.h"
#include "mi.h"

#define LINK_FRAGMENT_FIRST 1
#define LINK_FRAGMENT_LAST  2

typedef struct LinkFragment {
    /* 0x00 */ u16 tag;
    /* 0x02 */ u16 offset;
    /* 0x04 */ u16 length;
    /* 0x06 */ u8 flags;
    /* 0x07 */ u8 mask;
} LinkFragment;

static LinkSendQueue *sLinkSendQueue;

LinkSendQueue *LinkSendQueue_Get(void)
{
    return sLinkSendQueue;
}

static inline void LinkSendQueue_Unlink(LinkSendMessage **head, LinkSendMessage **tail, LinkSendMessage *msg)
{
    if (msg->newer != NULL) {
        msg->newer->older = msg->older;
    } else if (*head == msg) {
        *head = msg->older;
    }
    if (msg->older != NULL) {
        msg->older->newer = msg->newer;
    } else if (tail != NULL && *tail == msg) {
        *tail = msg->newer;
    }
}

__declspec(noinline) void LinkSendQueue_Remove(LinkSendQueue *queue, LinkSendMessage *msg)
{
    LinkSendQueue_Unlink(&queue->newest, &queue->oldest, msg);
    if (!(msg->flags & LINK_SEND_BORROWED)) {
        queue->release(msg->data);
    }
    queue->release(msg);
}

__declspec(noinline) void LinkSendQueue_Notify(LinkSendMessage *msg, s32 result)
{
    if (msg->callback != NULL) {
        msg->callback(result, msg->id, msg->tagLow, msg->tagHigh);
    }
}

void *LinkSendQueue_Alloc(LinkSendQueue *queue, u32 length)
{
    void *data = queue->alloc(length, 4);

    if (data == NULL) {
        LinkSendQueue_DropUnsent(queue);
        data = queue->alloc(length, 4);
        if (data == NULL) {
            goto done;
        }
    }
    MI_CpuFill8(data, 0, length);
done:
    return data;
}

void LinkSendQueue_Init(LinkSendQueue *queue, LinkQueueAlloc alloc, LinkQueueFree release)
{
    if (queue == NULL) {
        queue = alloc(sizeof(*queue), 4);
        if (queue == NULL) {
            return;
        }
        MI_CpuFill8(queue, 0, sizeof(*queue));
    }
    sLinkSendQueue = queue;
    queue->alloc = alloc;
    queue->release = release;
}

void LinkSendQueue_Destroy(LinkSendQueue *queue)
{
    if (queue != NULL) {
        LinkQueueFree release = queue->release;
        LinkSendMessage *msg = queue->newest;

        while (msg != NULL) {
            LinkSendMessage *older = msg->older;

            LinkSendQueue_Remove(queue, msg);
            msg = older;
        }
        release(queue);
    }
    sLinkSendQueue = NULL;
}

static inline void LinkSendQueue_Prepend(LinkSendMessage **head, LinkSendMessage **tail, LinkSendMessage *msg)
{
    msg->newer = NULL;
    msg->older = *head;
    if (*head != NULL) {
        (*head)->newer = msg;
    }
    *head = msg;
    if (tail != NULL && *tail == NULL) {
        *tail = msg;
    }
}

u32 LinkSendQueue_Push(LinkSendQueue *queue, u16 tagLow, u16 tagHigh, u32 flags, u8 mask, u32 length, u8 *data, LinkSendCallback callback)
{
    LinkSendMessage *msg;

    if (queue == NULL) {
        return -1;
    }
    msg = LinkSendQueue_Alloc(queue, sizeof(*msg));
    if (msg == NULL) {
        return -1;
    }
    msg->id = queue->nextId;
    msg->tagLow = tagLow;
    msg->tagHigh = tagHigh;
    msg->flags = flags;
    msg->mask = mask;
    msg->offset = 0;
    msg->length = length;
    msg->data = data;
    msg->callback = callback;
    LinkSendQueue_Prepend(&queue->newest, &queue->oldest, msg);
    // Reserve all ones for allocation failure.
    if (++queue->nextId == (u32)-1) {
        queue->nextId++;
    }
    return msg->id;
}

u32 LinkSendQueue_Pack(LinkSendQueue *queue, u8 *buffer, u32 capacity, BOOL overrideMask, u8 mask)
{
    u32 used;
    LinkSendMessage *msg;
    s32 length, aligned;

    if (queue == NULL) {
        return 0;
    }
    msg = queue->oldest;
    used = 0;
    while (msg != NULL) {
        LinkSendMessage *newer = msg->newer;

        if (msg->offset < msg->length) {
            if (used >= capacity) {
                break;
            }
            length = capacity - used - sizeof(LinkFragment);
            if (length <= 0) {
                break;
            }
            if ((s32)(msg->length - msg->offset) < length) {
                length = msg->length - msg->offset;
            }
            // Callers supply a word-aligned capacity. Padding counts towards used.
            aligned = (length + 3) & ~3;
            if (aligned > 0) {
                LinkFragment *header = (LinkFragment *)(buffer + used);

                header->tag = msg->tagLow | (msg->tagHigh << 11);
                header->offset = msg->offset;
                header->mask = overrideMask ? mask : msg->mask;
                header->length = length;
                header->flags = 0;
                if (msg->offset == 0) {
                    header->flags |= LINK_FRAGMENT_FIRST;
                }
                if (msg->offset + length >= msg->length) {
                    header->flags |= LINK_FRAGMENT_LAST;
                }
                used += sizeof(*header);
                MI_CpuCopy8(msg->data + msg->offset, buffer + used, length);
                used += length;
                if (length < aligned) {
                    s32 padding = aligned - length;

                    MI_CpuFill8(buffer + used, 0, padding);
                    used += padding;
                }
            }
            msg->offset += length;
            if (msg->offset < msg->length) {
                break;
            }
            LinkSendQueue_Notify(msg, LINK_SEND_PACKED);
            LinkSendQueue_Remove(queue, msg);
        }
        msg = newer;
    }
    return used;
}

void LinkSendQueue_DropUnsent(LinkSendQueue *queue)
{
    if (queue != NULL) {
        LinkSendMessage *msg = queue->newest;

        while (msg != NULL) {
            LinkSendMessage *older = msg->older;

            if ((msg->flags & LINK_SEND_DROPPABLE) && msg->offset == 0) {
                LinkSendQueue_Notify(msg, LINK_SEND_DROPPED);
                LinkSendQueue_Remove(queue, msg);
            }
            msg = older;
        }
    }
}

void LinkSendQueue_Clear(LinkSendQueue *queue)
{
    if (queue != NULL) {
        LinkSendMessage *msg = queue->newest;

        while (msg != NULL) {
            LinkSendMessage *older = msg->older;

            LinkSendQueue_Remove(queue, msg);
            msg = older;
        }
    }
}

BOOL LinkSendQueue_HasPending(LinkSendQueue *queue)
{
    if (queue == NULL) {
        return FALSE;
    }
    return queue->oldest != NULL;
}
