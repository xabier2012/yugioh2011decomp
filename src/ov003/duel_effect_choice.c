// Store the first five choices inline. Further choices use command 40.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "functions.h"

typedef struct {
    /* 0x00 */ u8 unk_00[0x58];
    /* 0x58 */ u32 unk_58;
} DuelChoiceState;

extern DuelChoiceState data_ov003_0229a9fc;

void Duel_AppendEffectChoice(DuelEffectSource *source, u16 choice)
{
    if (source->choiceCount < 5) {
        source->choices[source->choiceCount++] = choice;
        return;
    }
    if (source->choiceCount == 5) {
        source->choices[source->choiceCount] = data_ov003_0229a9fc.unk_58;
    }
    func_ov003_021c3bc8(40, 0xFFFF, choice, 0xFFFF);
    source->choiceCount++;
}
