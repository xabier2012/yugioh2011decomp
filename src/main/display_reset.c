// Reset the VRAM bank assignments, graphics modes and scroll offsets of both engines.
#pragma thumb on

#include "display_reset.h"

#include "gx.h"
#include "registers.h"

void Display_ResetBanksAndScroll(void) {
    GX_ResetBankForBG();
    GX_ResetBankForSubBG();
    GX_ResetBankForOBJ();
    GX_ResetBankForSubOBJ();
    GX_ResetBankForBGExtPltt();
    GX_ResetBankForOBJExtPltt();
    GX_ResetBankForSubBGExtPltt();
    GX_ResetBankForSubOBJExtPltt();
    GX_ResetBankForTex();
    GX_ResetBankForTexPltt();
    GX_ResetBankForClearImage();
    GX_SetGraphicsMode(1, 0, 0);
    GXS_SetGraphicsMode(0);

    REG_BG_SCROLL[0] = 0;
    REG_BG_SCROLL[1] = 0;
    REG_BG_SCROLL[2] = 0;
    REG_BG_SCROLL[3] = 0;
    REG_DB_BG_SCROLL[0] = 0;
    REG_DB_BG_SCROLL[1] = 0;
    REG_DB_BG_SCROLL[2] = 0;
    REG_DB_BG_SCROLL[3] = 0;
}
