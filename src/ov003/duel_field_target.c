// Record a field target before queuing any reaction to the source.
#pragma thumb on

#include "ov003/duel_effect_choice.h"
#include "ov003/duel_field_order.h"
#include "ov003/duel_field_value.h"

#include "variables.h"

#define SPIRIT_REAPER           0x1596
#define REAPER_ON_THE_NIGHTMARE 0x1598
#define REPTILIANNE_SERVANT     0x21B2
#define FIELD(s, z) gDuelState.players[(s) & 1].field[z]

void Duel_AppendFieldTarget(DuelEffectSource *source, s32 side, s32 slot)
{
    if (source->targetCount < 5) {
        source->choiceCount = source->targetCount;
        Duel_AppendFieldChoice(source, side, slot);
    } else {
        if (source->targetCount == 5) {
            source->choices[source->targetCount] = data_ov003_0229a9fc.unk_58;
        }
        source->choiceCount++;
    }
    Duel_QueueInstanceTarget(side, slot, FIELD(side, slot).instanceLow + (FIELD(side, slot).instanceHigh << 1),
                             source->targetCount);
    source->targetCount++;

    if (FIELD(side, slot).position && slot <= 4) {
        // All three reactions use Spirit Reaper's key and the source instance.
        switch (Duel_GetFieldCid(side, slot)) {
        case SPIRIT_REAPER:
        case REAPER_ON_THE_NIGHTMARE:
            Duel_QueueSlotEffect(side, slot, SPIRIT_REAPER, 2, source->instance);
            break;
        case REPTILIANNE_SERVANT:
            if (!Duel_IsMonsterEffectSource(source)) {
                Duel_QueueSlotEffect(side, slot, SPIRIT_REAPER, 2, source->instance);
            }
            break;
        }
    }
}
