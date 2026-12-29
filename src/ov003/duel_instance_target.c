// Append a target and notify the duel controller.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

void Duel_AppendInstanceTarget(DuelEffectSource *source, s32 side, s32 zone, s32 instance)
{
    if (source->targetCount < 5) {
        Duel_AppendTargetChoice(source, side, zone, instance);
    } else {
        // The sixth slot holds the start of the shared overflow buffer.
        if (source->targetCount == 5) {
            source->choices[source->targetCount] = data_ov003_0229a9fc.unk_58;
        }
        source->choiceCount++;
    }
    Duel_QueueInstanceTarget(side, zone, instance, source->targetCount);
    source->targetCount++;
}
