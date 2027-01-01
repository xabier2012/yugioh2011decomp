// Command 60 has already copied the slot when it filters effects.
#pragma thumb on

#include "ov003/duel_move_effects.h"

#include "ov003/duel_effect_choice.h"

#define PYRAMID_ENERGY_KEEP_ON_MOVE 0

#if PYRAMID_ENERGY_KEEP_ON_MOVE != 0 && PYRAMID_ENERGY_KEEP_ON_MOVE != 1
#error PYRAMID_ENERGY_KEEP_ON_MOVE must be 0 or 1
#endif

// Effect keys can overlap card IDs. The 0x164F key has no BYYP card record.
enum {
    EFFECT_KEY_TIME_WIZARD = 0x0FB6,
    EFFECT_KEY_GUARDIAN_164F = 0x164F,
    EFFECT_KEY_SPELL_RECLAMATION = 0x1C40,
    EFFECT_KEY_QUILLBOLT_HEDGEHOG = 0x1E15,
    EFFECT_KEY_ASSAULT_REVIVAL = 0x1F70,
    EFFECT_KEY_ECCENTRIC_BOY = 0x2184,
    CID_DRAGUNITY_PHALANX = 0x20C8
};

void Duel_FilterMovedEffects(DuelFieldSlot *slot)
{
    s32 index, next;

    for (index = slot->effectHead; index; index = next) {
        DuelEffectNode *node = &data_ov003_0229d33c[index];
        next = node->next;

        if (node->kind < DUEL_EFFECT_KIND_LIMIT) {
            switch (node->source) {
            case EFFECT_KEY_TIME_WIZARD:
                if (slot->cid == CID_DRAGUNITY_PHALANX) {
                    continue;
                }
                break;
            case EFFECT_KEY_GUARDIAN_164F:
            case EFFECT_KEY_SPELL_RECLAMATION:
            case EFFECT_KEY_QUILLBOLT_HEDGEHOG:
            case EFFECT_KEY_ASSAULT_REVIVAL:
            case EFFECT_KEY_ECCENTRIC_BOY:
                continue;
#if PYRAMID_ENERGY_KEEP_ON_MOVE
            case CID_PYRAMID_ENERGY:
                if (node->kind == 2 && (node->value == 1 || node->value == 2)) {
                    continue;
                }
                break;
#endif
            }
        }
        Duel_RemoveEffectNode(index, FALSE);
    }
}
