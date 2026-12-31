#ifndef OV003_DUEL_SANCTITY_H
#define OV003_DUEL_SANCTITY_H

#include "ov003/duel_last_turn.h"

// Card of Sanctity checks the deck before paying and refills the hand afterwards.
#define SANCTITY_MIN_DECK 2
#define SANCTITY_HAND_SIZE 2

#if SANCTITY_HAND_SIZE < 1 || SANCTITY_HAND_SIZE > 2
#error "Choose a Card of Sanctity hand size of 1 or 2"
#endif
#if SANCTITY_MIN_DECK < SANCTITY_HAND_SIZE || SANCTITY_MIN_DECK > 60
#error "Choose a deck minimum between the refill size and 60"
#endif

BOOL Duel_CanBanish(s32 side);
BOOL Duel_CheckBothHands(const DuelEffectSource *source, const void *context);
BOOL Duel_CheckDesignatorActivation(const DuelEffectSource *source, const void *context);
s32 Duel_CountOtherHandCards(const DuelEffectSource *source, s32 side);
s32 Duel_CountBanishableHandCards(const DuelEffectSource *source);
BOOL Duel_SkipsActivationCost(const DuelEffectSource *source);
BOOL Duel_CheckSanctityActivation(const DuelEffectSource *source, const void *context);
BOOL Duel_PaySanctityCost(const DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_SANCTITY_H
