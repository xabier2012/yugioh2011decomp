#ifndef CARD_INFO_H
#define CARD_INFO_H

#include <g2d.h>

#include "types.h"

#define CARD_INFO_NO_MASK         (-1)
#define CARD_INFO_SLOT_COUNT      9
#define CARD_INFO_ANIMATION_COUNT 3

typedef struct {
    /* 0x00 */ BOOL useSprites;
    /* 0x04 */ BOOL drawAnimations;
    /* 0x08 */ NNSG2dOamManagerInstance *oamManager;
    /* 0x0C */ NNSG2dOamManagerInstance *animationManager;
} CardInfoSprites;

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

void CardInfo_DrawLinkIcon(void);
void CardInfo_SetDuelMode(s32 mode);
s32 CardInfo_GetSlot(s32 index);
void CardInfo_SetSlot(s32 index, s32 value);
void CardInfo_EnableSprites(NNSG2dOamManagerInstance *oamManager);
void CardInfo_FreeAnimations(void);

// Each bit selects the text tag for one marked part of the description.
void CardInfo_SetDescriptionMask(s32 mask);

#endif // CARD_INFO_H
