#pragma thumb on

#include "link_assignment.h"

// The original reader does not clamp its copy to capacity. Callers must provide enough space.
s32 Link_ReadDataQueue(LinkMessageState *state, s32 local, s32 sender, u32 tag, void *dest, u32 capacity,
                       s32 queue);

s32 Link_ReceiveData(LinkMessageState *state, s32 local, s32 sender, u32 tag, void *dest, u32 capacity)
{
    s32 length = 0;
    s32 queue;

    for (queue = 0; queue <= LINK_PEER_COUNT - 1; queue++) {
        length = Link_ReadDataQueue(state, local, sender, tag, dest, capacity, queue);
        if (length != 0) {
            break;
        }
    }
    return length;
}
