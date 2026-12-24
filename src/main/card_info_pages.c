// Card panel cursor, page controls and name layout. The card update remains delinked.
#pragma thumb on

#include <gx.h>

#include "card_info.h"
#include "registers.h"
#include "variables.h"

#define BG_PRIORITY_MASK 3
#define PAGE_CHANGE_CUE  99

// The draw loop and sound driver still use the original objects.
void CardInfo_BeginPage(BOOL continueText);
s32 func_02034b80(s32 cue, s32 channel, s32 arg2, s32 arg3);

// The duel display reads a stored zero back as the card back ID.
s32 CardInfo_GetCardId(void)
{
    s32 cid = sCardInfoPanel.cardId;
    if (cid == 0) {
        return CARD_INFO_BACK_ID;
    }
    return cid;
}

// Restore the sub BG layers only when leaving a nonzero ID.
void CardInfo_ResetCard(void)
{
    if (sCardInfoPanel.cardId != 0) {
        GXS_SetGraphicsMode(0);
        REG_DB_BG2CNT = REG_DB_BG2CNT & ~BG_PRIORITY_MASK;
        CardInfo_SetSubBg2Control(0, 0, 18, 0);
        REG_DB_BG3CNT = REG_DB_BG3CNT & ~BG_PRIORITY_MASK;
        CardInfo_SetSubBg3Control(0, 1, 19, 6);
        sCardInfoPanel.cardId = 0;
    }
}

void CardInfo_SetCursor(s32 side, s32 zone, s32 index)
{
    if (sCardInfoDisplay.cursorSide != side || sCardInfoDisplay.cursorZone != zone ||
        sCardInfoDisplay.cursorIndex != index) {
        sCardInfoDescription.savedTextState = 0;
        gTextState[0] = 0;
    }
    sCardInfoDisplay.cursorSide = side;
    sCardInfoDisplay.cursorZone = zone;
    sCardInfoDisplay.cursorIndex = index;
}

BOOL CardInfo_HasPagePrompt(void)
{
    return sCardInfoPanel.enabled && sCardInfoPanel.hasCard && sCardInfoPanel.continueText;
}

// The prompt can be enabled while the text renderer is still busy.
void CardInfo_AdvancePage(void)
{
    if (sCardInfoPanel.enabled && sCardInfoPanel.hasCard && sCardInfoPanel.continueText &&
        !sCardInfoPanel.textPhase) {
        sCardInfoPanel.page++;
        if (sCardInfoPanel.wrapPage) {
            sCardInfoPanel.page = 0;
        }
        CardInfo_BeginPage(TRUE);
        func_02034b80(PAGE_CHANGE_CUE, -1, 0, 1);
    }
}

// Overlay 3 checks the previous cursor before committing the new one.
void CardInfo_ResetPageForCursor(s32 side, s32 zone, s32 index)
{
    if (sCardInfoPanel.enabled && sCardInfoPanel.hasCard && sCardInfoPanel.continueText &&
        !sCardInfoPanel.textPhase && sCardInfoPanel.page != 0) {
        if (sCardInfoDisplay.cursorSide != side || sCardInfoDisplay.cursorZone != zone ||
            sCardInfoDisplay.cursorIndex != index) {
            sCardInfoPanel.page = 0;
            sCardInfoPanel.cardId = CARD_INFO_NO_CARD;
        }
    }
}

s32 CardInfo_GetPage(void)
{
    return sCardInfoPanel.page;
}

void CardInfo_SetNameWidth(s32 width)
{
    sCardInfoPanel.nameWidth = width;
}

void CardInfo_SetNamePalette(s32 palette)
{
    sCardInfoPanel.namePalette = palette;
}
