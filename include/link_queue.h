#ifndef LINK_QUEUE_H
#define LINK_QUEUE_H

#include "types.h"

typedef void *(*LinkQueueAlloc)(u32 size, u32 alignment);
typedef void (*LinkQueueFree)(void *ptr);

typedef struct LinkReceiveHeader {
    /* 0x00 */ u8 peer;
    /* 0x01 */ u8 flags;
    /* 0x02 */ u16 length;
} LinkReceiveHeader;

typedef struct LinkReceiveQueue {
    /* 0x00 */ u32 read;
    /* 0x04 */ u32 write;
    /* 0x08 */ u32 capacity;
    /* 0x0C */ u8 *buffer;
    /* 0x10 */ LinkQueueAlloc alloc;
    /* 0x14 */ LinkQueueFree release;
} LinkReceiveQueue;

LinkReceiveQueue *LinkReceiveQueue_Get(void);
void LinkReceiveQueue_Init(LinkReceiveQueue *queue, LinkQueueAlloc alloc, LinkQueueFree release, u32 capacity);
void LinkReceiveQueue_Destroy(LinkReceiveQueue *queue);
void *LinkReceiveQueue_Peek(LinkReceiveQueue *queue, u32 *length);
LinkReceiveHeader *LinkReceiveQueue_ReadHeader(LinkReceiveQueue *queue);
void LinkReceiveQueue_Pop(LinkReceiveQueue *queue);
s32 LinkReceiveQueue_Push(LinkReceiveQueue *queue, u8 peer, const void *payload, u32 length);

#define LINK_SEND_BORROWED  1
#define LINK_SEND_DROPPABLE 2

#define LINK_SEND_PACKED  1
#define LINK_SEND_DROPPED 2

typedef void (*LinkSendCallback)(s32 result, u32 id, u16 tagLow, u16 tagHigh);

typedef struct LinkSendMessage {
    /* 0x00 */ struct LinkSendMessage *newer;
    /* 0x04 */ struct LinkSendMessage *older;
    /* 0x08 */ u32 id;
    /* 0x0C */ u16 tagLow;
    /* 0x0E */ u16 tagHigh;
    /* 0x10 */ u32 flags;
    /* 0x14 */ u8 mask;
    /* 0x18 */ u32 offset;
    /* 0x1C */ u32 length;
    /* 0x20 */ u8 *data;
    /* 0x24 */ LinkSendCallback callback;
} LinkSendMessage;

typedef struct LinkSendQueue {
    /* 0x00 */ u32 nextId;
    /* 0x04 */ u32 unk_04;
    /* 0x08 */ LinkSendMessage *newest;
    /* 0x0C */ LinkSendMessage *oldest;
    /* 0x10 */ LinkQueueAlloc alloc;
    /* 0x14 */ LinkQueueFree release;
} LinkSendQueue;

LinkSendQueue *LinkSendQueue_Get(void);
void LinkSendQueue_Remove(LinkSendQueue *queue, LinkSendMessage *msg);
void LinkSendQueue_Notify(LinkSendMessage *msg, s32 result);
void *LinkSendQueue_Alloc(LinkSendQueue *queue, u32 length);
void LinkSendQueue_Init(LinkSendQueue *queue, LinkQueueAlloc alloc, LinkQueueFree release);
void LinkSendQueue_Destroy(LinkSendQueue *queue);
u32 LinkSendQueue_Push(LinkSendQueue *queue, u16 tagLow, u16 tagHigh, u32 flags, u8 mask, u32 length, u8 *data, LinkSendCallback callback);
u32 LinkSendQueue_Pack(LinkSendQueue *queue, u8 *buffer, u32 capacity, BOOL overrideMask, u8 mask);
void LinkSendQueue_DropUnsent(LinkSendQueue *queue);
void LinkSendQueue_Clear(LinkSendQueue *queue);
BOOL LinkSendQueue_HasPending(LinkSendQueue *queue);

#endif // LINK_QUEUE_H
