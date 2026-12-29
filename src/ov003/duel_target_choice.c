// Store the location and instance of a target that need not be on the field.
#pragma thumb on

#include "ov003/duel_effect_choice.h"
#include "ov003/duel_card_registry.h"

typedef union {
    struct {
        u16 side : 1;
        u16 zone : 4;
        u16 instance : 9;
        u16 unk_14 : 2;
    };
    u16 value;
} DuelPackedTarget;

void Duel_AppendTargetChoice(DuelEffectSource *source, s32 side, s32 zone, s32 instance)
{
    DuelPackedTarget target;

    target.side = side;
    target.zone = zone;
    target.instance = instance;
    target.unk_14 = data_ov003_0229c33c[target.instance].unk_17;
    Duel_AppendEffectChoice(source, target.value);
}
