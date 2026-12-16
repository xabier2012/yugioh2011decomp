// Select the main heap boundary before loading a new pair of overlays.
#pragma thumb on

#include "overlay.h"

#include "file.h"
#include "fnd.h"
#include "fs.h"
#include "functions.h"
#include "os.h"
#include "variables.h"

#define RESERVED_OVERLAY_ID 41
#define SPECIAL_REQUEST_COUNT 5

typedef struct {
    /* 0x00 */ s32 index;
    /* 0x04 */ s32 duplicate;
} OverlayHeapRequest;

// The loop ignores the last pair and reads only the first word of each pair.
static const OverlayHeapRequest sOverlayHeapRequests[] = {
    {31, 31}, {29, 29}, {32, 32}, {34, 34}, {30, 30}, {20, 20},
};

OverlayContext gOverlayContext[1];

s32 Overlay_Install41Callbacks(void);
void Overlay_Clear41Callbacks(void);

void Overlay_ConfigureHeap(BOOL reserveOverlays) {
    s32 first = gOverlayState.firstIndex;
    u32 start = 0;
    u32 extra = 0;
    BOOL special = FALSE;
    s32 id = 0;
    u32 i;
    s32 second = gOverlayState.secondIndex;

    for (i = 0; i < SPECIAL_REQUEST_COUNT; i++) {
        if (first == sOverlayHeapRequests[i].index || second == sOverlayHeapRequests[i].index) {
            special = TRUE;
            id = sOverlayHeapRequests[i].index;
            break;
        }
    }

    if (special == TRUE || (special == FALSE && !reserveOverlays && gOverlayState.overlay41Active == TRUE)) {
        Overlay_Clear41Callbacks();
        FS_UnloadOverlay(FS_PROCESSOR_ARM9, RESERVED_OVERLAY_ID);
        gOverlayState.overlay41Active = FALSE;
    }

    if (special) {
        FSOverlayInfo info;

        FS_LoadOverlayInfo(&info, FS_PROCESSOR_ARM9, id);
        start = info.bss + (info.address + info.size);
        if (id == 31) {
            // The second query leaves the boundary at the end of overlay 31.
            FS_LoadOverlayInfo(&info, FS_PROCESSOR_ARM9, 47);
        }
        extra = 0;
        gFileSettings.heapMode = TRUE;
    } else if (gFileSettings.heapMode || gOverlayState.reserveOverlays != reserveOverlays) {
        FSOverlayInfo normal;

        start = 0;
        FS_LoadOverlayInfo(&normal, FS_PROCESSOR_ARM9, (s32)OVERLAY_49_ID);
        if (reserveOverlays) {
            start = normal.bss + (normal.address + normal.size);
        } else {
            start = (u32)OS_GetArenaLo(0);
        }
        gFileSettings.heapMode = FALSE;
    }

    gOverlayState.reserveOverlays = reserveOverlays;
    if (start) {
        u32 end;
        void **handle = &gOverlayState.heap;

        if (gOverlayState.heap) {
            NNS_FndDestroyExpHeap(gOverlayState.heap);
        }
        end = (u32)OS_GetArenaHi(0);
        *handle = NNS_FndCreateExpHeapEx((void *)start, (end & ~3) - ((start + 3) & ~3) - extra, 0);
        gOverlayContext->heap = gOverlayState.heap;
        if (!special && reserveOverlays == TRUE && !gOverlayState.overlay41Active) {
            func_02036d28(RESERVED_OVERLAY_ID);
            gOverlayState.overlay41Active = TRUE;
            Overlay_Install41Callbacks();
        }
    }
}
