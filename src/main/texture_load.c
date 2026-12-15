#pragma thumb on

#include "gx.h"
#include "registers.h"
#include "save.h"
#include "variables.h"

extern void func_020176f0(void);
extern void func_02052f50(void);

// Both callers account for elapsed frames outside the transfer window.
#define SYNC_TRANSFER()                                                    \
    do {                                                                   \
        s32 line = REG_VCOUNT;                                             \
        if (line < 192 || line > 204) {                                    \
            func_020176f0();                                               \
            func_02052f50();                                               \
            SAVE_PROFILE->frames += gGameState.pendingFrames;              \
            gGameState.unk_14 = 0;                                         \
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
