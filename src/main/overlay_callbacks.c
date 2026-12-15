// Overlay entry point, VBlank handlers and the scanline polling callback.
#pragma thumb on

#include "overlay.h"

#include "os.h"
#include "registers.h"
#include "variables.h"

void Overlay_SetCallback(OverlayCallback callback) {
    gGameState.callback = callback;
    gDuelSetup.overlayStage = 0;
    gDuelSetup.unk_068 = 0;
    gDuelSetup.unk_06C = 0;
    gDuelSetup.unk_070 = 0;
}

// The handler visits the slots in reverse order. Each write re-enables VBlank.
void Overlay_SetVBlankCallback(VBlankCallback callback) {
    OS_SetIrqMask(REG_IE & ~OS_IE_V_BLANK);
    gGameState.vblankCallbacks[0] = callback;
    OS_SetIrqMask(REG_IE | OS_IE_V_BLANK);
}

void Overlay_SetSecondVBlankCallback(VBlankCallback callback) {
    OS_SetIrqMask(REG_IE & ~OS_IE_V_BLANK);
    gGameState.vblankCallbacks[1] = callback;
    OS_SetIrqMask(REG_IE | OS_IE_V_BLANK);
}

void Overlay_SetThirdVBlankCallback(VBlankCallback callback) {
    OS_SetIrqMask(REG_IE & ~OS_IE_V_BLANK);
    gGameState.vblankCallbacks[2] = callback;
    OS_SetIrqMask(REG_IE | OS_IE_V_BLANK);
}

void Overlay_ClearVBlankCallback(void) {
    OS_SetIrqMask(REG_IE & ~OS_IE_V_BLANK);
    gGameState.vblankCallbacks[0] = NULL;
    OS_SetIrqMask(REG_IE | OS_IE_V_BLANK);
}

// The frame loop polls this slot on lines 191 through 199, outside the IRQ handler.
void Overlay_SetScanlineCallback(OverlayCallback callback) {
    OS_SetIrqMask(REG_IE & ~OS_IE_V_BLANK);
    gGameState.scanlineCallback = callback;
    OS_SetIrqMask(REG_IE | OS_IE_V_BLANK);
}
