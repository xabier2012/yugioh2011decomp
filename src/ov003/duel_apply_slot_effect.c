// Command 53 selects either a field slot or a card instance.
#pragma thumb on

#include "ov003/duel_field_value.h"

#include "ov003/duel_effect_choice.h"
#include "ov003/duel_field_resolver.h"

// By default DEF follows ATK. Override DEF to double only one option.
#define PYRAMID_ENERGY_BOOSTS 1
#define PYRAMID_ENERGY_DEF_BOOSTS PYRAMID_ENERGY_BOOSTS
#if PYRAMID_ENERGY_BOOSTS < 1 || PYRAMID_ENERGY_BOOSTS > 2
#error PYRAMID_ENERGY_BOOSTS must be 1 or 2
#endif

#if PYRAMID_ENERGY_DEF_BOOSTS < 1 || PYRAMID_ENERGY_DEF_BOOSTS > 2
#error PYRAMID_ENERGY_DEF_BOOSTS must be 1 or 2
#endif

#if PYRAMID_ENERGY_BOOSTS == 2 || PYRAMID_ENERGY_DEF_BOOSTS == 2
static BOOL HasRoomForPair(void)
{
    s32 freeCount = 0;
    s32 i;

    for (i = 1; i < DUEL_EFFECT_NODE_COUNT; i++) {
        if (!data_ov003_0229d33c[i].kind && ++freeCount == 2) {
            return TRUE;
        }
    }
    return FALSE;
}
#endif

void Duel_ApplySlotEffect(void)
{
    s32 side = (data_ov003_02299b60.command & DUEL_COMMAND_SIDE) ? 1 : 0;
    s32 slot = data_ov003_02299b60.argument & 0xFF;
    s32 effect = (data_ov003_02299b60.argument >> 8) & 0xFF;
    s32 source = data_ov003_02299b60.low & 0x7FFF;
    s32 value = data_ov003_02299b60.high;

    if (data_ov003_02299b60.low & 0x8000) {
        Duel_RegisterInstanceEffect(side + slot * 2, effect, source, value);
#if PYRAMID_ENERGY_BOOSTS == 2 || PYRAMID_ENERGY_DEF_BOOSTS == 2
    } else if (source == CID_PYRAMID_ENERGY && (effect & 0xF) == 2 &&
               ((value == 1 && PYRAMID_ENERGY_BOOSTS == 2) || (value == 2 && PYRAMID_ENERGY_DEF_BOOSTS == 2))) {
        // Check at dispatch so earlier commands cannot consume either node between the two registrations.
        if (HasRoomForPair()) {
            Duel_RegisterSlotEffect(side, slot, effect, source, value);
            Duel_RegisterSlotEffect(side, slot, effect, source, value);
        }
#endif
    } else {
        Duel_RegisterSlotEffect(side, slot, effect, source, value);
    }
    func_ov003_021a04dc();
    func_ov003_0219c99c(38, 0, 0, 0);
    data_ov003_0229a360.active = 0;
}
