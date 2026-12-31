#ifndef OV003_DUEL_HAND_VISIBILITY_H
#define OV003_DUEL_HAND_VISIBILITY_H

#include "types.h"

BOOL Duel_IsHandRevealed(s32 side);
BOOL Duel_IsHandCardRevealed(s32 side, u32 index);
BOOL Duel_ShouldRevealHand(s32 side);
BOOL Duel_QueueHandVisibility(s32 side, BOOL visible);
void Duel_QueueHandShuffle(s32 side);
BOOL Duel_UpdateHandVisibility(void);

#endif // OV003_DUEL_HAND_VISIBILITY_H
