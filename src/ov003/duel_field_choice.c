// Store a field choice inline or send its instance in an overflow command.
#pragma thumb on

#include "ov003/duel_effect_choice.h"
#include "ov003/duel_card_registry.h"
#include "ov003/duel_field_value.h"

#include "functions.h"
#include "variables.h"

#define FIELD(s, z) gDuelState.players[(s) & 1].field[z]

void Duel_AppendFieldChoice(DuelEffectSource *source, s32 side, s32 slot)
{
    source->hasFieldChoice = TRUE;
    if (source->choiceCount < 5) {
        DuelPackedTarget target;

        target.side = side;
        target.zone = slot;
        target.instance = FIELD(side, slot).instanceLow + (FIELD(side, slot).instanceHigh << 1);
        target.unk_14 = data_ov003_0229c33c[target.instance].unk_17;
        source->choices[source->choiceCount++] = target.value;
        return;
    }
    if (source->choiceCount == 5) {
        source->choices[source->choiceCount] = data_ov003_0229a9fc.unk_58;
    }
    func_ov003_021c3bc8(40 | (side ? DUEL_COMMAND_SIDE : 0), slot,
                        FIELD(side, slot).instanceLow + (FIELD(side, slot).instanceHigh << 1), 0xFFFF);
    source->choiceCount++;
}
