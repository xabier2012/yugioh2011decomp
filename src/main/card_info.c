// Card information panel. The main draw loop and the animation loader still live
// in the preceding delinked code.
#pragma thumb on

#include "card_info.h"

#include <mi.h>

#define CARD_INFO_SLOT_COUNT 9
#define CARD_INFO_ANIMATION_COUNT 3
#define CARD_INFO_TEXT_START 1
#define CARD_INFO_TEXT_OFFSET 0x28A0
#define CARD_INFO_TEXT_SIZE 0x2140

#define LINK_ICON_X 240
#define LINK_ICON_TILES 4
#define LINK_ICON_BYTES (LINK_ICON_TILES * 32)
#define LINK_ICON_BG_TILE 0x308
#define LINK_ICON_BG_PALETTE 14
#define LINK_ICON_OBJ_PALETTE 13
#define OBJ_16X16 (1 << 30)
#define OBJ_MAPPING_UNIT 128
#define OBJ_MODE_WINDOW 2
#define BG_MAP_WIDTH 32

typedef struct {
    /* 0x00 */ BOOL useSprites;
    /* 0x04 */ BOOL drawAnimations;
    /* 0x08 */ NNSG2dOamManagerInstance *oamManager;
    /* 0x0C */ NNSG2dOamManagerInstance *animationManager;
} CardInfoSprites;

typedef struct {
    /* 0x00 */ u8 unk_00[0x1C];
    /* 0x1C */ s32 layer;
    /* 0x20 */ s32 secondLayer;
    /* 0x24 */ s32 unk_24[3];
    /* 0x30 */ s32 duelMode;
} CardInfoDisplay;

typedef struct {
    /* 0x00 */ u8 unk_00[0x18];
    /* 0x18 */ s32 textPhase;
    /* 0x1C */ BOOL continueText;
    /* 0x20 */ u8 unk_20[0x20];
} CardInfoPanel;

typedef struct {
    /* 0x00 */ u8 unk_00[0x34];
    /* 0x34 */ s32 descriptionMask;
    /* 0x38 */ s32 savedTextState;
    /* 0x3C */ s32 unk_3C;
} CardInfoDescription;

extern CardInfoSprites sCardInfoSprites;
extern CardInfoDisplay sCardInfoDisplay;
extern CardInfoPanel sCardInfoPanel;
extern CardInfoDescription sCardInfoDescription;
// The text renderer also accesses later words through this base.
extern s32 gTextState[];

s32 Link_GetMode(void);
s32 Link_GetLevel(void);
u16 *Display_GetScreenBase(s32 layer);
u8 *Display_GetCharBase(s32 layer);
void CardInfo_FreeAnimation(s32 index);
void CardInfo_InitObj(GXOamAttr *obj, s32 x, s32 y, s32 priority, s32 mode, s32 mosaic,
                      s32 effect, s32 shape, s32 colorMode, s32 tile, s32 palette, s32 affine);

static s32 sCardInfoSlots[CARD_INFO_SLOT_COUNT];

void CardInfo_DrawLinkIcon(void) {
    if (Link_GetMode()) {
        if (sCardInfoSprites.useSprites) {
            GXOamAttr obj;
            s32 level = Link_GetLevel();

            CardInfo_InitObj(&obj, LINK_ICON_X, 0, 0, 0, 0, 0, OBJ_16X16, 0,
                             level * LINK_ICON_BYTES / OBJ_MAPPING_UNIT, LINK_ICON_OBJ_PALETTE, 0);
            NNS_G2dEntryOamManagerOam(sCardInfoSprites.oamManager, &obj, 1);

            // Submit the same sprite again as an OBJ window.
            obj.attr01 = (obj.attr01 & ~(3 << 10)) | (OBJ_MODE_WINDOW << 10);
            obj.attr2 = (obj.attr2 & ~(15 << 12)) | (LINK_ICON_OBJ_PALETTE << 12);
            NNS_G2dEntryOamManagerOam(sCardInfoSprites.oamManager, &obj, 1);
        } else {
            u16 *map = Display_GetScreenBase(sCardInfoDisplay.layer) + LINK_ICON_X / 8;
            s32 tile = (LINK_ICON_BG_TILE + Link_GetLevel() * LINK_ICON_TILES)
                       | (LINK_ICON_BG_PALETTE << 12);

            map[0] = tile;
            map[1] = tile + 1;
            map[BG_MAP_WIDTH] = tile + 2;
            map[BG_MAP_WIDTH + 1] = tile + 3;
        }
    }
}

void CardInfo_SetDuelMode(s32 mode) {
    sCardInfoDisplay.duelMode = mode;
}

s32 CardInfo_GetSlot(s32 index) {
    return sCardInfoSlots[index];
}

void CardInfo_SetSlot(s32 index, s32 value) {
    sCardInfoSlots[index] = value;
}

void CardInfo_EnableSprites(NNSG2dOamManagerInstance *oamManager) {
    sCardInfoSprites.useSprites = TRUE;
    sCardInfoSprites.oamManager = oamManager;
}

void CardInfo_FreeAnimations(void) {
    s32 i;

    for (i = 0; i < CARD_INFO_ANIMATION_COUNT; i++) {
        CardInfo_FreeAnimation(i);
    }
    sCardInfoSprites.drawAnimations = FALSE;
}

void CardInfo_SetDescriptionMask(s32 mask) {
    // Only the transition from a mask to -1 restarts plain text.
    if (mask >= 0 || (sCardInfoDescription.descriptionMask >= 0 && mask == CARD_INFO_NO_MASK)) {
        if (sCardInfoSprites.useSprites) {
            MIi_CpuClearFast(0, Display_GetCharBase(sCardInfoDisplay.layer) + CARD_INFO_TEXT_OFFSET,
                             CARD_INFO_TEXT_SIZE);
        }
        sCardInfoPanel.continueText = FALSE;
        sCardInfoPanel.textPhase = CARD_INFO_TEXT_START;
        gTextState[0] = 0;
        sCardInfoDescription.savedTextState = 0;
    }
    sCardInfoDescription.descriptionMask = mask;
}
