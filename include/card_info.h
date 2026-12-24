#ifndef CARD_INFO_H
#define CARD_INFO_H

#include <g2d.h>

#include "types.h"

#define CARD_INFO_NO_CARD         (-1)
#define CARD_INFO_BACK_ID         1
#define CARD_INFO_NO_MASK         (-1)
#define CARD_INFO_SLOT_COUNT      9
#define CARD_INFO_ANIMATION_COUNT 3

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
    /* 0x24 */ s32 cursorSide;
    /* 0x28 */ s32 cursorZone;
    /* 0x2C */ s32 cursorIndex;
    /* 0x30 */ s32 duelMode;
} CardInfoDisplay;

typedef struct {
    /* 0x00 */ BOOL enabled;
    /* 0x04 */ s32 cardId;
    /* 0x08 */ s32 nameWidth;
    /* 0x0C */ s32 width;
    /* 0x10 */ s32 unk_10;
    /* 0x14 */ s32 namePalette;
    /* 0x18 */ s32 textPhase;
    /* 0x1C */ BOOL continueText;
    /* 0x20 */ s32 page;
    /* 0x24 */ BOOL wrapPage;
    /* 0x28 */ s32 unk_28;
    /* 0x2C */ s32 unk_2C;
    /* 0x30 */ s32 unk_30;
    /* 0x34 */ BOOL hasCard;
    /* 0x38 */ s32 displayMode;
    /* 0x3C */ BOOL refresh;
} CardInfoPanel;

typedef struct {
    /* 0x00 */ u8 unk_00[0x34];
    /* 0x34 */ s32 descriptionMask;
    /* 0x38 */ s32 savedTextState;
    /* 0x3C */ s32 unk_3C;
} CardInfoDescription;

extern CardInfoDisplay sCardInfoDisplay;
extern CardInfoPanel sCardInfoPanel;
extern CardInfoDescription sCardInfoDescription;
extern void *sCardInfoCellFiles[CARD_INFO_ANIMATION_COUNT];
extern void *sCardInfoAnimFiles[CARD_INFO_ANIMATION_COUNT];

extern CardInfoSprites sCardInfoSprites;
extern s32 sCardInfoSlots[CARD_INFO_SLOT_COUNT];
extern const s32 sCardInfoTextureWidths[3][4];
extern const s32 sCardInfoTextureHeights[3][4];
extern s32 sCardInfoTextureSizes[8];

void CardInfo_FreeQueuedFile(void *data);
void CardInfo_SetTexCoord(fx32 s, fx32 t);
void CardInfo_LoadAnimation(s32 index, const char *path, u32 texture, u32 palette, s32 sequence);
void CardInfo_DrawAnimation(s32 index);
void CardInfo_FreeAnimation(s32 index);
void CardInfo_SetAnimationPosition(s32 index, s32 x, s32 y);

BOOL CardInfo_IsSubBackground(s32 layer);
u32 CardInfo_GetBackgroundMask(s32 layer);
void CardInfo_SetBackgroundScroll(s32 layer, s32 x, s32 y);

CardInfoPanel *CardInfo_GetPanel(void);
void CardInfo_InitPanel(s32 layer, s32 secondLayer);
BOOL CardInfo_HasCard(void);
BOOL CardInfo_IsEnabled(void);
void CardInfo_SetEnabled(BOOL enabled);
void CardInfo_SetSubBg2Control(u32 size, u32 color256, u32 screen, u32 character);
void CardInfo_SetSubBg3Control(u32 size, u32 color256, u32 screen, u32 character);
void CardInfo_LoadLinkIcons(void);
void CardInfo_SetDisplayMode(s32 mode);

s32 CardInfo_GetCardId(void);
void CardInfo_ResetCard(void);
void CardInfo_SetCursor(s32 side, s32 zone, s32 index);
BOOL CardInfo_HasPagePrompt(void);
void CardInfo_AdvancePage(void);
void CardInfo_ResetPageForCursor(s32 side, s32 zone, s32 index);
s32 CardInfo_GetPage(void);
void CardInfo_SetNameWidth(s32 width);
void CardInfo_SetNamePalette(s32 palette);

void CardInfo_DrawLinkIcon(void);
void CardInfo_SetDuelMode(s32 mode);
s32 CardInfo_GetSlot(s32 index);
void CardInfo_SetSlot(s32 index, s32 value);
void CardInfo_EnableSprites(NNSG2dOamManagerInstance *oamManager);
void CardInfo_FreeAnimations(void);

// Each bit selects the text tag for one marked part of the description.
void CardInfo_SetDescriptionMask(s32 mask);

#endif // CARD_INFO_H
