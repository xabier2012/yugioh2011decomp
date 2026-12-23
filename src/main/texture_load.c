// Synchronize texture uploads with the display transfer window.
#pragma thumb on

#include "gx.h"
#include "os.h"
#include "registers.h"
#include "save.h"
#include "sound.h"
#include "variables.h"

// Both callers account for elapsed frames outside the transfer window.
#define SYNC_TRANSFER()                                                    \
    do {                                                                   \
        s32 line = REG_VCOUNT;                                             \
        if (line < 192 || line > 204) {                                    \
            Sound_Update();                                                \
            OS_WaitVBlankIntr();                                           \
            SAVE_PROFILE->frames += gGameState.pendingFrames;              \
            gGameState.frameFlags = 0;                                     \
            gGameState.unk_2C = gGameState.pendingFrames - 1;              \
            gGameState.pendingFrames = 0;                                  \
            gGameState.unk_38++;                                           \
        }                                                                  \
    } while (0)

void Display_BeginTextureLoad(void) {
    SYNC_TRANSFER();
    GX_BeginLoadTex();
}

void Display_BeginTexturePaletteLoad(void) {
    SYNC_TRANSFER();
    GX_BeginLoadTexPltt();
}
