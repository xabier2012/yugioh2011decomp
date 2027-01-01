#ifndef OV003_DUEL_CHOICE_EFFECT_H
#define OV003_DUEL_CHOICE_EFFECT_H

#include "ov003/duel_last_turn.h"

BOOL Duel_CheckFieldEffectSource(DuelEffectSource *source);
BOOL Duel_LacksSlotEffect0FB6(const DuelEffectSource *source);
BOOL Duel_QueueSlotMarker0FB6(DuelEffectSource *source);
BOOL Duel_QueueCheckedChoices(DuelEffectSource *source, s32 effect, s32 value);
void Duel_QueueAllFieldTargets(DuelEffectSource *source, s32 effect, s32 value);
BOOL Duel_QueueChoiceEffects(DuelEffectSource *source, s32 effect, s32 value, BOOL ignoreProtection);
s32 Duel_ResolveChoiceEffect(DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_CHOICE_EFFECT_H
