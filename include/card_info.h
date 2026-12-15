#ifndef CARD_INFO_H
#define CARD_INFO_H

#include "types.h"

#include <g2d.h>

#define CARD_INFO_NO_MASK (-1)

void CardInfo_DrawLinkIcon(void);
void CardInfo_SetDuelMode(s32 mode);
s32 CardInfo_GetSlot(s32 index);
void CardInfo_SetSlot(s32 index, s32 value);
void CardInfo_EnableSprites(NNSG2dOamManagerInstance *oamManager);
void CardInfo_FreeAnimations(void);

// Each bit selects the text tag for one marked part of the description.
void CardInfo_SetDescriptionMask(s32 mask);

#endif // CARD_INFO_H
