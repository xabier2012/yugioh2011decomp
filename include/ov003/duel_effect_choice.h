#ifndef OV003_DUEL_EFFECT_CHOICE_H
#define OV003_DUEL_EFFECT_CHOICE_H

#include "ov003/duel_last_turn.h"

void Duel_AppendEffectChoice(DuelEffectSource *source, u16 choice);
void Duel_RequestRace(s32 side, u16 cid, u16 arg);
BOOL Duel_SelectEffectRace(DuelEffectSource *source);

#endif // OV003_DUEL_EFFECT_CHOICE_H
