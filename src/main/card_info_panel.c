// Card information panel setup, page controls and link graphics.
#pragma thumb on

#include <gx.h>
#include <mi.h>

#include "card_info.h"
#include "display_target.h"
#include "functions.h"
#include "registers.h"
#include "variables.h"

#define VISIBLE_PLANES 0x1F00
#define BG_PRIORITY_AND_MOSAIC 0x43
#define BG_MAP_SIZE (32 * 32 * sizeof(u16))
#define VISIBLE_MAP_SIZE (32 * 24 * sizeof(u16))

// Each path ends at the next word boundary, including the final terminator.
static struct {
    char pageObj[28];
    char pageBg[24];
    char wifiObj[32];
    char wirelessObj[32];
    char wifiBg[28];
    char wirelessBg[28];
} sCardInfoGraphics = {
    "/Duel2D/page_LRobj.LZ5bg",
    "/Duel2D/page_lr.LZ5bg",
    "/Duel2D/wf_icons_obj16.LZ5bg",
    "/Duel2D/wl_icons_obj16.LZ5bg",
    "/Duel2D/wf_icons16.LZ5bg",
    "/Duel2D/wl_icons16.LZ5bg",
};

CardInfoPanel sCardInfoPanel;

CardInfoPanel *CardInfo_GetPanel(void)
{
    return &sCardInfoPanel;
}

void CardInfo_InitPanel(s32 layer, s32 secondLayer)
{
    sCardInfoDisplay.layer = layer;
    sCardInfoDisplay.secondLayer = secondLayer;
    sCardInfoPanel.displayMode = 0;
    sCardInfoPanel.refresh = TRUE;
    // The old pointers are discarded before disabling the panel can release them.
    MIi_CpuClear32(0, sCardInfoCellFiles, sizeof(sCardInfoCellFiles));
    MIi_CpuClear32(0, sCardInfoAnimFiles, sizeof(sCardInfoAnimFiles));
    CardInfo_SetEnabled(FALSE);
    sCardInfoPanel.cardId = CARD_INFO_NO_CARD;
    sCardInfoPanel.continueText = FALSE;
    sCardInfoPanel.textPhase = 0;
    sCardInfoPanel.page = 0;
    sCardInfoPanel.wrapPage = FALSE;
    sCardInfoPanel.width = Link_GetMode() ? 240 : 256;
    sCardInfoDescription.descriptionMask = CARD_INFO_NO_MASK;
    sCardInfoDescription.savedTextState = 0;
    sCardInfoSprites.useSprites = FALSE;
    sCardInfoDescription.unk_3C = -1;
}

BOOL CardInfo_HasCard(void)
{
    return sCardInfoPanel.hasCard;
}

BOOL CardInfo_IsEnabled(void)
{
    return sCardInfoPanel.enabled;
}

void CardInfo_SetEnabled(BOOL enabled)
{
    s32 i;
    u32 planes;

    if (!sCardInfoPanel.enabled && !enabled) {
        return;
    }
    sCardInfoPanel.enabled = enabled;
    if (CardInfo_IsSubBackground(sCardInfoDisplay.layer)) {
        planes = (REG_DB_DISPCNT & VISIBLE_PLANES) >> 8;
        planes &= ~(CardInfo_GetBackgroundMask(sCardInfoDisplay.layer) |
                    CardInfo_GetBackgroundMask(sCardInfoDisplay.secondLayer));
        REG_DB_DISPCNT = (REG_DB_DISPCNT & ~VISIBLE_PLANES) | (planes << 8);
    } else {
        planes = (REG_DISPCNT & VISIBLE_PLANES) >> 8;
        planes &= ~(CardInfo_GetBackgroundMask(sCardInfoDisplay.layer) |
                    CardInfo_GetBackgroundMask(sCardInfoDisplay.secondLayer));
        REG_DISPCNT = (REG_DISPCNT & ~VISIBLE_PLANES) | (planes << 8);
    }
    for (i = 0; i < CARD_INFO_ANIMATION_COUNT; i++) {
        CardInfo_FreeAnimation(i);
    }

    if (sCardInfoPanel.enabled) {
        sCardInfoPanel.unk_28 = -1;
        sCardInfoPanel.unk_2C = -1;
        if (sCardInfoSprites.useSprites) {
            GXS_SetGraphicsMode(0);
            CardInfo_SetSubBg2Control(0, 0, 18, 0);
            CardInfo_SetSubBg3Control(0, 1, 19, 6);
        }
        if (sCardInfoSprites.useSprites) {
            CardInfo_SetBackgroundScroll(sCardInfoDisplay.layer, -4, 0);
            MIi_CpuClearFast(0, Display_GetCharBase(sCardInfoDisplay.layer), 64);
            MIi_CpuClearFast(0, Display_GetScreenBase(sCardInfoDisplay.layer), BG_MAP_SIZE);
        } else {
            CardInfo_SetBackgroundScroll(sCardInfoDisplay.layer, 0, 0);
            MIi_CpuClearFast(0, Display_GetCharBase(sCardInfoDisplay.layer), 32);
            MIi_CpuClearFast(0, Display_GetScreenBase(sCardInfoDisplay.layer), VISIBLE_MAP_SIZE);
        }
        if (sCardInfoSprites.useSprites) {
            CardInfo_SetBackgroundScroll(sCardInfoDisplay.secondLayer, -3, -18);
            MIi_CpuClearFast(0x00400040, Display_GetScreenBase(sCardInfoDisplay.secondLayer),
                            BG_MAP_SIZE);
        } else {
            CardInfo_SetBackgroundScroll(sCardInfoDisplay.secondLayer, -4, 0);
            MIi_CpuClearFast(0, Display_GetScreenBase(sCardInfoDisplay.secondLayer), VISIBLE_MAP_SIZE);
        }
        if (CardInfo_IsSubBackground(sCardInfoDisplay.layer)) {
            GXS_LoadBGPltt(gTextGrayPalette, 0, sizeof(gTextGrayPalette));
        } else {
            GX_LoadBGPltt(gTextGrayPalette, 0, sizeof(gTextGrayPalette));
        }
        if (sCardInfoSprites.useSprites) {
            ScriptLoadTarget target;
            void *file = File_Load(sCardInfoGraphics.pageObj, 4, 0);

            Display_InitLoadTarget(&target);
            target.handle = file;
            target.layer = DISPLAY_SUB_OBJ;
            target.charOffset = 0x1300;
            target.paletteOffset = 0x1E0;
            Display_LoadGraphics(&target);
            File_Free(file);
        } else {
            ScriptLoadTarget target;
            void *file = File_Load(sCardInfoGraphics.pageBg, 4, 0);

            Display_InitLoadTarget(&target);
            target.handle = file;
            target.layer = sCardInfoDisplay.layer;
            target.screenDest = -1;
            target.charOffset = 0x55C0;
            target.paletteOffset = 0x1A0;
            Display_LoadGraphics(&target);
            File_Free(file);
        }
        sCardInfoPanel.cardId = CARD_INFO_NO_CARD;
        sCardInfoPanel.hasCard = sCardInfoPanel.cardId > 0;
        sCardInfoDescription.unk_3C = -1;
    }
}

#pragma optimize_for_size off
void CardInfo_SetSubBg2Control(u32 size, u32 color256, u32 screen, u32 character)
{
    REG_DB_BG2CNT = (REG_DB_BG2CNT & BG_PRIORITY_AND_MOSAIC) | (size << 14) |
                    (color256 << 7) | (screen << 8) | (character << 2);
}

void CardInfo_SetSubBg3Control(u32 size, u32 color256, u32 screen, u32 character)
{
    REG_DB_BG3CNT = (REG_DB_BG3CNT & BG_PRIORITY_AND_MOSAIC) | (size << 14) |
                    (color256 << 7) | (screen << 8) | (character << 2);
}
#pragma optimize_for_size reset

void CardInfo_LoadLinkIcons(void)
{
    if (sCardInfoSprites.useSprites) {
        if (Link_GetMode()) {
            ScriptLoadTarget target;
            const char *path = Link_GetMode() == 2
                ? sCardInfoGraphics.wifiObj : sCardInfoGraphics.wirelessObj;
            void *file = File_Load(path, 4, 0);

            Display_InitLoadTarget(&target);
            target.handle = file;
            target.layer = DISPLAY_SUB_OBJ;
            target.charOffset = 0;
            target.paletteOffset = 0x1A0;
            Display_LoadGraphics(&target);
            File_Free(file);
        }
    } else {
        if (Link_GetMode()) {
            ScriptLoadTarget target;
            const char *path = Link_GetMode() == 2
                ? sCardInfoGraphics.wifiBg : sCardInfoGraphics.wirelessBg;
            void *file = File_Load(path, 4, 0);

            Display_InitLoadTarget(&target);
            target.handle = file;
            target.layer = sCardInfoDisplay.layer;
            target.screenDest = -1;
            target.charOffset = 0x6100;
            target.paletteOffset = 0x1C0;
            Display_LoadGraphics(&target);
            File_Free(file);
        }
    }
}

void CardInfo_SetDisplayMode(s32 mode)
{
    sCardInfoPanel.displayMode = mode;
    sCardInfoPanel.refresh = TRUE;
}
