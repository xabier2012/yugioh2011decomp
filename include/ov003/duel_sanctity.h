#ifndef OV003_DUEL_SANCTITY_H
#define OV003_DUEL_SANCTITY_H

#include "ov003/duel_last_turn.h"

BOOL Duel_CanBanish(s32 side);
BOOL Duel_CheckBothHands(const DuelEffectSource *source, const void *context);
BOOL Duel_CheckDesignatorActivation(const DuelEffectSource *source, const void *context);
s32 Duel_CountOtherHandCards(const DuelEffectSource *source, s32 side);
s32 Duel_CountBanishableHandCards(const DuelEffectSource *source);
BOOL Duel_SkipsActivationCost(const DuelEffectSource *source);
BOOL Duel_CheckSanctityActivation(const DuelEffectSource *source, const void *context);
BOOL Duel_PaySanctityCost(const DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_SANCTITY_H
