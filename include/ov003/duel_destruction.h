#ifndef OV003_DUEL_DESTRUCTION_H
#define OV003_DUEL_DESTRUCTION_H

#include "ov003/duel_last_turn.h"

void Duel_DestroyFirstTarget(DuelEffectSource *source);
void Duel_DestroySelectedTargets(DuelEffectSource *source);
s32 Duel_ResolveSingleDestruction(DuelEffectSource *source, const void *context);
s32 Duel_ResolveMultipleDestruction(DuelEffectSource *source, const void *context);

#endif // OV003_DUEL_DESTRUCTION_H
