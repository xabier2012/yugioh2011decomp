// Monster stat effects share the target filter and the protected slot command.
#pragma thumb on

#include "ov003/duel_effect_choice.h"

#include "card.h"
#include "functions.h"
#include "ov003/duel_field_value.h"

// Set to 2 to apply the selected Pyramid Energy bonus twice.
#define PYRAMID_ENERGY_BOOSTS 1
#if PYRAMID_ENERGY_BOOSTS < 1 || PYRAMID_ENERGY_BOOSTS > 2
#error PYRAMID_ENERGY_BOOSTS must be 1 or 2
#endif

// Zero expires at the end of the current turn. Each extra turn uses one
// countdown step in the high nibble of the slot effect command.
#define PYRAMID_ENERGY_EXTRA_TURNS 0
#if PYRAMID_ENERGY_EXTRA_TURNS < 0 || PYRAMID_ENERGY_EXTRA_TURNS > 15
#error PYRAMID_ENERGY_EXTRA_TURNS must be between 0 and 15
#endif

enum {
    CID_SPEED_LIMITER_REMOVAL = 0x0DE1,
    CID_LIMITER_REMOVAL = 0x1409,
    CID_BIG_MARCH_OF_ANIMALS = 0x1882,
    CID_HALF_OR_NOTHING = 0x1F7E,
    CID_HEDGE_GUARD = 0x1FE0,
    CID_RAGING_MAD_PLANTS = 0x212F,
    CID_GREAT_TORNADO = 0x2190,
    CID_INVERSE_UNIVERSE = 0x21F3,
    CID_CHAOS_KING_ARCHFIEND = 0x2270,
};

typedef struct {
    /* 0x00 */ u8 unk_00[0x10];
    /* 0x10 */ s32 attack;
    /* 0x14 */ s32 defense;
    /* 0x18 */ u8 unk_18[0x24 - 0x18];
} DuelMonsterStats;

s32 Duel_GetMonsterAttack(s32 side, s32 slot);
s32 Duel_CountFaceUpRace(s32 side, s32 race);
s32 Duel_CountGraveyardRace(s32 side, s32 race);
void Duel_GetMonsterStats(s32 side, s32 slot, DuelMonsterStats *stats);

s32 Duel_QueueMonsterStatEffects(DuelEffectSource *source)
{
    s32 side;
    s32 slot;

    for (side = 0; side < 2; side++) {
        for (slot = 0; slot <= 4; slot++) {
            s32 effect;
            s32 value;

            if (!Duel_CheckEffectTarget(source, side, slot)) {
                continue;
            }

            effect = 2;
            value = 0;
            switch (source->cid) {
            case CID_SPEED_LIMITER_REMOVAL:
            case CID_LIMITER_REMOVAL:
                value = Duel_GetMonsterAttack(side, slot) / 5;
                if (value >= 0xFFFF) {
                    value = 0xFFFF;
                }
                break;
            case CID_PYRAMID_ENERGY:
                effect |= PYRAMID_ENERGY_EXTRA_TURNS << 4;
                value = source->choices[0];
#if PYRAMID_ENERGY_BOOSTS == 2
                if (value == 1 || value == 2) {
                    Duel_TryQueueSlotEffect(source, side, slot, source->cid, effect, value);
                }
#endif
                break;
            case CID_BIG_MARCH_OF_ANIMALS:
                value = Duel_CountFaceUpRace(side, CARD_RACE_BEAST) * 200;
                break;
            case CID_HALF_OR_NOTHING:
            case CID_HEDGE_GUARD:
                value = Duel_GetMonsterAttack(side, slot) / 2;
                if (value >= 0xFFFF) {
                    value = 0xFFFF;
                }
                break;
            case CID_RAGING_MAD_PLANTS:
                value = Duel_CountGraveyardRace(side, CARD_RACE_PLANT) * 300;
                break;
            case CID_GREAT_TORNADO: {
                DuelMonsterStats stats;
                Duel_GetMonsterStats(side, slot, &stats);
                effect = 3;
                value = (stats.attack + 1) >> 1;
                if (value > 0xFFFF) {
                    value = 0xFFFF;
                }
                Duel_TryQueueSlotEffect(source, side, slot, source->cid, effect, value);
                value = (stats.defense + 1) >> 1;
                if (value > 0xFFFF) {
                    value = 0xFFFF;
                }
                break;
            }
            case CID_INVERSE_UNIVERSE:
                effect = 3;
                // fall through
            case CID_CHAOS_KING_ARCHFIEND: {
                DuelMonsterStats stats;
                Duel_GetMonsterStats(side, slot, &stats);
                value = stats.defense;
                if (value > 0xFFFF) {
                    value = 0xFFFF;
                }
                Duel_TryQueueSlotEffect(source, side, slot, source->cid, effect, value);
                value = stats.attack;
                if (value > 0xFFFF) {
                    value = 0xFFFF;
                }
                break;
            }
            }
            Duel_TryQueueSlotEffect(source, side, slot, source->cid, effect, value);
        }
    }

    if (source->cid == CID_RAGING_MAD_PLANTS) {
        Duel_QueuePlayerEffect(source->side, source->cid, 1, source->instance);
    }
    return 0;
}
