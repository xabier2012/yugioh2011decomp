// Gather attackers with a possible target and rank them before effect-specific adjustments.
#pragma thumb on

#include "ov005/duel_ai_battle.h"
#include "ov005/duel_ai_field_score.h"

s32 func_ov003_021acf68(s32 side);
BOOL func_ov003_021ba910(s32 side, s32 option);
u32 func_ov003_02269b00(s32 side, s32 index);
BOOL func_ov005_02356ec0(s32 side, s32 zone);
BOOL func_ov003_021a6a98(s32 side, s32 zone);
BOOL func_ov003_021a6abc(s32 side, s32 zone, s32 option);
BOOL func_ov003_021a57bc(s32 side, s32 attacker, s32 opponent, s32 target, BOOL enabled);
s32 func_ov005_022f2948(s32 side, s32 zone, s32 *value, s32 count, s32 opposingCount, u32 mask, s32 flags);

typedef struct {
    u8 unk_00[0x10];
    s32 value;
    u8 unk_14[0x34 - 0x14];
} DuelAIAttacker;

typedef struct {
    u8 unk_0000[0x5138];
    DuelAIAttacker rows[2][5];
} DuelAIAttackWork;

#define ATTACKER_ROWS ((DuelAIAttackWork *)data_ov003_0229deac)->rows

s32 DuelAI_ListAttackers(s32 side, s32 option, u8 *attackers, u32 mask)
{
    s32 opposingCount = func_ov003_021acf68(1 - side);
    s32 opponent = 1 - side;
    s32 flags = 0;
    u32 keys[5] = {0};
    s16 count = 0;
    s16 i, j;

    if (func_ov003_021ba910(opponent, 1)) {
        flags |= 1;
    }
    if (func_ov003_02269b00(opponent, 14)) {
        flags |= 2;
    }

    for (i = 0; i <= 4; i++) {
        if (!func_ov005_02356ec0(side, i)) {
            continue;
        }
        for (j = 0; j <= 5; j++) {
            // Direct attacks have separate checks and bypass the rejected monster pairs.
            if (j == 5) {
                if (!func_ov003_021a6a98(side, i) && !func_ov003_021a6abc(side, i, 0)) {
                    continue;
                }
            } else {
                if (!option && (FIELD_WORK->sides[side].rejectedAttacks & (1u << (6 * i + j)))) {
                    continue;
                }
                if (!func_ov003_021a57bc(side, i, opponent, j, TRUE)) {
                    continue;
                }
            }
            attackers[count] = i;
            count++;
            break;
        }
    }

    const DuelAIAttacker *row = ATTACKER_ROWS[side];
    for (i = 0; i < count; i++) {
        s32 zone = attackers[i];
        s32 value = row[zone].value;
        s32 score = func_ov005_022f2948(side, zone, &value, count, opposingCount, mask, flags);
        keys[i] = (u16)value | ((u32)(u16)score << 16);
    }

    // Lower unsigned keys come first. Use <= to pick the last equal minimum.
    for (i = 0; i < count - 1; i++) {
        u32 key = keys[i];
        s32 best = -1;

        for (j = i; j < count; j++) {
            if (keys[j] < key) {
                key = keys[j];
                best = j;
            }
        }
        if (best >= 0) {
            u8 zone = attackers[i];
            u32 temp;

            attackers[i] = attackers[best];
            attackers[best] = zone;
            temp = keys[i];
            keys[i] = keys[best];
            keys[best] = temp;
        }
    }
    return count;
}
