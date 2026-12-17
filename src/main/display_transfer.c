#pragma thumb on

#include "display_target.h"
#include "display_transfer.h"
#include "file.h"
#include "gx.h"
#include "heap.h"
#include "mi.h"
#include "os.h"
#include "variables.h"

enum {
    TRANSFER_FILE,
    TRANSFER_TEXTURE_PALETTE,
    TRANSFER_TEXTURE,
    TRANSFER_OBJ_EXT_PALETTE,
    TRANSFER_BG_EXT_PALETTE
};

void Display_ReleaseTransfer(s32 i) {
    if (gDisplayTransfers[i].source != NULL) {
        switch (gDisplayTransfers[i].kind) {
        case TRANSFER_FILE:
            File_Free(gDisplayTransfers[i].source);
            break;
        case TRANSFER_TEXTURE:
            if (gDisplayTransfers[i].done != NULL) {
                File_Free(gDisplayTransfers[i].allocation);
            }
            break;
        case TRANSFER_OBJ_EXT_PALETTE:
        case TRANSFER_BG_EXT_PALETTE:
            if (gDisplayTransfers[i].allocation != NULL) {
                Heap_Free(gDisplayTransfers[i].allocation);
                gDisplayTransfers[i].allocation = NULL;
            }
            break;
        }
        gDisplayTransfers[i].source = NULL;
        gDisplayTransfers[i].unk_08 = 0;
    }
}

void Display_ClearTransfers(void) {
    s32 i;

    for (i = 0; i < DISPLAY_TRANSFER_COUNT; i++) {
        Display_ReleaseTransfer(i);
    }
    MIi_CpuClear32(0, gDisplayTransfers, sizeof(gDisplayTransfers));
}

s32 Display_FindFreeTransfer(void) {
    s32 i;

    for (i = 3; i <= DISPLAY_TRANSFER_COUNT - 1; i++) {
        if (gGameState.transfers[i].source == NULL) {
            return i;
        }
    }
    return -1;
}

void Display_QueueObjExtPalette(void *source, u32 offset, u32 size) {
    s32 i = Display_FindFreeTransfer();

    if (i == -1) {
        OS_Terminate();
    }
    gDisplayTransfers[i].kind = TRANSFER_OBJ_EXT_PALETTE;
    gDisplayTransfers[i].source = source;
    gDisplayTransfers[i].paletteOffset = offset;
    gDisplayTransfers[i].size = size;
    gDisplayTransfers[i].unk_08 = 0;
    gDisplayTransfers[i].allocation = NULL;
}

void Display_QueueOwnedObjExtPalette(void *source, u32 offset, u32 size, void *allocation) {
    s32 i = Display_FindFreeTransfer();

    if (i == -1) {
        OS_Terminate();
    }
    gDisplayTransfers[i].kind = TRANSFER_OBJ_EXT_PALETTE;
    gDisplayTransfers[i].source = source;
    gDisplayTransfers[i].paletteOffset = offset;
    gDisplayTransfers[i].size = size;
    gDisplayTransfers[i].unk_08 = 0;
    gDisplayTransfers[i].allocation = allocation;
}

void Display_QueueOwnedBgExtPalette(void *source, u32 offset, u32 size, void *allocation) {
    s32 i = Display_FindFreeTransfer();

    if (i == -1) {
        OS_Terminate();
    }
    gDisplayTransfers[i].kind = TRANSFER_BG_EXT_PALETTE;
    gDisplayTransfers[i].source = source;
    gDisplayTransfers[i].paletteOffset = offset;
    gDisplayTransfers[i].size = size;
    gDisplayTransfers[i].unk_08 = 0;
    gDisplayTransfers[i].allocation = allocation;
}

BOOL Display_RunNextTransfer(s32 *index, s32 *textureCount) {
    for (; *index < DISPLAY_TRANSFER_COUNT; (*index)++) {
        if (gGameState.transfers[*index].source == NULL) {
            continue;
        }
        switch (gGameState.transfers[*index].kind) {
        case TRANSFER_FILE:
            Display_LoadTexture(gGameState.transfers[*index].source, gDisplayTransfers[*index].textureOffset, gDisplayTransfers[*index].paletteOffset);
            File_Free(gDisplayTransfers[*index].source);
            gDisplayTransfers[*index].source = NULL;
            (*index)++;
            return TRUE;
        case TRANSFER_TEXTURE_PALETTE:
            GX_BeginLoadTexPltt();
            GX_LoadTexPltt(gDisplayTransfers[*index].source, gDisplayTransfers[*index].paletteOffset, gDisplayTransfers[*index].size);
            GX_EndLoadTexPltt();
            gDisplayTransfers[*index].source = NULL;
            (*index)++;
            return TRUE;
        case TRANSFER_TEXTURE:
            GX_BeginLoadTex();
            GX_LoadTex(gDisplayTransfers[*index].source, gDisplayTransfers[*index].textureOffset, gDisplayTransfers[*index].size);
            GX_EndLoadTex();
            if (gDisplayTransfers[*index].done != NULL) {
                File_Free(gDisplayTransfers[*index].allocation);
                *gDisplayTransfers[*index].done = TRUE;
            }
            gDisplayTransfers[*index].source = NULL;
            (*textureCount)++;
            (*index)++;
            return TRUE;
        // Palette transfers leave the cursor on the cleared slot.
        case TRANSFER_OBJ_EXT_PALETTE:
            GX_BeginLoadOBJExtPltt();
            GX_LoadOBJExtPltt(gDisplayTransfers[*index].source, gDisplayTransfers[*index].paletteOffset, gDisplayTransfers[*index].size);
            GX_EndLoadOBJExtPltt();
            if (gDisplayTransfers[*index].allocation != NULL) {
                Heap_Free(gDisplayTransfers[*index].allocation);
                gDisplayTransfers[*index].allocation = NULL;
            }
            gDisplayTransfers[*index].source = NULL;
            return TRUE;
        case TRANSFER_BG_EXT_PALETTE:
            GX_BeginLoadBGExtPltt();
            GX_LoadBGExtPltt(gDisplayTransfers[*index].source, gDisplayTransfers[*index].paletteOffset, gDisplayTransfers[*index].size);
            GX_EndLoadBGExtPltt();
            if (gDisplayTransfers[*index].allocation != NULL) {
                Heap_Free(gDisplayTransfers[*index].allocation);
                gDisplayTransfers[*index].allocation = NULL;
            }
            gDisplayTransfers[*index].source = NULL;
            return TRUE;
        }
    }
    return FALSE;
}
