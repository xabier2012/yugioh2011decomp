// Shared link receive queue. A zero-length header with flag 1 wraps the reader.
#pragma thumb on

#include "link_queue.h"
#include "mi.h"
#include "os.h"

#define LINK_QUEUE_WRAP 1

static LinkReceiveQueue *sLinkReceiveQueue;

LinkReceiveQueue *LinkReceiveQueue_Get(void)
{
    u32 irq = OS_DisableInterrupts();
    LinkReceiveQueue *queue = sLinkReceiveQueue;

    OS_RestoreInterrupts(irq);
    return queue;
}

static inline void LinkReceiveQueue_Set(LinkReceiveQueue *queue)
{
    u32 irq = OS_DisableInterrupts();

    sLinkReceiveQueue = queue;
    OS_RestoreInterrupts(irq);
}

void LinkReceiveQueue_Init(LinkReceiveQueue *queue, LinkQueueAlloc alloc, LinkQueueFree release, u32 capacity)
{
    if (queue == NULL) {
        queue = alloc(sizeof(*queue), 4);
        if (queue == NULL) {
            return;
        }
        MI_CpuFill8(queue, 0, sizeof(*queue));
    }
    LinkReceiveQueue_Set(queue);
    queue->alloc = alloc;
    queue->release = release;
    queue->capacity = capacity;
    queue->buffer = alloc(capacity, 32);
    MI_CpuFill8(queue->buffer, 0, queue->capacity);
}

void LinkReceiveQueue_Destroy(LinkReceiveQueue *queue)
{
    u32 irq = OS_DisableInterrupts();

    if (queue != NULL) {
        LinkQueueFree release = queue->release;

        if (queue->buffer != NULL) {
            release(queue->buffer);
        }
        release(queue);
    }
    LinkReceiveQueue_Set(NULL);
    OS_RestoreInterrupts(irq);
}

void *LinkReceiveQueue_Peek(LinkReceiveQueue *queue, u32 *length)
{
    u32 irq;
    LinkReceiveHeader *header;
    void *payload;

    if (queue == NULL) {
        return NULL;
    }
    irq = OS_DisableInterrupts();
    if (queue->read == queue->write) {
        payload = NULL;
    } else {
        header = LinkReceiveQueue_ReadHeader(queue);
        if (header->flags == LINK_QUEUE_WRAP) {
            queue->read = 0;
            if (queue->read == queue->write) {
                payload = NULL;
                goto done;
            }
            header = LinkReceiveQueue_ReadHeader(queue);
        }
        *length = header->length;
        payload = header + 1;
    }
done:
    OS_RestoreInterrupts(irq);
    return payload;
}

__declspec(noinline) LinkReceiveHeader *LinkReceiveQueue_ReadHeader(LinkReceiveQueue *queue)
{
    return (LinkReceiveHeader *)(queue->buffer + queue->read);
}

static inline u32 LinkReceiveQueue_RecordSize(u32 length)
{
    return sizeof(LinkReceiveHeader) + ((length + 3) & ~3u);
}

void LinkReceiveQueue_Pop(LinkReceiveQueue *queue)
{
    if (queue != NULL) {
        u32 irq = OS_DisableInterrupts();

        if (queue->read != queue->write) {
            LinkReceiveHeader *header = LinkReceiveQueue_ReadHeader(queue);
            u32 next = queue->read + LinkReceiveQueue_RecordSize(header->length);

            if (next == queue->capacity) {
                next = 0;
            } else if (next > queue->capacity) {
                next = 0;
            }
            queue->read = next;
        }
        OS_RestoreInterrupts(irq);
    }
}

s32 LinkReceiveQueue_Push(LinkReceiveQueue *queue, u8 peer, const void *payload, u32 length)
{
    u32 size, irq, offset, next;
    LinkReceiveHeader *header;
    s32 result;

    if (queue == NULL) {
        return -1;
    }
    if (payload == NULL) {
        return 0;
    }
    size = LinkReceiveQueue_RecordSize(length);
    if (2 * size > queue->capacity) {
        return -1;
    }
    irq = OS_DisableInterrupts();
    result = 0;
    offset = queue->write;
    if (offset + size > queue->capacity) {
        if (offset + sizeof(*header) <= queue->capacity) {
            header = (LinkReceiveHeader *)(queue->buffer + offset);
            header->peer = 0;
            header->flags = LINK_QUEUE_WRAP;
            header->length = 0;
        }
        offset = 0;
        if (size >= queue->read) {
            result = -1;
            goto done;
        }
    }
    next = offset + size;
    if (offset < queue->read && next >= queue->read) {
        result = -1;
        goto done;
    }
    header = (LinkReceiveHeader *)(queue->buffer + offset);
    header->peer = peer;
    header->flags = 0;
    header->length = length;
    MI_CpuCopy8(payload, header + 1, length);
    queue->write = next;
    // An exact fit wraps even when read is zero. Equal cursors then look empty.
    if (next == queue->capacity) {
        queue->write = 0;
    }
done:
    OS_RestoreInterrupts(irq);
    return result;
}
