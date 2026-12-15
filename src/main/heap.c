// Heap selection, allocation and cleanup during overlay transitions.
#pragma thumb on

#include "heap.h"

#include "fnd.h"
#include "os.h"
#include "variables.h"

// The three entry points before the heap selector return immediately in BYYP.
void func_02016444(void) {
}

void func_02016448(void) {
}

void func_0201644c(void) {
}

void Heap_SetCurrent(s32 heap) {
    gOverlayState.currentHeap = heap;
}

s32 Heap_GetCurrent(void) {
    return gOverlayState.currentHeap;
}

// Group 5 requests the secondary heap for one call. Even a fallback uses group zero.
void *Heap_Alloc(s32 size, s32 align, s32 group) {
    void **heap;
    u32 mask;
    void *block;
    BOOL resetHeap = FALSE;

    if (group == HEAP_GROUP_SECONDARY) {
        gOverlayState.currentHeap = 1;
        group = 0;
        resetHeap = TRUE;
    }
    if (gOverlayState.secondaryHeapEnabled && gOverlayState.currentHeap && gOverlayState.secondaryHeap != NULL) {
        heap = &gOverlayState.secondaryHeap;
    } else {
        heap = &gOverlayState.heap;
    }

    mask = OS_DisableInterrupts();
    NNS_FndSetGroupIDForExpHeap(*heap, group);
    block = NNS_FndAllocFromExpHeapEx(*heap, size, align);
    OS_RestoreInterrupts(mask);
    // The game counts the attempt even when the allocator returns NULL.
    gOverlayState.allocationCount++;
    if (resetHeap) {
        gOverlayState.currentHeap = 0;
    }
    return block;
}

// The selector may have changed since allocation. Check the address instead.
void Heap_Free(void *ptr) {
    void **heap;
    u32 mask;

    if (gOverlayState.secondaryHeapEnabled && gOverlayState.secondaryHeap != NULL &&
        gOverlayState.secondaryHeap <= ptr && ptr < ((NNSFndHeapHeader *)gOverlayState.secondaryHeap)->end) {
        heap = &gOverlayState.secondaryHeap;
    } else {
        heap = &gOverlayState.heap;
    }

    if (ptr != NULL) {
        gOverlayState.allocationCount--;
        mask = OS_DisableInterrupts();
        NNS_FndFreeToExpHeap(*heap, ptr);
        OS_RestoreInterrupts(mask);
    }
}

void Heap_FreeIfGroupMatches(void *block, void *heap, u32 group) {
    if (group == NNS_FndGetGroupIDForMBlockExpHeap(block)) {
        gOverlayState.allocationCount--;
        NNS_FndFreeToExpHeap(heap, block);
    }
}

void Heap_FreeGroup(u32 group) {
    u32 mask = OS_DisableInterrupts();

    NNS_FndVisitAllocatedForExpHeap(gOverlayState.heap, Heap_FreeIfGroupMatches, group);
    OS_RestoreInterrupts(mask);
}

void Heap_FreeTransitionGroups(void) {
    s32 group;
    u32 mask = OS_DisableInterrupts();

    for (group = 0; group < HEAP_TRANSITION_GROUP_COUNT; group++) {
        NNS_FndVisitAllocatedForExpHeap(gOverlayState.heap, Heap_FreeIfGroupMatches, group);
    }
    OS_RestoreInterrupts(mask);
}
