#ifndef OV005_DUEL_AI_SPEED_SPELL_H
#define OV005_DUEL_AI_SPEED_SPELL_H

#include "types.h"

BOOL DuelAI_HasSpeedSpellCounters(s32 side, s32 cid, s32 counters, s32 opponent);
BOOL DuelAI_GainEnablesSpeedSpell(s32 side, s32 cid, s32 counters, s32 gain, s32 opponent);

#endif // OV005_DUEL_AI_SPEED_SPELL_H
