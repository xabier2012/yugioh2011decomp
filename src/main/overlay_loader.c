// Overlay requests, file table initialization and shared path settings.
#pragma thumb on

#include "overlay.h"

#include "file.h"
#include "fs.h"
#include "mi.h"
#include "os.h"
#include "variables.h"

#define OVERLAY_DUEL_FIRST 2
#define OVERLAY_DUEL_SECOND 4

void Overlay_ConfigureHeap(BOOL reserveOverlays);
// Loads an ARM9 overlay through a separate file reader at 0x02036C3C.
BOOL func_02036d28(s32 id);

typedef struct {
    /* 0x00 */ s32 id;
    /* 0x04 */ BOOL noDma;
} OverlayEntry;

// The heap configuration also writes the word between the two marker pointers.
extern char sFileFrench[]; // "f"
extern char sFileSpanish[]; // "s"
extern char sFileJapanese[]; // "j"
extern char sFileGerman[]; // "g"
extern char sFileItalian[]; // "i"
extern char sFileMarker[]; // "#"
extern char sFileLanguageR[]; // "r"
extern char sFileKorean[]; // "k"
extern char sFileEnglish[]; // "e"

FileSettings gFileSettings = {
    sFileMarker, 2, sFileMarker,
    {sFileJapanese, sFileEnglish, sFileGerman, sFileFrench,
     sFileItalian, sFileSpanish, sFileKorean, sFileLanguageR}
};

// Indexed by the request, which can differ from the ID in the ROM.
OverlayEntry gOverlayEntries[] = {
    {2, FALSE}, {0, FALSE}, {3, FALSE}, {4, FALSE}, {5, FALSE},
    {7, FALSE}, {6, FALSE}, {1, FALSE}, {8, FALSE}, {9, FALSE},
    {10, FALSE}, {11, FALSE}, {12, FALSE}, {13, FALSE}, {14, FALSE},
    {15, FALSE}, {16, FALSE}, {17, FALSE}, {18, FALSE}, {19, FALSE},
    {20, FALSE}, {22, FALSE}, {21, FALSE}, {23, FALSE}, {24, FALSE},
    {25, FALSE}, {26, FALSE}, {27, FALSE}, {28, FALSE}, {29, FALSE},
    {30, FALSE}, {31, FALSE}, {32, FALSE}, {33, FALSE}, {34, FALSE},
    {35, FALSE}, {36, FALSE}, {37, FALSE}, {38, FALSE}, {39, FALSE},
    {40, FALSE}, {41, FALSE}, {42, FALSE}, {43, FALSE}, {44, FALSE},
    {45, FALSE}, {46, FALSE}, {47, FALSE}, {48, FALSE}, {49, FALSE},
};

static u8 sFileTableBuffer[0x2000];

void Overlay_Init(void) {
    OverlayState *state = &gOverlayState;

    MIi_CpuClear32(0, state, sizeof(*state));
    state->secondId = OVERLAY_NO_SECOND;
    state->firstId = -1;
    Overlay_ConfigureHeap(TRUE);
    OS_EnableIrqMask(OS_IE_FIFO_RECV);
    FS_LoadTable(sFileTableBuffer, FS_LoadTable(NULL, 0));
}

BOOL Overlay_LoadByIndex(s32 index) {
    FS_SetDefaultDMA(gOverlayEntries[index].noDma == TRUE ? FS_DMA_NOT_USE : 2);
    return func_02036d28(gOverlayEntries[index].id);
}

void Overlay_LoadRequested(void) {
    OverlayState *state = &gOverlayState;
    s32 oldFirst = state->firstId;
    s32 first = state->firstIndex;
    s32 oldSecond = state->secondId;
    s32 second = state->secondIndex;
    BOOL failed;

    // Keep the two default paths separate to match the original Thumb branches.
    if (first != OVERLAY_DUEL_FIRST) {
        Overlay_ConfigureHeap(TRUE);
    } else if (second == OVERLAY_DUEL_SECOND) {
        Overlay_ConfigureHeap(FALSE);
    } else {
        Overlay_ConfigureHeap(TRUE);
    }
    if (state->loaded) {
        FS_UnloadOverlay(FS_PROCESSOR_ARM9, oldFirst);
        if (oldSecond != OVERLAY_NO_SECOND) {
            FS_UnloadOverlay(FS_PROCESSOR_ARM9, oldSecond);
        }
        state->loaded = FALSE;
    }
    // Attempt both loads even when the first one fails.
    failed = !Overlay_LoadByIndex(first);
    if (second != OVERLAY_NO_SECOND) {
        failed |= !Overlay_LoadByIndex(second);
    }
    DC_StoreAll();
    if (!failed) {
        state->loaded = TRUE;
        state->firstId = gOverlayEntries[first].id;
        if (second != OVERLAY_NO_SECOND) {
            state->secondId = gOverlayEntries[second].id;
        } else {
            state->secondId = OVERLAY_NO_SECOND;
        }
    }
}

void Overlay_UnloadExtra(void) {
    s32 second = gOverlayState.extraSecondId;

    FS_UnloadOverlay(FS_PROCESSOR_ARM9, gOverlayState.extraFirstId);
    if (second != OVERLAY_NO_SECOND) {
        FS_UnloadOverlay(FS_PROCESSOR_ARM9, second);
    }
}

void Overlay_LoadExtra(s32 first, s32 second) {
    OverlayState *state = &gOverlayState;

    Overlay_LoadByIndex(first);
    if (second != OVERLAY_NO_SECOND) {
        Overlay_LoadByIndex(second);
    }
    DC_StoreAll();
    state->extraFirstId = gOverlayEntries[first].id;
    // A single load leaves the previous second ID intact.
    if (second != OVERLAY_NO_SECOND) {
        state->extraSecondId = gOverlayEntries[second].id;
    }
}
