#ifndef OV003_DUEL_FIELD_TARGETS_H
#define OV003_DUEL_FIELD_TARGETS_H

#include "ov003/duel_last_turn.h"

s32 Duel_CheckSpellTrapDestructionTarget(const DuelEffectSource *source, s32 side, s32 slot);
s32 Duel_CheckSpellTrapReturnTarget(const DuelEffectSource *source, s32 side, s32 slot);
s32 Duel_CheckMajorRiotTarget(const DuelEffectSource *source, s32 side, s32 slot);

#endif // OV003_DUEL_FIELD_TARGETS_H
