#ifndef OV003_DUEL_GEMINI_SUMMON_H
#define OV003_DUEL_GEMINI_SUMMON_H

#include "types.h"

s32 Duel_CountRemainingNormalSummons(s32 side);
BOOL Duel_CheckGeminiSummonZone(s32 side, s32 zone);
BOOL Duel_CanGeminiSummon(s32 side, s32 zone);

#endif // OV003_DUEL_GEMINI_SUMMON_H
