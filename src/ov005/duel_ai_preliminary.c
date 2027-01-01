// Card-specific choices before the declaration table.
#pragma thumb on

#include "ov005/duel_ai_effect.h"

#include "card.h"
#include "functions.h"
#include "ov003/duel_field_resolver.h"
#include "ov005/duel_ai_battle.h"
#include "ov005/duel_ai_rules.h"
#include "ov005/duel_ai_target.h"
#include "variables.h"

// Prefer the second option only for the ordinary two-choice request.
#define DUEL_AI_PYRAMID_SECOND FALSE

enum {
    CID_MOOYAN_CURRY = 0x10F8,
    CID_7_COMPLETED = 0x12C6,
    CID_DON_ZALOOG = 0x1532,
    CID_SPELL_SHIELD_TYPE_8 = 0x15F1,
    CID_NECKLACE_OF_COMMAND = 0x1841,
    CID_REIGN_BEAUX = 0x1B3D,
    CID_MORPHTRONIC_CLOCKEN = 0x1EC8,
    CID_MAJESTIC_STAR_DRAGON = 0x211B,
    CID_DELTA_TRI = 0x2266,
    CID_LEGACY_OF_YATA_GARASU = 0x1776,
    CID_DARK_VALKYRIA = 0x1DB0,
    CID_REVERSAL_QUIZ = 0x15A5,
    CID_PYRAMID_ENERGY = 0x153D,
    CID_FORMATION_UNION = 0x15F7,
    CID_MYSTIK_WOK = 0x175A,
    CID_PENALTY_GAME = 0x1885,
    CID_FLYING_FORTRESS_SKY_FIRE = 0x1F3F,
    CID_EGOTISTICAL_APE = 0x22EB,
};

typedef struct {
    /* 0x00 */ u8 unk_00[0x2C];
    /* 0x2C */ s16 cid;
    /* 0x2E */ u16 reference;
    /* 0x30 */ u16 value;
    /* 0x32 */ u8 unk_32[6];
    /* 0x38 */ s16 options;
    /* 0x3A */ s16 unk_3A;
} DuelAISavedOption;

extern DuelAISavedOption data_ov003_022c44ec;
extern u16 data_ov003_022c452c[];
BOOL func_ov005_02352a84(s32 side);
void func_ov005_02354908(DuelEffectSource *source, s32 *changes, s32 count, s32 mode);

s32 DuelAI_ChoosePreliminaryOption(DuelEffectSource *source, u32 mask)
{
    if (Duel_CountBits(mask) > 1) {
        // Declare the matching source count here to preserve the original stack layout.
        s32 count;
        s32 side = source->side ^ source->targetSideXor;
        s32 result = -1;
        s32 saved = data_ov003_022c44ec.cid;
        s32 cid = source->cid;

        // A valid stored option takes precedence over every card-specific rule.
        if (saved == cid) {
            s32 option = (s32)((u32)data_ov003_022c44ec.options << 16) >> 24;
            if (option >= 0 && (data_ov003_022c432c.current->flags & 1) <= 0
                && (data_ov003_022c452c[1] & 1) > 0 && (mask & (1 << option))) {
                return option;
            }
        }

        switch (cid) {
        case CID_MOOYAN_CURRY:
        case CID_7_COMPLETED:
        case CID_DON_ZALOOG:
        case CID_SPELL_SHIELD_TYPE_8:
        case CID_NECKLACE_OF_COMMAND:
        case CID_FUH_RIN_KA_ZAN:
        case 0x19D3: // No English name in the European table.
        case CID_REIGN_BEAUX:
        case CID_MORPHTRONIC_CLOCKEN:
        case CID_MAJESTIC_STAR_DRAGON:
        case CID_DELTA_TRI:
            if (mask & 1) {
                result = 0;
            } else if (mask & 2) {
                result = 1;
            } else if (mask & 4) {
                result = 2;
            } else {
                result = 3;
            }
            break;
        case CID_LEGACY_OF_YATA_GARASU:
            if (mask & 8) {
                result = 3;
            } else if (mask & 4) {
                result = 2;
            } else if (mask & 2) {
                result = 1;
            } else {
                result = 0;
            }
            break;
        case CID_DARK_VALKYRIA:
            result = 0;
            break;
        case CID_REVERSAL_QUIZ:
            result = 1;
            break;
        case CID_PYRAMID_ENERGY: {
            s32 defender = (s8)gDuelAIBattleContext.defender;
#if DUEL_AI_PYRAMID_SECOND
            if (mask == 3) {
                result = 1;
                break;
            }
#endif
            result = 0;
            if (defender == side
                && gDuelState.players[defender & 1].field[gDuelAIBattleContext.defenderZone].unk_06) {
                result = 1;
            }
            break;
        }
        case CID_FORMATION_UNION:
            result = data_ov003_022c44ec.unk_3A == 2 ? 1 : 0;
            break;
        case CID_MYSTIK_WOK:
            result = source->choices[0] < source->choices[1] ? 1 : 0;
            break;
        case CID_PENALTY_GAME:
            result = 1;
            if (!Duel_HasSlotEffectValue(1 - side, 11, cid, 0) && !func_ov005_02352a84(1 - side)) {
                result = 0;
            }
            break;
        case CID_FLYING_FORTRESS_SKY_FIRE:
            // Project the LP change using the number of matching sources.
            if (mask & 4) {
                s32 changes[2] = { 0 };
                s32 same, depth, i;

                count = 0;
                same = -1;
                depth = data_ov003_0229a9fc.ruleDepth;
                for (i = 0; i < depth; i++) {
                    DuelEffectSource *card = (DuelEffectSource *)&data_ov003_0229a7fc[i];
                    if (source->cid == card->cid) {
                        if (same < 0) {
                            same = source->instance == card->instance;
                        }
                        count++;
                    }
                }
                changes[1 - side] = -800;
                func_ov005_02354908(source, changes, count, 0);
                if (-changes[side] >= gDuelState.players[side & 1].lifePoints) {
                    result = 2;
                }
                if (!same && -changes[1 - side] < gDuelState.players[(1 - side) & 1].lifePoints) {
                    result = 2;
                }
            }
            if (result < 0) {
                if (mask & 1) {
                    result = 0;
                } else if (mask & 2) {
                    result = 1;
                }
            }
            break;
        case CID_EGOTISTICAL_APE:
            if (saved == cid && data_ov003_022c44ec.reference) {
                if ((mask & 1) && data_ov003_022c44ec.value < data_ov003_022c44ec.reference) {
                    result = 0;
                } else if ((mask & 2) && data_ov003_022c44ec.value > data_ov003_022c44ec.reference) {
                    result = 1;
                }
            }
            if (result < 0) {
                result = 2;
            }
            break;
        }
        return result < 0 ? -1 : result;
    }
    if (Duel_CountBits(mask) == 1) {
        if (mask & 1) {
            return 0;
        }
        if (mask & 2) {
            return 1;
        }
        if (mask & 4) {
            return 2;
        }
        if (mask & 8) {
            return 3;
        }
    }
    return -1;
}
